"""账号、签到日历和积分查询"""

import calendar
from datetime import datetime

from lynkauto.services import defaults, transport


def get_sign_day_info(token):
    resp = transport.h5_json("GET", defaults.API_BASE, defaults.EP_SIGN_INFO, token=token)
    if str(resp.get("code")) != "200":
        return None, "查询签到状态失败: {0} {1}".format(resp.get("code"), str(resp.get("message", ""))[:80])
    data = resp.get("data") or {}
    return {
        "signed": str(data.get("signStatus")) == "1",
        "user_id": str(data.get("userId") or ""),
        "date": data.get("date"),
    }, None


def get_sign_card(token):
    resp = transport.h5_json("GET", defaults.API_BASE, defaults.EP_SIGN_CARD, token=token)
    if str(resp.get("code")) != "200":
        return {"streak": 0, "card": 0}
    data = resp.get("data") or {}
    return {"streak": data.get("continueDays", 0) or 0, "card": data.get("signCardNumber", 0) or 0}


def get_calendar(token, month, year=None):
    """返回 (signed_dates list, err)。month: 'YYYY-MM' 或 int。"""
    if isinstance(month, str):
        try:
            y, m = [int(x) for x in month.split("-")[:2]]
        except Exception:
            now = datetime.now()
            y, m = now.year, now.month
    else:
        now = datetime.now()
        y, m = now.year, int(month)
    if year:
        y = int(year)
    last_day = calendar.monthrange(y, m)[1]
    body = {"startDate": "{0:04d}-{1:02d}-01".format(y, m),
            "endDate": "{0:04d}-{1:02d}-{2:02d}".format(y, m, last_day)}
    resp = transport.h5_json("POST", defaults.API_BASE, defaults.EP_SIGN_CALENDAR, token=token, body=body)
    if str(resp.get("code")) != "200":
        return None, "查询签到日历失败: {0} {1}".format(resp.get("code"), str(resp.get("message", ""))[:80])
    data = resp.get("data") or {}
    signed = []
    if isinstance(data, dict):
        for day, item in data.items():
            try:
                if isinstance(item, dict) and str(item.get("signStatus")) == "1":
                    signed.append(str(item.get("date") or day))
            except Exception:
                continue
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and str(item.get("signStatus")) == "1":
                signed.append(str(item.get("date")))
    signed = sorted(x for x in signed if x and x != "None")
    return signed, None


def get_energy_tasks(token):
    resp = transport.h5_json("GET", defaults.API_BASE, defaults.EP_TASKS_ENERGY, token=token)
    if str(resp.get("code")) != "200":
        return None, "查询任务列表失败: {0} {1}".format(resp.get("code"), str(resp.get("message", ""))[:80])
    data = resp.get("data") or {}
    tasks = {}
    for cat in data.get("catalogueList", []) or []:
        for t in cat.get("taskList", []) or []:
            tasks[str(t.get("taskId"))] = {
                "name": t.get("taskName"),
                "status": t.get("taskStatus"),
                "reward": t.get("rewardExplain"),
            }
    return tasks, None


def get_user_counts(token):
    resp = transport.h5_json("GET", defaults.API_BASE, defaults.EP_USER_COUNT, token=token)
    if str(resp.get("code")) != "success" or not isinstance(resp.get("data"), dict):
        return {}
    d = resp["data"]
    return {
        "growth": d.get("growth"),
        "point_balance": d.get("pointBalance"),
        "coupon_count": d.get("couponCount"),
    }


def get_user_info(token):
    resp = transport.h5_json("GET", defaults.API_BASE, defaults.EP_USER_INFO, token=token)
    if str(resp.get("code")) != "success" or not isinstance(resp.get("data"), dict):
        return {}
    d = resp["data"]
    return {
        "name": str(d.get("displayName") or d.get("nickName") or "").strip(),
        "user_id": str(d.get("id") or ""),
        "city": d.get("city") or "",
    }


def get_my_energy(token):
    resp = transport.h5_json("GET", defaults.API_BASE, defaults.EP_MY_ENERGY, token=token)
    if str(resp.get("code")) == "success" and isinstance(resp.get("data"), dict):
        return resp["data"]
    return {}
