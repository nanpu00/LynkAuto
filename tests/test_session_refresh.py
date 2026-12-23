import os
import tempfile
import time
import unittest
from unittest.mock import patch

from lynkauto import core
from lynkauto.services import (
    dashboard, notifications, queries, sessions, storage, tasks, transport,
)


class SessionRefreshTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, LYNK_DATA_DIR=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.session = dict(uaa_token="old", uaa_refresh_token="refresh", uaa_device_id="id",
                            account_id="id", uaa_expire_at=int(time.time()*1000)+900000)
        core.save_session(self.session)
        refresh = patch.object(transport, "h5_json", return_value={
            "code": "success", "data": {"centerTokenDto": {
                "token": "new", "refreshToken": "rotated", "expireAt": self.session["uaa_expire_at"]}}})
        self.api = refresh.start()
        self.addCleanup(refresh.stop)

    def test_rejected_candidate_preserves_session(self):
        before = self.session.copy()
        with patch.object(queries, "get_sign_day_info", return_value=(None, "401 invalid")):
            self.assertFalse(core.refresh_session(self.session)[0])
        self.assertEqual(self.session, before)
        self.assertEqual(core.read_json(core.data_path("session.json")), before)

    def test_retry_read_only_once(self):
        with patch.object(queries, "get_sign_day_info", return_value=({"user_id":"id"}, None)), \
             patch.object(queries, "get_energy_tasks", side_effect=[
                 (None, "查询任务列表失败: http_401 invalid"),
                 ({core.TASK_ID_SHARE: {"status": 1}}, None)]) as read, \
             patch.object(tasks, "do_share_task") as post:
            self.assertTrue(core.action_share(self.session)["ok"])
            self.assertEqual([c.args[0] for c in read.call_args_list], ["old", "new"])
            post.assert_not_called()
        self.api.assert_called_once()
        self.assertEqual(core.load_session()["uaa_refresh_token"], "rotated")
        self.assertEqual(core.read_json(core.data_path("session.verified.json"))["uaa_token"], "new")

    def test_failed_refresh_never_replays_write(self):
        with patch.object(queries, "get_sign_day_info", return_value=(None, "查询签到状态失败: 401 invalid")), \
             patch.object(tasks, "do_sign") as post:
            self.assertFalse(core.action_sign(self.session)["ok"])
            post.assert_not_called()
        self.api.assert_called_once()
        self.assertEqual(self.session["uaa_token"], "old")

    def test_no_refresh_for_timeout(self):
        with patch.object(queries, "get_sign_day_info", return_value=(None, "network_error")):
            self.assertFalse(core.action_sign(self.session)["ok"])
        self.api.assert_not_called()

    def test_other_account_is_not_saved(self):
        with patch.object(queries, "get_sign_day_info", return_value=({"user_id":"other"}, None)):
            self.assertFalse(core.refresh_session(self.session)[0])
        self.assertEqual(core.load_session()["uaa_token"], "old")

    def test_expired_session_stops_after_one_failed_validation(self):
        self.session["uaa_expire_at"] = 1
        core.save_session(self.session)
        with patch.object(queries, "get_sign_day_info", return_value=(None, "401 invalid")), \
             patch.object(tasks, "do_sign") as write, patch.object(dashboard, "get_overview") as overview:
            self.assertNotEqual(core.run_headless("sign"), 0)
            overview.assert_not_called()
            write.assert_not_called()
        self.api.assert_called_once()

    def test_failed_post_is_not_retried(self):
        with patch.object(queries, "get_sign_day_info", return_value=({"signed":False}, None)), \
             patch.object(tasks, "do_sign", return_value=(False, "401 invalid")) as write:
            self.assertFalse(core.action_sign(self.session)["ok"])
            write.assert_called_once()
        self.api.assert_not_called()

    def test_expiry_warning_only_suppressed_after_success(self):
        self.session["uaa_refresh_expire_at"] = int((time.time()+6*86400)*1000)
        core.save_session(self.session)
        with patch.object(storage, "load_config", return_value={"push":{"enabled":True,"target":"fake"}}), \
             patch.object(tasks, "action_sign", return_value={"ok":True,"message":"ok"}), \
             patch.object(dashboard, "get_overview", return_value={}), \
             patch.object(notifications, "send_push", side_effect=[(False,""),(True,""),(True,"")]) as push:
            for _ in range(3):
                self.assertEqual(core.run_headless("sign"), 0)
            self.assertEqual(["到期提醒" in c.args[1] for c in push.call_args_list], [True, True, False])
            self.assertIn("剩余", push.call_args.args[2])

    def test_expiry_comparison_uses_response(self):
        now = int(time.time()*1000)
        for delta, expected in [(1,"已顺延"),(0,"未顺延"),(-1,"缩短"),(None,"无法确认")]:
            session = core._ScheduledSession(self.session, uaa_refresh_expire_at=now+900000)
            dto = self.api.return_value["data"]["centerTokenDto"]
            dto["refreshExpireAt"] = None if delta is None else now+900000+delta*1000
            with patch.object(queries, "get_sign_day_info", return_value=({"user_id":"id"},None)):
                core.ensure_token(session, force_refresh=True)
            self.assertIn(expected, session.renewal)

    def test_fallback_still_sends_immediate_warning(self):
        session = core._ScheduledSession(self.session, uaa_expire_at=int((time.time()+180)*1000))
        with patch.object(storage, "load_config", return_value={"push":{"enabled":True,"target":"fake"}}), \
             patch.object(sessions, "refresh_session", return_value=(False,"secret-value")), \
             patch.object(notifications, "send_push", return_value=(True,"")) as push:
            self.assertEqual(core.ensure_token(session), ("old",None))
            push.assert_called_once()
            self.assertIn("重新登录",push.call_args.args[2])
            self.assertNotIn("secret-value",push.call_args.args[2])

    def test_expired_and_unknown(self):
        self.assertTrue(core._expiry_notice({"uaa_refresh_expire_at":1})[1])
        self.assertFalse(core._expiry_notice({})[1])
        self.assertFalse(core._expiry_notice({"uaa_refresh_expire_at":int((time.time()+8*86400)*1000)})[1])


