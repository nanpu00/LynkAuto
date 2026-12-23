"""仪表盘数据和缓存"""

import threading
import time
from datetime import datetime

from lynkauto.services import defaults, queries, sessions, storage


# ---------------------------------------------------------------- 概览

_overview_cache = {"ts": 0, "month": "", "data": None}
_overview_lock = threading.Lock()


def clear_overview_cache():
    with _overview_lock:
        _overview_cache["ts"] = 0
        _overview_cache["data"] = None


def get_overview(month=None, force=False):
    """汇总账号、今日状态、日历、配置。"""
    now = datetime.now()
    month = month or now.strftime("%Y-%m")
    with _overview_lock:
        if not force and _overview_cache["data"] is not None and _overview_cache["month"] == month \
                and time.time() - _overview_cache["ts"] < 12:
            return _overview_cache["data"]

    cfg = storage.load_config()
    st = storage.roll_state_day()
    session = storage.load_session()
    state_account = st.get("account") or {}
    data = {
        "ok": True,
        "need_setup": not storage.session_ready(session),
        "today": storage.today_str(),
        "account": {
            "name": session.get("name") or state_account.get("name") or "",
            "user_id": session.get("account_id") or state_account.get("user_id") or "",
            "streak": 0,
            "points": "--",
            "energy": "--",
        },
        "status": {
            "sign": st.get("sign", {"status": "none", "message": "", "time": ""}),
            "share": st.get("share", {"status": "none", "message": "", "time": "", "link": ""}),
        },
        "calendar": {"month": month, "available": False, "signed": [], "today": storage.today_str()},
        "schedule": cfg.get("schedule", {}),
        "tasks": cfg.get("tasks", {}),
        "push": cfg.get("push", {}),
        "token_ok": True,
        "notice": "",
    }
    if data["need_setup"]:
        return data

    token, day_info, err = sessions._query_with_session(session, queries.get_sign_day_info)
    if not token:
        data["token_ok"] = False
        data["notice"] = err or "登录态已失效，请重新绑定账号"
    else:
        day_err = err
        if day_err:
            if "401" in str(day_err) or "登录" in str(day_err) or "token" in str(day_err).lower():
                data["token_ok"] = False
                data["notice"] = "登录态已失效，请重新绑定账号"
            else:
                data["notice"] = day_err
        if day_info:
            if day_info.get("user_id"):
                if not session.get("uaa_device_id"):
                    session["uaa_device_id"] = day_info["user_id"]
                    session["account_id"] = day_info["user_id"]
                    storage.save_session(session)
                if not session.get("account_id"):
                    session["account_id"] = day_info["user_id"]
                    storage.save_session(session)
                data["account"]["user_id"] = session.get("account_id") or day_info["user_id"]
            if day_info.get("signed"):
                if (st.get("sign") or {}).get("status") != "success":
                    st["sign"] = {"status": "success", "message": "今日已签到", "time": (st.get("sign") or {}).get("time", "")}
                    storage.save_state(st)
                    data["status"]["sign"] = st["sign"]
            elif (st.get("sign") or {}).get("status") == "success":
                # 服务端显示未签而本地记录成功（极少见），以服务端为准
                st["sign"] = {"status": "none", "message": "", "time": ""}
                storage.save_state(st)
                data["status"]["sign"] = st["sign"]

        card = queries.get_sign_card(token)
        data["account"]["streak"] = card.get("streak", 0)

        tasks, task_error = queries.get_energy_tasks(token)
        if task_error and not data["notice"]:
            data["notice"] = task_error
        task10_done = ((tasks or {}).get(defaults.TASK_ID_SHARE) or {}).get("status") == 1
        if task10_done:
            if (st.get("share") or {}).get("status") != "success":
                st["share"] = {
                    "status": "success", "message": "分享热爱任务已完成",
                    "time": (st.get("share") or {}).get("time", ""),
                    "link": (st.get("share") or {}).get("link", ""),
                }
                storage.save_state(st)
                data["status"]["share"] = st["share"]
        elif not task_error and (st.get("share") or {}).get("status") == "success":
            st["share"] = {"status": "none", "message": "", "time": "", "link": ""}
            storage.save_state(st)
            data["status"]["share"] = st["share"]

        counts = queries.get_user_counts(token)
        if counts:
            if counts.get("point_balance") not in (None, ""):
                data["account"]["points"] = str(counts.get("point_balance"))
            if counts.get("growth") not in (None, ""):
                data["account"]["energy"] = str(counts.get("growth"))
        uinfo = queries.get_user_info(token)
        if uinfo.get("name"):
            data["account"]["name"] = uinfo["name"]
            if session.get("name") != uinfo["name"]:
                session["name"] = uinfo["name"]
                storage.save_session(session)
        elif not data["account"]["name"]:
            data["account"]["name"] = "领克车主"
        if data["account"]["name"] != (st.get("account") or {}).get("name"):
            st["account"] = {"name": data["account"]["name"], "user_id": data["account"]["user_id"]}
            storage.save_state(st)

        cal, cal_err = queries.get_calendar(token, month)
        data["calendar"]["available"] = cal is not None or month in (st.get("calendar_cache") or {})
        if cal is not None:
            data["calendar"]["signed"] = cal
            cache = st.get("calendar_cache") or {}
            cache[month] = {"signed": cal, "fetched_at": storage.now_str()}
            st["calendar_cache"] = cache
            storage.save_state(st)
        else:
            cached = ((st.get("calendar_cache") or {}).get(month) or {}).get("signed") or []
            data["calendar"]["signed"] = cached

    with _overview_lock:
        _overview_cache.update({"ts": time.time(), "month": month, "data": data})
    return data
