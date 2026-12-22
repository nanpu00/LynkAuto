"""后台任务执行与通知汇总"""

from datetime import datetime

from lynkauto.services import dashboard, notifications, sessions, storage, tasks


# ---------------------------------------------------------------- 无界面执行（计划任务调用）

def build_push_text(kind, results, overview):
    acc = overview.get("account", {}) if overview else {}
    lines = []
    title = "领克自动助手"
    if kind == "sign":
        r = results.get("sign", {})
        title = "领克签到 · {0}".format("成功" if r.get("ok") else "失败")
        lines.append("**签到**：{0}".format(r.get("message") or ("成功" if r.get("ok") else "失败")))
    elif kind == "share":
        r = results.get("share", {})
        title = "领克分享 · {0}".format("成功" if r.get("ok") else "失败")
        lines.append("**分享热爱**：{0}".format(r.get("message") or ("成功" if r.get("ok") else "失败")))
        if r.get("link"):
            lines.append("**分享链接**：{0}".format(r.get("link")))
    else:
        ok = all(v.get("ok") for v in results.values())
        title = "领克每日任务 · {0}".format("成功" if ok else "部分失败")
        for key, label in (("sign", "签到"), ("share", "分享热爱")):
            r = results.get(key, {})
            lines.append("**{0}**：{1}".format(label, r.get("message") or ("成功" if r.get("ok") else "失败")))
            if key == "share" and r.get("link"):
                lines.append("**分享链接**：{0}".format(r.get("link")))
    lines.append("**账号**：{0}".format(acc.get("name") or "领克车主"))
    lines.append("**连续签到**：{0} 天 · **积分** {1} · **能量体** {2}".format(
        acc.get("streak", 0), acc.get("points", "--"), acc.get("energy", "--")))
    lines.append("**日期**：{0}".format(storage.today_str()))
    return title, "\n".join(lines)


def _expiry_notice(session):
    expiry = storage.parse_expiry(session.get("uaa_refresh_expire_at"))
    if not expiry:
        storage.log("刷新令牌有效期未知，无法计算剩余时间", "WARN")
        return "刷新令牌有效期未知", ""
    seconds = (expiry - datetime.now()).total_seconds()
    hours = max(0, int(seconds // 3600))
    left = "已过期" if seconds <= 0 else (
        "剩余不足 1 小时" if hours == 0 else "剩余约 {0} 天 {1} 小时".format(*divmod(hours, 24)))
    summary = "刷新令牌{0}，到期时间 {1:%Y-%m-%d %H:%M:%S}".format(left, expiry)
    storage.log(summary)
    if seconds >= 7 * 86400:
        return summary, ""
    key = "{0}/{1}/{2}".format(storage.today_str(), expiry.isoformat(), seconds <= 0)
    if storage.load_state().get("expiry_notice_sent") == key:
        return summary, ""
    return summary + "。请重新登录并导入新会话。", key


def run_headless(kind="all"):
    """计划任务入口：--run sign|share|all。返回退出码。"""
    kind = (kind or "all").lower()
    if kind not in ("sign", "share", "all"):
        kind = "all"
    storage.log("==== 计划任务开始：{0} ====".format(kind))
    session = sessions._ScheduledSession(storage.load_session())
    if not storage.session_ready(session):
        storage.log("尚未绑定账号，无法执行。请先导入账号会话（--import-session 文件路径）。", "ERROR")
        return 2
    results = {}
    if kind in ("sign", "all"):
        results["sign"] = tasks.action_sign(session)
        storage.log("签到结果: {0} - {1}".format("成功" if results["sign"]["ok"] else "失败", results["sign"]["message"]))
    if kind in ("share", "all"):
        results["share"] = tasks.action_share(session)
        storage.log("分享结果: {0} - {1} {2}".format(
            "成功" if results["share"]["ok"] else "失败", results["share"]["message"], results["share"].get("link", "")))
    dashboard.clear_overview_cache()
    overview = {}
    try:
        if all(r.get("ok") for r in results.values()):
            overview = dashboard.get_overview(force=True)
    except Exception:
        pass
    summary, notice_key = _expiry_notice(session)
    cfg = storage.load_config()
    push_cfg = cfg.get("push") or {}
    if push_cfg.get("enabled") and push_cfg.get("target"):
        title, text = build_push_text(kind, results, overview)
        if notice_key:
            title = "会话到期提醒 · " + title
        text += "\n" + summary
        if session.renewal:
            text += "\n" + session.renewal
        ok, _ = notifications.send_push(push_cfg, title, text)
        storage.log("推送结果: " + ("成功" if ok else "失败"))
        if ok and notice_key:
            state = storage.load_state()
            state["expiry_notice_sent"] = notice_key
            storage.save_state(state)
    else:
        storage.log("推送未启用，跳过")
    all_ok = all(v.get("ok") for v in results.values())
    storage.log("==== 计划任务结束：{0} ====".format("成功" if all_ok else "失败"))
    return 0 if all_ok else 1
