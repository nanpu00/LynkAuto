"""会话导入、导出与桌面账号绑定"""

import json
import os
import sys
from datetime import datetime

from lynkauto.services import dashboard, queries, sessions, storage


def import_session(path):
    raw = storage.read_json(path)
    session = storage._session_from_raw(raw)
    if not storage.session_ready(session):
        return False, "文件无效，请选择包含 token 或 refreshToken 的会话 JSON"
    session["uaa_device_id"] = session["uaa_device_id"] or session["account_id"]
    if not session["uaa_token"] and not session["uaa_device_id"]:
        return False, "仅提供 refreshToken 时还需要 deviceId 或 accountId"
    if session["uaa_refresh_token"] and (not session["uaa_token"] or storage.token_remaining_seconds(session) <= 300):
        if not session["uaa_device_id"]:
            info, error = queries.get_sign_day_info(session["uaa_token"])
            if error or not info or not info.get("user_id"):
                return False, error or "缺少 deviceId 或 accountId"
            session["uaa_device_id"] = info["user_id"]
        ok, error = sessions.refresh_session(session, persist=False)
        if not ok:
            return False, error
    elif session["uaa_expire_at"] and storage.token_remaining_seconds(session) <= 60:
        return False, "会话即将过期，请提供有效期更长的会话或 refreshToken"
    info, error = queries.get_sign_day_info(session["uaa_token"])
    if error or not info:
        return False, error or "无法验证账号"
    user_id = info.get("user_id") or session["account_id"]
    session["account_id"] = user_id
    session["uaa_device_id"] = session["uaa_device_id"] or user_id
    sessions._save_verified_session(session)
    storage.save_state({"date": storage.today_str(), "account": {"name": session["name"], "user_id": user_id}})
    dashboard.clear_overview_cache()
    return True, {"name": session["name"], "user_id": user_id}


def export_session(path=None):
    """导出当前会话 JSON。path 为 None 或 '-' 时返回 JSON 文本；否则写入文件。
    返回 (ok, text_or_filepath_or_error)。导出文件与 import_session 兼容。"""
    session = storage.load_session()
    if not storage.session_ready(session):
        return False, "尚未绑定账号，无法导出会话"
    now = datetime.now()
    expire = storage.parse_expiry(session.get("uaa_expire_at"))
    refresh_expire = storage.parse_expiry(session.get("uaa_refresh_expire_at"))
    token_expired = bool(expire and expire <= now)
    refresh_expired = bool(refresh_expire and refresh_expire <= now)
    if token_expired and (not session.get("uaa_refresh_token") or refresh_expired):
        return False, "会话已过期且无法续期，请重新读取微信登录态后再导出"
    # 尽量携带新 token；续期失败不阻断（refreshToken 仍有效，导入端可再续期）
    if session.get("uaa_refresh_token") and (not session.get("uaa_token") or storage.token_remaining_seconds(session) <= 300):
        try:
            sessions.refresh_session(session)
        except Exception as exc:
            storage.log("导出前续期失败: {0}".format(exc), "WARN")
    if not path or path == "-":
        return True, json.dumps(session, ensure_ascii=False, indent=2)
    target = os.path.abspath(os.path.expanduser(str(path)))
    if os.path.isdir(target):
        return False, "导出路径是目录，请指定文件名"
    parent = os.path.dirname(target)
    if not os.path.isdir(parent):
        return False, "导出目录不存在：{0}".format(parent)
    try:
        storage.write_json(target, session)
    except OSError as exc:
        return False, "写入导出文件失败：{0}".format(exc)
    storage.log("会话已导出: {0}".format(os.path.basename(target)))
    return True, target


def _scan_wechat_auth(progress=None):
    """按平台读取微信登录态：Windows 扫描进程内存，macOS 扫描微信 WebView 缓存。"""
    if sys.platform == "darwin":
        from lynkauto.platforms.macos import scan_wechat_auth
        return scan_wechat_auth(progress=progress)
    from lynkauto.platforms.windows import scan_wechat_auth
    return scan_wechat_auth(progress=progress)


def setup_from_memory(progress=None):
    """从微信读取凭据并完成账号绑定。返回 (ok, result_dict_or_error)。"""
    try:
        auth = _scan_wechat_auth(progress=progress)
    except Exception as exc:
        storage.log("读取微信登录态失败: {0}".format(exc), "WARN")
        return False, str(exc)

    session = {
        "uaa_token": storage.normalize_token(auth.get("token")),
        "uaa_refresh_token": storage.normalize_token(auth.get("refreshToken")),
        "uaa_expire_at": auth.get("expireAt") or 0,
        "uaa_refresh_expire_at": auth.get("refreshExpireAt") or 0,
        # 缓存响应自带用户中心 ID，可作为续期 deviceId 的候选
        "uaa_device_id": str(auth.get("userId") or ""),
        "account_id": str(auth.get("userId") or ""),
        "name": str(auth.get("name") or ""),
    }
    refreshed = False
    if not session["uaa_token"] or storage.token_remaining_seconds(session) <= 60:
        # 缓存里的 token 可能已过期，先用 refreshToken 换新（deviceId 取缓存中的用户 ID）
        ok, rerr = sessions.refresh_session(session, persist=False)
        if not ok:
            return False, "读取到的登录态已过期（{0}），请在微信中重新打开领克小程序并进入「我的」页后再试".format(rerr)
        refreshed = True
    info, err = queries.get_sign_day_info(session["uaa_token"])
    if err or not info:
        return False, "读取到的登录态验证失败（{0}），请在微信小程序里重新进入领克小程序后再试".format(err or "无响应")
    user_id = info.get("user_id") or session["account_id"]
    session["uaa_device_id"] = user_id or session["uaa_device_id"]
    session["account_id"] = user_id
    # 续期延长有效期
    if not refreshed or storage.token_remaining_seconds(session) <= 300:
        ok, rerr = sessions.refresh_session(session)
        if not ok:
            storage.log("绑定后续期失败: {0}".format(rerr), "WARN")
    uinfo = queries.get_user_info(session["uaa_token"])
    if uinfo.get("name"):
        session["name"] = uinfo["name"]
    storage.save_session(session)

    # 重置该账号的当日状态与日历缓存
    st = {
        "date": storage.today_str(),
        "sign": {"status": "success" if info.get("signed") else "none",
                 "message": "今日已签到" if info.get("signed") else "", "time": ""},
        "share": {"status": "none", "message": "", "time": "", "link": ""},
        "account": {"name": session.get("name") or "领克车主", "user_id": user_id},
        "calendar_cache": {},
    }
    storage.save_state(st)
    dashboard.clear_overview_cache()
    storage.log("账号绑定成功: {0} (userId={1})".format(storage.mask(session.get("name"), 2), storage.mask(user_id, 4)))
    return True, {"name": session.get("name") or "领克车主", "user_id": user_id}
