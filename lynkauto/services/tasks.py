"""签到与分享任务"""

import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from lynkauto.services import defaults, queries, sessions, storage, transport


# ---------------------------------------------------------------- 签到 / 分享动作

def get_sign_secret(token):
    resp, _, _ = transport.native_json("GET", defaults.API_BASE, defaults.EP_SIGN_SECRET, token=token,
                             extra_headers={"X-Scene-Code": "SIGN_IN"})
    if str(resp.get("code")) != "success":
        return None, None, "获取场景密钥失败: {0} {1}".format(resp.get("code"), str(resp.get("message", ""))[:80])
    data = resp.get("data") or {}
    secret = data.get("secret")
    if not secret:
        return None, None, "场景密钥响应缺少 secret"
    return secret, data.get("sceneCode") or "SIGN_IN", None


def do_sign(token):
    """原生渠道安全签到。返回 (ok, message)。"""
    last_err = None
    for attempt in range(2):
        secret, scene, err = get_sign_secret(token)
        if err:
            last_err = err
            break
        body = b"{}"
        headers, ts, nonce = transport.build_native_headers(
            "POST", defaults.EP_SIGN_SECURED, token, body, extra={"use_security": "true"}
        )
        scene_params = json.dumps({"path": "/sign/upgrade/secured"}, separators=(",", ":"))
        raw_sig = "{0}|{1}|{2}|{3}|{4}".format(ts, nonce, scene_params, scene, secret)
        headers["X-Signature"] = hashlib.sha256(raw_sig.encode("utf-8")).hexdigest()
        req = urllib.request.Request(defaults.API_BASE + defaults.EP_SIGN_SECURED, data=body, headers=headers, method="POST")
        parsed = transport._urllib_json(req, 25)
        code = str(parsed.get("code"))
        if code == "40002" and attempt == 0:
            storage.log("签到密钥已轮转（40002），重取密钥后重试", "WARN")
            continue
        if code != "200":
            last_err = "签到失败: {0} {1}".format(code, str(parsed.get("message", ""))[:80])
            break
        data = parsed.get("data") or {}
        rewards = []
        if data.get("rewardEnergyNumber"):
            rewards.append("+{0} 能量体".format(data["rewardEnergyNumber"]))
        if data.get("rewardPointNumber"):
            rewards.append("+{0} Co积分".format(data["rewardPointNumber"]))
        if data.get("rewardSignCardNumber"):
            rewards.append("+{0} 补签卡".format(data["rewardSignCardNumber"]))
        tip = data.get("messageTip") or "签到成功"
        if data.get("todayFirstSign") is False:
            tip = "今日已签到"
        return True, "{0}（{1}）".format(tip, "，".join(rewards) if rewards else "无新增奖励")

    # 旧版原生接口兜底
    for path in (defaults.EP_SIGN_UPGRADE, defaults.EP_SIGN_OLD):
        resp, _, _ = transport.native_json("POST", defaults.API_BASE, path, token=token, body={},
                                 extra_headers={"use_security": "true"})
        if str(resp.get("code")) == "200":
            data = resp.get("data") or {}
            return True, "签到成功（{0}）".format(data.get("messageTip") or "旧版接口")
        last_err = "签到失败: {0} {1}".format(resp.get("code"), str(resp.get("message", ""))[:80])
    return False, last_err or "签到失败"


def build_share_url(content_id, share_code):
    deeplink = "lynkco://wx/?routeUrl=/pages/exploration/article/index.js?id={0}".format(content_id)
    return defaults.SHARE_URL_TEMPLATE.format(
        cid=content_id,
        is_share=urllib.parse.quote(deeplink, safe=""),
        code=share_code,
    )


def pick_article():
    resp = transport.h5_json("GET", defaults.API_BASE, defaults.EP_EXPLORE_LIST, params={"pageNum": "1", "pageSize": "5"})
    items = (((resp.get("data") or {}).get("queryResult") or {}).get("items") or [])
    for it in items:
        if it.get("id"):
            return str(it["id"]), str(it.get("title") or ""), None
    return None, None, "获取推荐文章失败"


