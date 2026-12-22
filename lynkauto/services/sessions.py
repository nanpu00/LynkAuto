"""令牌续期和只读请求重试"""

import re

from lynkauto.services import defaults, notifications, queries, storage, transport


# ---------------------------------------------------------------- 会话与业务 API

def refresh_session(session, force=False, *, persist=True):
    """先用只读接口校验续期结果，再更新会话。"""
    refresh_token = storage.normalize_token(session.get("uaa_refresh_token"))
    device_id = str(session.get("uaa_device_id") or session.get("account_id") or "")
    if not refresh_token:
        return False, "缺少 refreshToken"
    if not device_id:
        return False, "缺少 deviceId（账号 userId）"
    params = {
        "refreshToken": refresh_token,
        "deviceId": device_id,
        "deviceType": "IOS",
        "appVersion": "4.2.0",
    }
    extra = {"OAUTH": "false", "x-requireToken": "false", "gl_dev_id": device_id}
    resp = transport.h5_json("GET", defaults.OAUTH_BASE, defaults.REFRESH_PATH, params=params, extra_headers=extra, timeout=25)
    if str(resp.get("code")) != "success":
        return False, "刷新失败: {0} {1}".format(resp.get("code"), str(resp.get("message", ""))[:80])
    dto = (resp.get("data") or {}).get("centerTokenDto") or {}
    new_token = storage.normalize_token(dto.get("token"))
    if not new_token:
        return False, "刷新响应缺少 token"
    candidate = dict(session, uaa_token=new_token,
                     uaa_refresh_token=storage.normalize_token(dto.get("refreshToken")) or refresh_token,
                     uaa_expire_at=dto.get("expireAt") or 0,
                     uaa_refresh_expire_at=dto.get("refreshExpireAt") or session.get("uaa_refresh_expire_at"))
    if candidate["uaa_expire_at"] and storage.token_remaining_seconds(candidate) <= 0:
        return False, "续期令牌已过期，未覆盖会话"
    info, error = queries.get_sign_day_info(new_token)
    if error or not info or (session.get("account_id") and not info.get("user_id")):
        return False, "续期验证失败，未覆盖会话：" + (error or "无账号信息")
    if session.get("account_id") and info.get("user_id") and str(info["user_id"]) != str(session["account_id"]):
        return False, "续期账号不一致，未覆盖会话"
    if persist:
        _save_verified_session(candidate)
    if isinstance(session, _ScheduledSession):
        session.reported_expiry = storage.parse_expiry(dto.get("refreshExpireAt"))
    session.update(candidate)
    return True, None


def _save_verified_session(session):
    storage.save_session(session)
    storage.write_json(storage.data_path("session.verified.json"), session)


def _query_with_session(session, query, force_refresh=False):
    """只重试未续期过的只读查询，业务写操作不进入重试路径。"""
    cached = not force_refresh and session.get("uaa_token") and storage.token_remaining_seconds(session) > 300
    token, err = ensure_token(session, force_refresh=force_refresh)
    if not token:
        return None, None, err
    result, err = query(token)
    if (cached and session.get("uaa_refresh_token") and err
            and re.search(r"(?:^|:\s*)(?:http_)?401\b|uaa\.oauthAccessToken\.not\.exist", str(err))):
        token, refresh_err = ensure_token(session, force_refresh=True)
        if not token:
            return None, None, refresh_err
        result, err = query(token)
    return token, result, err


def ensure_token(session, force_refresh=False):
    """返回 (token, err)。"""
    if not storage.session_ready(session):
        return None, "尚未绑定账号"
    if not force_refresh and session.get("uaa_token") and not session.get("uaa_refresh_token") and not session.get("uaa_expire_at"):
        return session["uaa_token"], None
    remaining = storage.token_remaining_seconds(session)
    if not force_refresh and session.get("uaa_token") and remaining > 300:
        return storage.normalize_token(session["uaa_token"]), None
    before = storage.parse_expiry(session.get("uaa_refresh_expire_at"))
    try:
        ok, err = refresh_session(session)
    except Exception:
        if isinstance(session, _ScheduledSession):
            session.report_renewal(before, False)
        raise
    if isinstance(session, _ScheduledSession):
        session.report_renewal(before, ok)
    if ok:
        return storage.normalize_token(session["uaa_token"]), None
    # 续期失败但当前 token 仍有效，可短期继续使用
    if not force_refresh and session.get("uaa_token") and storage.token_remaining_seconds(session) > 60:
        return storage.normalize_token(session["uaa_token"]), None
    return None, err


class _ScheduledSession(dict):
    """监控信息只留在本次任务中，不写入会话 JSON。"""
    renewal = ""
    failure_sent = False
    reported_expiry = None

    def report_renewal(self, before, ok):
        after = self.reported_expiry
        if not ok:
            self.renewal = "刷新令牌续期失败，请检查网络并重新登录，导入新会话。"
            storage.log(self.renewal, "WARN")
            if not self.failure_sent:
                cfg = storage.load_config().get("push") or {}
                if cfg.get("enabled") and cfg.get("target"):
                    self.failure_sent, _ = notifications.send_push(cfg, "领克会话续期失败", self.renewal)
                    storage.log("续期失败提醒推送" + ("成功" if self.failure_sent else "失败"))
            return
        if not before or not after:
            change = "有效期信息不足，无法确认是否顺延"
        elif after > before:
            change = "已顺延"
        elif after == before:
            change = "未顺延"
        else:
            change = "有效期缩短"
        self.renewal = "刷新令牌{0}（{1} → {2}）".format(
            change, before or "未知", after or "未知")
        storage.log(self.renewal)
