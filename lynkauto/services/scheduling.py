"""系统任务注册与配置保存"""

import os
import re
import subprocess
import sys

from lynkauto.services import dashboard, defaults, storage


# ---------------------------------------------------------------- Windows 计划任务

def _ps_quote(s):
    return "'" + str(s).replace("'", "''") + "'"


def _valid_time(t):
    return bool(re.match(r"^([01]\d|2[0-3]):[0-5]\d$", str(t or "").strip()))


def _task_command(kind):
    if getattr(sys, "frozen", False):
        return sys.executable, "--run {0}".format(kind)
    script = os.path.join(defaults.PROJECT_ROOT, "app_main.py")
    return sys.executable, '"{0}" --run {1}'.format(script, kind)


def install_schedule(enabled, sign_time, share_time):
    """注册/更新两个每日计划任务（签到、分享）。返回 tasks dict。"""
    exe_for_task, _ = _task_command("sign")
    tasks = {
        "sign": {"name": defaults.TASK_SIGN_NAME, "time": sign_time if enabled else "", "registered": False, "error": "", "exe": exe_for_task},
        "share": {"name": defaults.TASK_SHARE_NAME, "time": share_time if enabled else "", "registered": False, "error": "", "exe": exe_for_task},
    }
    if enabled:
        if not _valid_time(sign_time) or not _valid_time(share_time):
            for k in tasks:
                tasks[k]["error"] = "时间格式应为 HH:MM"
            return tasks

    if sys.platform == "darwin":
        from lynkauto.schedule import apply_launch_agents
        apply_launch_agents(tasks, enabled, storage.get_data_dir())
        return tasks
    if os.name != "nt":
        for task in tasks.values():
            task["error"] = "请使用 --cron 生成定时任务"
        return tasks

    exe, sign_args = _task_command("sign")
    _, share_args = _task_command("share")
    workdir = os.path.dirname(exe) if getattr(sys, "frozen", False) else defaults.PROJECT_ROOT
    lines = [
        "$ErrorActionPreference = 'SilentlyContinue'",
    ]
    if enabled:
        lines += [
            "$exe = {0}".format(_ps_quote(exe)),
            "$workdir = {0}".format(_ps_quote(workdir)),
            "$user = \"$env:USERDOMAIN\\$env:USERNAME\"",
            "function Set-LynkTask($name, $time, $arg, $desc) {",
            "  $action = New-ScheduledTaskAction -Execute $exe -Argument $arg -WorkingDirectory $workdir",
            "  $trigger = New-ScheduledTaskTrigger -Daily -At $time",
            "  $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -MultipleInstances IgnoreNew",
            "  $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited",
            "  Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description $desc -Force | Out-Null",
            "}",
            "Set-LynkTask {0} {1} {2} 'LynkAuto daily sign-in'".format(
                _ps_quote(defaults.TASK_SIGN_NAME), _ps_quote(sign_time), _ps_quote(sign_args)),
            "Set-LynkTask {0} {1} {2} 'LynkAuto daily share task'".format(
                _ps_quote(defaults.TASK_SHARE_NAME), _ps_quote(share_time), _ps_quote(share_args)),
            "$ok1 = [bool](Get-ScheduledTask -TaskName {0} -ErrorAction SilentlyContinue)".format(_ps_quote(defaults.TASK_SIGN_NAME)),
            "$ok2 = [bool](Get-ScheduledTask -TaskName {0} -ErrorAction SilentlyContinue)".format(_ps_quote(defaults.TASK_SHARE_NAME)),
            "Write-Output ('SIGN=' + $ok1)",
            "Write-Output ('SHARE=' + $ok2)",
        ]
    else:
        lines += [
            "Unregister-ScheduledTask -TaskName {0} -Confirm:$false".format(_ps_quote(defaults.TASK_SIGN_NAME)),
            "Unregister-ScheduledTask -TaskName {0} -Confirm:$false".format(_ps_quote(defaults.TASK_SHARE_NAME)),
            "Write-Output 'SIGN=False'",
            "Write-Output 'SHARE=False'",
        ]

    script_path = storage.data_path("apply_schedule.ps1")
    with open(script_path, "w", encoding="utf-8-sig") as f:
        f.write("\r\n".join(lines) + "\r\n")
    try:
        creation = 0x08000000 if os.name == "nt" else 0
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script_path],
            capture_output=True, timeout=90, creationflags=creation,
        )
        out = (proc.stdout or b"").decode("utf-8", "replace") + (proc.stderr or b"").decode("utf-8", "replace")
    except Exception as exc:
        for k in tasks:
            tasks[k]["error"] = "调用计划任务失败: {0}".format(exc)
        return tasks

    if not enabled:
        storage.log("已关闭定时任务")
        return tasks
    sign_ok = "SIGN=True" in out
    share_ok = "SHARE=True" in out
    tasks["sign"]["registered"] = sign_ok
    tasks["share"]["registered"] = share_ok
    if not sign_ok:
        tasks["sign"]["error"] = (out.strip()[:200] or "注册失败")
    if not share_ok:
        tasks["share"]["error"] = (out.strip()[:200] or "注册失败")
    storage.log("计划任务已应用: sign={0} {1} ({2}), share={3} {4} ({5})".format(
        sign_time, sign_ok, tasks["sign"]["error"], share_time, share_ok, tasks["share"]["error"]))
    return tasks


def apply_schedule_and_save(enabled, sign_time, share_time):
    cfg = storage.load_config()
    cfg["schedule"] = {"enabled": bool(enabled), "sign_time": sign_time, "share_time": share_time}
    tasks = install_schedule(bool(enabled), sign_time, share_time)
    cfg["tasks"] = tasks
    dashboard.clear_overview_cache()
    storage.save_config(cfg)
    return cfg
