"""macOS 用户级 LaunchAgent 和 Linux 用户 crontab。"""
import os
from pathlib import Path
import plistlib
import shlex
import subprocess
import sys
import tempfile
import time


def command(kind):
    args = [sys.executable]
    if not getattr(sys, "frozen", False):
        entry = Path(sys.argv[0])
        if entry.suffix != ".pyz":
            entry = Path(__file__).resolve().parents[1] / "app_main.py"
        args.append(str(entry.resolve()))
    return args + ["--run", kind]


def cron_line(kind, time, data_dir):
    hour, minute = map(int, time.split(":"))
    args = ["env", "LYNK_DATA_DIR=" + data_dir, *command(kind)]
    line = shlex.join(args)
    if any(c in line for c in "\r\n%"):
        raise ValueError("cron 路径不能包含换行或 %")
    return f"{minute} {hour} * * * {line}"


def apply_launch_agents(tasks, enabled, data_dir):
    folder = Path.home() / "Library" / "LaunchAgents"
    domain = f"gui/{os.getuid()}"

    def launchctl(*args):
        return subprocess.run(["/bin/launchctl", *args], text=True,
                              capture_output=True, timeout=15)

    def loaded(service):
        return launchctl("print", service).returncode == 0

    def wait_until(predicate, timeout=3.0, interval=0.1):
        deadline = time.monotonic() + timeout
        while True:
            if predicate():
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(interval)

    for kind, task in tasks.items():
        label = "local.lynkauto." + kind
        path = folder / (label + ".plist")
        service = domain + "/" + label
        try:
            if loaded(service):
                result = launchctl("bootout", service)
                if result.returncode:
                    raise RuntimeError(result.stderr.strip() or "卸载失败")
                # bootout 异步生效；未等旧作业退出就 bootstrap 新配置会报 Input/output error
                if not wait_until(lambda: not loaded(service)):
                    raise RuntimeError("等待旧任务卸载超时")
            if not enabled:
                path.unlink(missing_ok=True)
                continue
            hour, minute = map(int, task["time"].split(":"))
            job = {
                "Label": label,
                "ProgramArguments": command(kind),
                "EnvironmentVariables": {"LYNK_DATA_DIR": data_dir},
                "StartCalendarInterval": {"Hour": hour, "Minute": minute},
            }
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                temp = Path(tmp) / path.name
                temp.write_bytes(plistlib.dumps(job))
                temp.replace(path)
            error = ""
            for attempt in range(3):
                result = launchctl("bootstrap", domain, str(path))
                if loaded(service):
                    break
                error = result.stderr.strip() or "加载失败"
                time.sleep(0.2 * (attempt + 1))
            else:
                path.unlink(missing_ok=True)
                raise RuntimeError(error)
            task["registered"] = True
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
            task["error"] = str(exc)
