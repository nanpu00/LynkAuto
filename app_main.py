#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LynkAuto 入口：桌面与命令行。"""

import argparse
import os
import sys


def _fix_std_streams():
    # PyInstaller --windowed 下 sys.stdout/stderr 为 None
    if sys.stdout is None or sys.stderr is None:
        try:
            devnull = open(os.devnull, "w", encoding="utf-8")
        except Exception:
            devnull = None
        if sys.stdout is None:
            sys.stdout = devnull
        if sys.stderr is None:
            sys.stderr = devnull
    else:
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def main():
    _fix_std_streams()
    if os.name == "posix":
        os.umask(0o077)
    if sys.platform == "darwin" and getattr(sys, "frozen", False):
        import certifi
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())

    parser = argparse.ArgumentParser(description="领克自动助手")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--run", choices=["sign", "share", "all"], help="执行签到、分享或两项任务")
    group.add_argument("--vehicle", action="store_true", help="用当前账号查询绑定车辆的最新上报")
    group.add_argument("--status", action="store_true", help="查询今日状态")
    group.add_argument("--import-session", metavar="FILE", help="验证并导入自己的会话 JSON")
    group.add_argument("--export-session", nargs="?", const="-", metavar="FILE",
                       help="导出当前会话 JSON 到 FILE（省略 FILE 或使用 - 时输出到标准输出）")
    if sys.platform in ("darwin", "win32"):
        group.add_argument("--setup-wechat", action="store_true", help="从微信读取登录态并绑定账号")
    group.add_argument("--selftest", action="store_true", help="离线自检")
    group.add_argument("--data-dir", action="store_true", help="显示数据目录")
    if sys.platform.startswith("linux"):
        group.add_argument("--cron", nargs=2, metavar=("SIGN", "SHARE"),
                           help="生成 crontab 内容，时间格式 HH:MM")
    args = parser.parse_args()
    from lynkauto import core
    if args.vehicle:
        import json
        from lynkauto.services.vehicle import VehicleError, latest_reports
        try:
            reports = latest_reports()
        except (OSError, RuntimeError):
            print("请检查本机数据目录和签到密钥配置", file=sys.stderr)
            return 2
        except VehicleError as error:
            print(error, file=sys.stderr)
            return 1
        print(json.dumps(reports, ensure_ascii=False, indent=2))
        return int(any("error" in item for item in reports))
    if args.selftest:
        return core.selftest()
    if args.data_dir:
        print(core.get_data_dir())
        return 0
    if args.import_session:
        ok, result = core.import_session(args.import_session)
        print("账号已导入" if ok else result)
        return 0 if ok else 1
    if args.export_session is not None:
        ok, result = core.export_session(args.export_session)
        if not ok:
            print(result)
            return 1
        if args.export_session in ("", "-"):
            print(result)
        else:
            print("会话已导出：{0}".format(result))
        return 0
    if getattr(args, "setup_wechat", False):
        ok, result = core.setup_from_memory(progress=lambda msg: print(msg))
        if ok:
            print("账号已绑定：{0}".format(result.get("name") or "领克车主"))
            return 0
        print(result)
        return 1
    if args.run:
        return core.run_headless(args.run)
    if args.status:
        data = core.get_overview(force=True)
        if data["need_setup"]:
            print("请先使用 --import-session 导入账号")
            return 2
        if data["notice"]:
            print(data["notice"])
            return 1
        account = data["account"]
        print(data["today"], account["name"], "连续签到", account["streak"], "天",
              "积分", account["points"], "能量体", account["energy"])
        for kind, label in (("sign", "签到"), ("share", "分享")):
            item = data["status"][kind]
            print(label, item.get("message") or item["status"])
        return 0
    if sys.platform.startswith("linux"):
        if args.cron:
            from lynkauto.schedule import cron_line
            if not all(core._valid_time(t) for t in args.cron):
                parser.error("时间格式应为 HH:MM")
            for kind, when in zip(("sign", "share"), args.cron):
                print(cron_line(kind, when, core.get_data_dir()))
        else:
            parser.print_help()
        return 0
    from lynkauto.gui import main as gui_main
    gui_main()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        print(f"执行失败：{error}", file=sys.stderr)
        sys.exit(1)
