import json
import os
import plistlib
import shlex
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from lynkauto import core
from lynkauto.services import dashboard, queries, sessions, transport
from lynkauto.platforms import macos as lynk_macos
from lynkauto import schedule


class PlatformTests(unittest.TestCase):
    def test_source_paths(self):
        root = Path(__file__).resolve().parents[1]
        entry = root / "app_main.py"
        self.assertTrue(entry.is_file())
        self.assertEqual(Path(core.resource_path("assets/app.png")), root / "assets/app.png")
        self.assertEqual(schedule.command("sign"), [sys.executable, str(entry), "--run", "sign"])
        self.assertEqual(core._task_command("share"), (sys.executable, f'"{entry}" --run share'))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, LYNK_DATA_DIR=str(self.root / "测试 data"))
        env.start()
        self.addCleanup(env.stop)

    def test_data_directory(self):
        with patch.object(sys, "platform", "linux"), patch.dict(
            os.environ, LYNK_DATA_DIR="", XDG_DATA_HOME=str(self.root)
        ):
            new = self.root / "LynkAuto"
            self.assertEqual(Path(core.get_data_dir()), new)
            self.assertTrue(new.is_dir())
            os.environ["LYNK_DATA_DIR"] = str(self.root / "custom")
            self.assertEqual(Path(core.get_data_dir()), self.root / "custom")

    def test_missing_signing_secret_message(self):
        with self.assertRaises(RuntimeError) as ctx:
            core._signing_secret("CA_SECRET")
        self.assertIn("CA_SECRET", str(ctx.exception))
        self.assertIn(str(core.data_path("secrets.json")), str(ctx.exception))

    def test_import(self):
        source = self.root / "source.json"
        core.write_json(source, {"token": "Bearer sample"})
        with patch.object(queries, "get_sign_day_info", return_value=({"user_id": "123"}, None)):
            self.assertTrue(core.import_session(source)[0])
        session = core.load_session()
        self.assertEqual(core.ensure_token(session), ("sample", None))
        self.assertEqual(session["account_id"], "123")
        if os.name == "posix":
            self.assertEqual(Path(core.data_path("session.json")).stat().st_mode & 0o777, 0o600)

    def test_export_session(self):
        expiry = int((time.time() + 3600) * 1000)
        core.save_session({
            "uaa_token": "tok", "uaa_refresh_token": "ref", "uaa_expire_at": expiry,
            "uaa_refresh_expire_at": expiry + 86400000, "uaa_device_id": "uid1",
            "account_id": "uid1", "name": "测试用户",
        })
        out = self.root / "导出 目录" / "session.json"
        out.parent.mkdir()
        ok, path = core.export_session(str(out))
        self.assertTrue(ok, path)
        self.assertEqual(path, os.path.abspath(str(out)))
        self.assertEqual(core.read_json(out)["uaa_token"], "tok")
        self.assertEqual(core.read_json(out)["uaa_refresh_token"], "ref")
        if os.name == "posix":
            self.assertEqual(out.stat().st_mode & 0o777, 0o600)
        ok, text = core.export_session("-")
        self.assertTrue(ok)
        data = json.loads(text)
        self.assertEqual(data["uaa_token"], "tok")
        self.assertEqual(data["uaa_device_id"], "uid1")

    def test_export_session_errors(self):
        ok, msg = core.export_session(str(self.root / "none.json"))
        self.assertFalse(ok)
        self.assertIn("尚未绑定", msg)
        expiry = int((time.time() + 3600) * 1000)
        core.save_session({"uaa_token": "tok", "uaa_refresh_token": "ref",
                           "uaa_expire_at": expiry, "uaa_refresh_expire_at": expiry + 86400000})
        ok, msg = core.export_session(str(self.root / "missing-dir" / "s.json"))
        self.assertFalse(ok)
        self.assertIn("导出目录不存在", msg)
        ok, msg = core.export_session(str(self.root))
        self.assertFalse(ok)
        self.assertIn("目录", msg)
        core.save_session({"uaa_token": "old", "uaa_refresh_token": "ref",
                           "uaa_expire_at": int((time.time() - 3600) * 1000),
                           "uaa_refresh_expire_at": int((time.time() - 1800) * 1000)})
        ok, msg = core.export_session("-")
        self.assertFalse(ok)
        self.assertIn("已过期", msg)

    def test_export_session_refreshes_before_export(self):
        core.save_session({
            "uaa_token": "old", "uaa_refresh_token": "ref",
            "uaa_expire_at": int((time.time() - 60) * 1000),
            "uaa_refresh_expire_at": int((time.time() + 86400) * 1000),
            "uaa_device_id": "uid1", "account_id": "uid1",
        })

        def fake_refresh(session, force=False, *, persist=True):
            session["uaa_token"] = "new"
            session["uaa_expire_at"] = int((time.time() + 3600) * 1000)
            return True, None

        with patch.object(sessions, "refresh_session", side_effect=fake_refresh) as refresh:
            ok, text = core.export_session("-")
        self.assertTrue(ok, text)
        self.assertEqual(json.loads(text)["uaa_token"], "new")
        self.assertEqual(refresh.call_count, 1)

    def test_failed_import_keeps_previous_account(self):
        core.save_session({"uaa_token": "original"})
        source = self.root / "candidate.json"
        core.write_json(source, {"refreshToken": "refresh", "deviceId": "123"})
        response = {"code": "success", "data": {"centerTokenDto": {"token": "new"}}}
        with patch.object(transport, "h5_json", return_value=response), \
             patch.object(queries, "get_sign_day_info", return_value=(None, "invalid")):
            self.assertFalse(core.import_session(source)[0])
        self.assertEqual(core.load_session()["uaa_token"], "original")

    def test_cron(self):
        line = schedule.cron_line("share", "09:20", core.get_data_dir())
        self.assertTrue(line.startswith("20 9 * * * "))
        args = shlex.split(line)
        self.assertIn("LYNK_DATA_DIR=" + core.get_data_dir(), args)
        self.assertEqual(args[-2:], ["--run", "share"])

    @staticmethod
    def fake_launchctl(loaded=None, fail_bootstrap=0):
        loaded = loaded if loaded is not None else set()
        calls = []

        def run(cmd, **kwargs):
            calls.append(cmd)
            action, *rest = cmd[1:]
            if action == "print":
                label = rest[0].rsplit("/", 1)[-1]
                if label in loaded:
                    return subprocess.CompletedProcess(cmd, 0, "loaded", "")
                return subprocess.CompletedProcess(cmd, 113, "", "Could not find service")
            if action == "bootstrap":
                if sum(1 for c in calls if c[1] == "bootstrap") <= fail_bootstrap:
                    return subprocess.CompletedProcess(cmd, 5, "", "Bootstrap failed: 5: Input/output error")
                loaded.add(Path(rest[1]).name[:-len(".plist")])
                return subprocess.CompletedProcess(cmd, 0, "", "")
            if action == "bootout":
                label = rest[0].rsplit("/", 1)[-1]
                if label not in loaded:
                    return subprocess.CompletedProcess(cmd, 3, "", "No such process")
                loaded.remove(label)
                return subprocess.CompletedProcess(cmd, 0, "", "")
            raise AssertionError(action)

        return run, calls, loaded

    def test_launch_agents(self):
        run, calls, loaded = self.fake_launchctl()
        with patch.object(sys, "platform", "darwin"), patch.object(Path, "home", return_value=self.root), \
             patch.object(subprocess, "run", side_effect=run):
            tasks = core.install_schedule(True, "08:05", "10:12")
            jobs = sorted(self.root.rglob("*.plist"))
            self.assertEqual(len(jobs), 2)
            self.assertEqual(loaded, {"local.lynkauto.sign", "local.lynkauto.share"})
            for path in jobs:
                job = plistlib.loads(path.read_bytes())
                kind = job["ProgramArguments"][-1]
                self.assertTrue(tasks[kind]["registered"])
                hour, minute = map(int, tasks[kind]["time"].split(":"))
                self.assertEqual(job["StartCalendarInterval"], {"Hour": hour, "Minute": minute})
            # 重复应用：先 bootout 旧作业，再加载新时间
            tasks = core.install_schedule(True, "07:15", "11:45")
            self.assertTrue(all(t["registered"] and not t["error"] for t in tasks.values()))
            self.assertIn("bootout", [call[1] for call in calls])
            sign = plistlib.loads((self.root / "Library/LaunchAgents/local.lynkauto.sign.plist").read_bytes())
            self.assertEqual(sign["StartCalendarInterval"], {"Hour": 7, "Minute": 15})
            core.install_schedule(False, "", "")
            self.assertFalse(list(self.root.rglob("*.plist")))
            self.assertFalse(loaded)
            actions = [call[1] for call in calls]
            self.assertIn("bootstrap", actions)
            self.assertIn("bootout", actions)
            self.assertIn("bootstrap", actions[actions.index("bootout") + 1:])

    def test_launch_agent_bootstrap_failure(self):
        run, _, _ = self.fake_launchctl(fail_bootstrap=99)
        with patch.object(sys, "platform", "darwin"), patch.object(Path, "home", return_value=self.root), \
             patch.object(subprocess, "run", side_effect=run), patch("time.sleep"):
            tasks = core.install_schedule(True, "08:05", "10:12")
        for task in tasks.values():
            self.assertFalse(task["registered"])
            self.assertIn("Input/output error", task["error"])
        self.assertFalse(list(self.root.rglob("*.plist")))

    def test_launch_agent_retry(self):
        run, calls, loaded = self.fake_launchctl(fail_bootstrap=1)
        with patch.object(sys, "platform", "darwin"), patch.object(Path, "home", return_value=self.root), \
             patch.object(subprocess, "run", side_effect=run), patch("time.sleep"):
            tasks = core.install_schedule(True, "08:05", "10:12")
        self.assertTrue(all(t["registered"] and not t["error"] for t in tasks.values()))
        self.assertEqual(len(loaded), 2)
        self.assertEqual(sum(1 for c in calls if c[1] == "bootstrap"), 3)

    @staticmethod
    def _write_wechat_cache(root, entries):
        folder = (Path(root) / "Documents" / "app_data" / "radium" / "web" / "profiles"
                  / "webview_test" / "Cache" / "Cache_Data")
        folder.mkdir(parents=True, exist_ok=True)
        for i, (appid, code, body) in enumerate(entries):
            prefix = "1/0/https://lynkco-user-api.geely.com/auth/mp/uc/code2Session?code={0}&appId={1}".format(code, appid)
            text = prefix + json.dumps(body, ensure_ascii=False, separators=(",", ":"))
            (folder / ("entry{0}_0".format(i))).write_bytes(text.encode("utf-8"))

    @staticmethod
    def _auth_response(token, refresh, expire_at, refresh_expire_at, name="测试用户", uid="6676000000000000001"):
        return {"code": "success", "data": {
            "centerTokenDto": {"token": token, "refreshToken": refresh,
                               "expireAt": expire_at, "refreshExpireAt": refresh_expire_at},
            "centerUserInfoDto": {"id": uid, "displayName": name, "mobile": "13800000000"},
        }, "message": "API"}

    def test_macos_cache_scan(self):
        now = int(time.time() * 1000)
        self._write_wechat_cache(self.root / "wechat", [
            ("wx4e8c1172fe132106", "a", self._auth_response("old-token", "old-refresh", now - 1000, now - 10)),
            ("wx4e8c1172fe132106", "b", self._auth_response("new-token", "new-refresh", now + 600000, now + 86400000, name="新账号")),
            ("wx0000000000000000", "c", self._auth_response("other-token", "other-refresh", now + 900000, now + 86400000)),
            ("wx4e8c1172fe132106", "d", self._auth_response("dead-token", "dead-refresh", now - 5000, now - 4000)),
        ])
        with patch.dict(os.environ, {lynk_macos.CONTAINER_ENV: str(self.root / "wechat")}):
            auth = lynk_macos.scan_wechat_auth()
        self.assertEqual(auth["token"], "new-token")
        self.assertEqual(auth["refreshToken"], "new-refresh")
        self.assertEqual(auth["name"], "新账号")
        self.assertEqual(auth["userId"], "6676000000000000001")

    def test_macos_cache_scan_missing_and_expired(self):
        empty = self.root / "wechat_empty"
        empty.mkdir()
        with patch.dict(os.environ, {lynk_macos.CONTAINER_ENV: str(empty)}), \
             patch.object(sys, "platform", "darwin"):
            with self.assertRaises(RuntimeError) as ctx:
                lynk_macos.scan_wechat_auth()
            self.assertIn("未", str(ctx.exception))
        now = int(time.time() * 1000)
        self._write_wechat_cache(self.root / "wechat_old", [
            ("wx4e8c1172fe132106", "a", self._auth_response("t", "r", now - 5000, now - 1000)),
        ])
        with patch.dict(os.environ, {lynk_macos.CONTAINER_ENV: str(self.root / "wechat_old")}), \
             patch.object(sys, "platform", "darwin"):
            with self.assertRaises(RuntimeError) as ctx:
                lynk_macos.scan_wechat_auth()
            self.assertIn("已过期", str(ctx.exception))

    def test_macos_permission_error(self):
        root = self.root / "wechat" / "Documents" / "app_data" / "radium" / "web" / "profiles"
        root.mkdir(parents=True)
        with patch.dict(os.environ, {lynk_macos.CONTAINER_ENV: str(self.root / "wechat")}), \
             patch.object(lynk_macos.os, "listdir", side_effect=PermissionError(1, "Operation not permitted")):
            with self.assertRaises(lynk_macos.WeChatPermissionError) as ctx:
                lynk_macos.scan_wechat_auth()
        self.assertIn("完全磁盘访问权限", str(ctx.exception))
        with patch.object(sys, "platform", "darwin"), \
             patch("lynkauto.platforms.macos.scan_wechat_auth",
                   side_effect=lynk_macos.WeChatPermissionError(lynk_macos.PERMISSION_MESSAGE)):
            ok, msg = core.setup_from_memory()
        self.assertFalse(ok)
        self.assertIn("完全磁盘访问权限", msg)

    def test_setup_from_memory_mac_refreshes_expired_cache(self):
        now = int(time.time() * 1000)
        auth = {"token": "cached-token", "refreshToken": "cached-refresh", "expireAt": now - 5000,
                "refreshExpireAt": now + 86400000, "name": "缓存名", "mobile": "", "userId": "cached-uid"}
        seen = {}

        def fake_refresh(session, force=False, *, persist=True):
            seen["device_id"] = session["uaa_device_id"]
            session["uaa_token"] = "fresh-token"
            session["uaa_expire_at"] = now + 3600000
            return True, None

        with patch.object(sys, "platform", "darwin"), \
             patch("lynkauto.platforms.macos.scan_wechat_auth", return_value=auth), \
             patch.object(sessions, "refresh_session", side_effect=fake_refresh) as refresh, \
             patch.object(queries, "get_sign_day_info", return_value=({"user_id": "sign-uid", "signed": False}, None)), \
             patch.object(queries, "get_user_info", return_value={}), \
             patch.object(dashboard, "clear_overview_cache"):
            ok, result = core.setup_from_memory()
        self.assertTrue(ok, result)
        self.assertEqual(result["user_id"], "sign-uid")
        self.assertEqual(seen["device_id"], "cached-uid")
        self.assertEqual(refresh.call_count, 1)
        saved = core.load_session()
        self.assertEqual(saved["uaa_token"], "fresh-token")
        self.assertEqual(saved["uaa_device_id"], "sign-uid")
        self.assertEqual(saved["account_id"], "sign-uid")
        self.assertEqual(saved["name"], "缓存名")
        self.assertIn("sign-uid", json.dumps(core.load_state(), ensure_ascii=False))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux CLI")
    def test_cli(self):
        for args, code in [([], 0), (["--status"], 2), (["--run", "all"], 2),
                           (["--run", "typo"], 2), (["--cron", "24:00", "09:00"], 2),
                           (["--cron", "08:30", "09:00"], 0), (["--selftest"], 0)]:
            result = subprocess.run([sys.executable, "app_main.py", *args], capture_output=True)
            self.assertEqual(result.returncode, code, result.stderr)


if __name__ == "__main__":
    unittest.main()
