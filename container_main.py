"""Container entry point. CLI commands run once, serve schedules daily jobs."""

import os
import signal
import sys
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from lynkauto import core


def schedule():
    zone = os.environ.get("TZ", "Asia/Shanghai")
    try:
        ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError(f"无效时区 TZ={zone}") from None
    os.environ["TZ"] = zone
    time.tzset()
    jobs = {}
    for kind, default in (("sign", "09:00"), ("share", "09:20")):
        key = kind.upper() + "_TIME"
        value = os.environ.get(key, default).strip()
        if value.lower() == "off":
            continue
        if not value.isascii() or not core._valid_time(value):
            raise ValueError(f"{key} 请填写 HH:MM 或 off")
        jobs[kind] = value
    if not jobs:
        raise ValueError("请至少启用一个定时任务")
    return jobs


def run_due(jobs, previous, now, history, stop):
    # Include minutes spent waiting for the previous task, but never replay downtime.
    day = now.date().isoformat()
    minute = now.strftime("%H:%M")
    last = previous.strftime("%H:%M") if previous and previous.date() == now.date() else ""
    for kind, when in jobs.items():
        if stop.is_set():
            break
        crossed = previous is not None and last < when <= minute
        if not (minute == when or crossed) or history.get(kind) == day:
            continue
        # Record before invoking external services to avoid duplicate attempts on restart.
        history[kind] = day
        core.write_json(core.data_path("schedule-history.json"), history)
        try:
            result = core.run_headless(kind)
        except Exception as exc:
            core.log(f"{kind} 执行异常：{type(exc).__name__}，请检查配置和网络", "ERROR")
        else:
            if result:
                core.log(f"{kind} 退出码 {result}，可手动补做", "WARN")


def serve():
    jobs = schedule()
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    path = core.data_path("schedule-history.json")
    history = core.read_json(path) if os.path.exists(path) else {}
    if not isinstance(history, dict):
        raise ValueError("schedule-history.json 无法读取，请检查文件")
    core.write_json(path, history)
    core.log(f"定时服务已启动 TZ={os.environ['TZ']} {jobs}")
    if not core.session_ready(core.load_session()):
        core.log("未绑定账号，请导入会话", "WARN")
    previous = None
    while not stop.is_set():
        now = datetime.now()
        run_due(jobs, previous, now, history, stop)
        previous = now
        stop.wait(5)
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] != ["serve"]:
        os.execv(sys.executable, [sys.executable, "/app/app_main.py", *sys.argv[1:]])
    try:
        sys.exit(serve())
    except (ValueError, OSError) as error:
        sys.exit(f"定时服务启动或写入失败：{error}")