def do_share_task(token, fallback_content_id=None):
    """完成「分享热爱」任务。返回 (ok, message, link)。"""
    content_id, title, err = pick_article()
    if err or not content_id:
        content_id = fallback_content_id or defaults.DEFAULT_CONTENT_ID
        title = ""
    deeplink = "lynkco://wx/?routeUrl=/pages/exploration/article/index.js?id={0}".format(content_id)
    page_url = "{0}?id={1}&isShare={2}".format(defaults.SHARE_PAGE, content_id, urllib.parse.quote(deeplink, safe=""))
    risk_info = json.dumps({
        "openTimeStamp": int(time.time() * 1000),
        "shareContentType": 1,
        "shareContentURL": page_url,
    }, separators=(",", ":"))
    code_resp = transport.h5_json(
        "GET", defaults.API_BASE, defaults.EP_SHARE_CODE, token=token,
        extra_headers={
            "use_security": "true",
            "risk_type": "1",
            "appVersion": "4.3.1",
            "risk_request_info": risk_info,
        },
    )
    if str(code_resp.get("code")) != "success":
        return False, "获取 shareCode 失败: {0} {1}".format(
            code_resp.get("code"), str(code_resp.get("message", ""))[:80]), None
    share_code = code_resp.get("data")
    if not isinstance(share_code, str) or not re.match(r"^[A-Fa-f0-9]{16,}$", share_code):
        return False, "shareCode 格式异常", None
    event = {"businessNo": content_id,
             "eventData": {"firstClassification": "文章", "secondClassification": ""}}
    steps = [
        ("reporting", defaults.EP_SHARE_REPORTING, {"type": "99"}, token, event),
        ("countingservice", defaults.EP_SHARE_COUNT, {"itemId": content_id, "types": "ShareCount"}, token, {}),
        ("shareReporting", defaults.EP_SHARE_VIEW, {"shareCode": share_code}, None, event),
    ]
    for name, path, params, tok, body in steps:
        resp = transport.h5_json("POST", defaults.API_BASE, path, token=tok, params=params, body=body)
        if str(resp.get("code")) != "success":
            return False, "分享步骤 {0} 失败: {1} {2}".format(
                name, resp.get("code"), str(resp.get("message", ""))[:80]), None
    time.sleep(1.2)
    tasks, _ = queries.get_energy_tasks(token)
    done = ((tasks or {}).get(defaults.TASK_ID_SHARE) or {}).get("status") == 1
    link = build_share_url(content_id, share_code)
    if done:
        return True, "分享热爱任务已完成（文章：{0}）".format(title or content_id), link
    return True, "分享上报已提交（文章：{0}）".format(title or content_id), link


# ---------------------------------------------------------------- 动作封装（写状态）

def action_sign(session=None, force_refresh=False):
    """执行签到（幂等）。返回 dict: ok, status, message, already"""
    session = session if session is not None else storage.load_session()
    token, info, info_err = sessions._query_with_session(session, queries.get_sign_day_info, force_refresh)
    if info_err:
        storage.record_result("sign", False, info_err)
        return {"ok": False, "status": "failed", "message": info_err}
    if info.get("user_id") and not session.get("uaa_device_id"):
        session["uaa_device_id"] = info["user_id"]
        session["account_id"] = info["user_id"]
        storage.save_session(session)
    if info.get("signed"):
        msg = "今日已签到"
        storage.record_result("sign", True, msg)
        return {"ok": True, "status": "success", "message": msg, "already": True}
    ok, msg = do_sign(token)
    if ok:
        time.sleep(0.8)
        check, _ = queries.get_sign_day_info(token)
        if check and check.get("signed"):
            msg = msg + " · 已复核"
    storage.record_result("sign", ok, msg)
    return {"ok": ok, "status": "success" if ok else "failed", "message": msg, "already": False}


def action_share(session=None, force_refresh=False):
    session = session if session is not None else storage.load_session()
    token, tasks, task_err = sessions._query_with_session(session, queries.get_energy_tasks, force_refresh)
    if task_err:
        storage.record_result("share", False, task_err)
        return {"ok": False, "status": "failed", "message": task_err, "link": ""}
    if ((tasks or {}).get(defaults.TASK_ID_SHARE) or {}).get("status") == 1:
        st = storage.load_state()
        link = (st.get("share") or {}).get("link") or ""
        msg = "分享热爱任务今日已完成"
        storage.record_result("share", True, msg, link)
        return {"ok": True, "status": "success", "message": msg, "already": True, "link": link}
    cfg = storage.load_config()
    ok, msg, link = do_share_task(token, cfg.get("share_content_id") or None)
    storage.record_result("share", ok, msg, link)
    return {"ok": ok, "status": "success" if ok else "failed", "message": msg, "link": link or ""}