class TokenHeaderTests(unittest.TestCase):
    def test_wire_format_and_native_signature(self):
        for raw in ["example", "bearerexample", "Bearer example"]:
            with self.subTest(raw=raw), patch.object(storage, "_signing_secret", return_value="dummy"), \
                    patch.object(transport, "_urllib_json", return_value={}) as send:
                transport.h5_json("GET", "https://example.invalid", "/info", token=raw)
                self.assertEqual(send.call_args.args[0].get_header("Token"), "bearerexample")
                transport.native_json("GET", "https://example.invalid", "/info", token=raw)
                request = send.call_args.args[0]
                self.assertEqual(request.get_header("Token"), "bearerexample")
                self.assertIn("token", request.get_header("X-ca-signature-headers"))
        self.assertEqual(transport.access_header(None), "")

    def test_dashboard_retries_rejected_cached_token(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, LYNK_DATA_DIR=tmp):
            expiry = int((time.time()+1200)*1000)
            core.save_session(dict(uaa_token="old", uaa_refresh_token="refresh", uaa_device_id="id",
                                   account_id="id", uaa_expire_at=expiry))
            good = (dict(user_id="id", signed=False), None)
            with patch.object(queries, "get_sign_day_info", side_effect=[
                    (None, "查询签到状态失败: 401 uaa.oauthAccessToken.not.exist"), good, good]) as read, \
                 patch.object(transport, "h5_json", return_value={"code":"success","data":{
                     "centerTokenDto":{"token":"bearernew","expireAt":expiry}}}) as api, \
                 patch.object(queries, "get_sign_card", return_value={}), \
                 patch.object(queries, "get_energy_tasks", return_value=({}, None)), \
                 patch.object(queries, "get_user_counts", return_value={}), \
                 patch.object(queries, "get_user_info", return_value={}), \
                 patch.object(queries, "get_calendar", return_value=([], None)):
                self.addCleanup(dashboard.clear_overview_cache)
                self.assertTrue(dashboard.get_overview(force=True)["token_ok"])
                self.assertEqual([c.args[0] for c in read.call_args_list], ["old","new","new"])
                self.assertEqual(api.call_args.kwargs["params"]["refreshToken"], "refresh")
                api.assert_called_once()
