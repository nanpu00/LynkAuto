"""推送渠道与消息发送"""

import json
import urllib.error
import urllib.parse
import urllib.request


# ---------------------------------------------------------------- 推送

def _urlopen_json(url, payload=None, timeout=15, form=False):
    if payload is None:
        data = None
        headers = {"User-Agent": "LynkAuto/1.0"}
    elif form:
        data = urllib.parse.urlencode(payload).encode("utf-8")
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
    else:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json"}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")[:300]
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")[:300]
    except Exception as exc:
        return 0, str(exc)


def detect_push_type(target):
    t = (target or "").lower()
    if "qyapi.weixin.qq.com" in t:
        return "wecom"
    if "oapi.dingtalk.com" in t:
        return "dingtalk"
    if "feishu.cn" in t or "larksuite.com" in t:
        return "feishu"
    return ""


def send_push(push_cfg, title, text):
    """返回 (ok, detail)。"""
    if not push_cfg or not push_cfg.get("enabled"):
        return False, "推送未启用"
    target = str(push_cfg.get("target") or "").strip()
    ptype = str(push_cfg.get("type") or "wecom").strip()
    if not target:
        return False, "未填写推送地址/Key"
    detected = detect_push_type(target)
    if detected and ptype in ("wecom", "dingtalk", "feishu", "custom", ""):
        ptype = detected

    markdown = "### {0}\n\n{1}".format(title, text.replace("\n", "\n\n"))
    try:
        if ptype == "wecom":
            status, body = _urlopen_json(target, {"msgtype": "markdown", "markdown": {"content": markdown}})
        elif ptype == "dingtalk":
            status, body = _urlopen_json(target, {"msgtype": "markdown", "markdown": {"title": title, "text": markdown}})
        elif ptype == "feishu":
            status, body = _urlopen_json(target, {"msg_type": "text", "content": {"text": "{0}\n{1}".format(title, text)}})
        elif ptype == "pushplus":
            token = target.rstrip("/").split("/")[-1]
            status, body = _urlopen_json("https://www.pushplus.plus/send",
                                         {"token": token, "title": title, "content": text, "template": "markdown"})
        elif ptype == "serverchan":
            key = target.rstrip("/").split("/")[-1]
            status, body = _urlopen_json("https://sctapi.ftqq.com/{0}.send".format(key),
                                         {"title": title, "desp": text}, form=True)
        elif ptype == "bark":
            if target.startswith("http"):
                base = target.rstrip("/")
            else:
                base = "https://api.day.app/" + target.strip("/")
            status, body = _urlopen_json(base, {"title": title, "body": text})
        else:
            status, body = _urlopen_json(target, {"title": title, "text": text, "content": text})
    except Exception as exc:
        return False, "推送异常: {0}".format(exc)
    ok = 200 <= status < 300
    return ok, "HTTP {0} {1}".format(status, body[:120])
