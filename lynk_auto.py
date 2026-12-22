#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LynkAuto 核心模块：签名请求、会话续期、签到、分享、账号信息、推送、定时任务、微信内存读取。"""

import base64
import calendar
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

# ---------------------------------------------------------------- 常量

APP_NAME = "LynkAuto"
OAUTH_BASE = "https://app-services.lynkco.com.cn"
API_BASE = "https://app-api-gw-toc.lynkco.com"

REFRESH_PATH = "/auth/login/refresh"
EP_SIGN_INFO = "/up/api/v1/user/sign/day/info"
EP_SIGN_CALENDAR = "/up/api/v1/user/sign/sign/info"
EP_SIGN_CARD = "/up/api/v1/userReward/getContinueDaysAndSignCard"
EP_SIGN_SECURED = "/up/api/v1/user/sign/upgrade/secured"
EP_SIGN_UPGRADE = "/up/api/v1/user/sign/upgrade"
EP_SIGN_OLD = "/up/api/v1/user/sign"
EP_SIGN_SECRET = "/app/signature/secret"
EP_TASKS_ENERGY = "/up/api/v1/user/collection/detail/energy"
EP_MY_ENERGY = "/app/energy/myEnergy"
EP_EXPLORE_LIST = "/app/explore/home-page/v3/list"
EP_SHARE_CODE = "/app/v1/task/getShareCode"
EP_SHARE_REPORTING = "/app/v1/task/reporting"
EP_SHARE_COUNT = "/app/explore/home-page/article/countingservice/add"
EP_SHARE_VIEW = "/app/v1/task/shareReporting"
EP_USER_COUNT = "/wx-miniprogram/v2/user/manage/all/count"
EP_USER_INFO = "/wx-miniprogram/setUp/user/self/info"

CA_KEY = "204644386"
CA_SIGN_HEADERS = "X-Ca-Key,X-Ca-Timestamp,X-Ca-Nonce,X-Ca-Signature-Method"

NATIVE_KEY = "203760416"
NATIVE_APPCODE = "SWGeelyCode"

SHARE_PAGE = "https://h5.lynkco.com/app-h5/dist/web/pages/exploration/article/index.html"
SHARE_URL_TEMPLATE = SHARE_PAGE + "?id={cid}&isShare={is_share}&shareCode={code}"
DEFAULT_CONTENT_ID = "2072260486405246976"
TASK_ID_SIGN = "8"
TASK_ID_SHARE = "10"

TASK_SIGN_NAME = "LynkAuto_Sign"
TASK_SHARE_NAME = "LynkAuto_Share"
LEGACY_TASK_NAME = "LynkCoDaily"

PUSH_TYPES = {
    "wecom": "企业微信机器人",
    "dingtalk": "钉钉机器人",
    "feishu": "飞书机器人",
    "pushplus": "PushPlus",
    "serverchan": "Server酱",
    "bark": "Bark",
    "custom": "自定义 Webhook",
}

DEFAULT_CONFIG = {
    "schedule": {"enabled": os.name == "nt", "sign_time": "09:00", "share_time": "09:20"},
    "push": {"enabled": False, "type": "wecom", "target": ""},
    "share_content_id": "",
    "tasks": {
        "sign": {"name": TASK_SIGN_NAME, "time": "", "registered": False, "error": ""},
        "share": {"name": TASK_SHARE_NAME, "time": "", "registered": False, "error": ""},
    },
}


# ---------------------------------------------------------------- 路径与日志

def get_data_dir():
    env = os.environ.get("LYNK_DATA_DIR", "").strip()
    if env:
        d = os.path.abspath(os.path.expanduser(env))
    elif sys.platform == "darwin":
        d = os.path.expanduser("~/Library/Application Support/" + APP_NAME)
    elif sys.platform.startswith("linux"):
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        d = os.path.join(base, APP_NAME)
    else:
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or os.path.expanduser("~")
        d = os.path.join(base, APP_NAME)
    if not env and not os.path.exists(d):
        legacy = os.path.join(os.path.dirname(d), "LynkCoDaily")
        if os.path.isdir(legacy):
            d = legacy
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d


def data_path(*parts):
    return os.path.join(get_data_dir(), *parts)


LOG_LOCK = threading.Lock()


def log(msg, level="INFO"):
    line = "[{0}] [{1}] {2}".format(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), level, msg)
    if sys.stdout is not None:
        try:
            print(line, flush=True)
        except Exception:
            pass
    try:
        path = data_path("app.log")
        with LOG_LOCK:
            if os.path.isfile(path) and os.path.getsize(path) > 1024 * 1024:
                old = path + ".old"
                if os.path.exists(old):
                    os.remove(old)
                os.replace(path, old)
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
    except Exception:
        pass


def resource_path(rel):
    """兼容 PyInstaller 打包后的资源路径。"""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        p = os.path.join(base, rel)
        if os.path.exists(p):
            return p
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), rel)


# ---------------------------------------------------------------- 基础工具

def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_str():
    return datetime.now().strftime("%Y-%m-%d")


def normalize_token(value):
    s = str(value or "").strip()
    if s.lower().startswith("bearer"):
        s = s[6:].strip()
    return s


def mask(value, keep=4):
    if not value:
        return "(空)"
    s = str(value)
    if len(s) <= keep * 2:
        return s[:keep] + "***"
    return s[:keep] + "***" + s[-keep:]


def read_json(path):
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _signing_secret(name):
    config = read_json(data_path("secrets.json"))
    value = config.get(name) if isinstance(config, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise RuntimeError(f"请在应用数据目录的 secrets.json 中配置 {name}")
    return value.strip()


def write_json(path, obj):
    directory = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".lynk-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        return True
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def parse_expiry(value):
    if value in (None, "", 0, "0"):
        return None
    try:
        if isinstance(value, (int, float)):
            ts = value / 1000 if value > 1e12 else value
            return datetime.fromtimestamp(ts)
        if isinstance(value, str):
            text = value.strip().replace("Z", "+00:00")
            try:
                dt = datetime.fromisoformat(text)
            except ValueError:
                return None
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone(timedelta(hours=8)))
            return dt.astimezone().replace(tzinfo=None)
    except Exception:
        return None


def token_remaining_seconds(session):
    exp = parse_expiry(session.get("uaa_expire_at"))
    if not exp:
        return -1
    return int((exp - datetime.now()).total_seconds())


# ---------------------------------------------------------------- 配置 / 会话 / 状态

def _deep_merge(base, override):
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config():
    cfg = read_json(data_path("config.json"))
    return _deep_merge(DEFAULT_CONFIG, cfg if isinstance(cfg, dict) else {})


def save_config(cfg):
    write_json(data_path("config.json"), cfg)


def _session_from_raw(data):
    if not isinstance(data, dict):
        return {}
    return {
        "uaa_token": normalize_token(data.get("uaa_token") or data.get("token")),
        "uaa_refresh_token": normalize_token(
            data.get("uaa_refresh_token") or data.get("refreshToken") or data.get("refresh_token")
        ),
        "uaa_expire_at": data.get("uaa_expire_at") or data.get("expireAt") or 0,
        "uaa_refresh_expire_at": data.get("uaa_refresh_expire_at") or data.get("refreshExpireAt") or 0,
        "uaa_device_id": str(data.get("uaa_device_id") or data.get("deviceId") or data.get("device_id") or ""),
        "account_id": str(data.get("account_id") or data.get("accountId") or ""),
        "name": str(data.get("name") or ""),
    }


def load_session():
    path = data_path("session.json")
    data = read_json(path)
    if os.name == "nt" and not isinstance(data, dict):
        # 首次运行：尝试从 exe/脚本目录的 .lynkco_session.json 迁移
        for candidate in (
            os.path.join(os.path.dirname(os.path.abspath(sys.executable)), ".lynkco_session.json"),
            resource_path(".lynkco_session.json"),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), ".lynkco_session.json"),
        ):
            raw = read_json(candidate)
            if isinstance(raw, dict) and (raw.get("uaa_token") or raw.get("uaa_refresh_token")):
                data = raw
                break
    session = _session_from_raw(data or {})
    if not session.get("uaa_device_id") and session.get("account_id"):
        session["uaa_device_id"] = session["account_id"]
    return session


def save_session(session):
    write_json(data_path("session.json"), session)


def session_ready(session):
    return bool(session.get("uaa_token") or session.get("uaa_refresh_token"))


def load_state():
    st = read_json(data_path("state.json"))
    if not isinstance(st, dict):
        st = {}
    st.setdefault("date", today_str())
    st.setdefault("sign", {"status": "none", "message": "", "time": ""})
    st.setdefault("share", {"status": "none", "message": "", "time": "", "link": ""})
    st.setdefault("account", {"name": "", "user_id": ""})
    st.setdefault("calendar_cache", {})
    return st


def save_state(st):
    write_json(data_path("state.json"), st)


def roll_state_day(st=None):
    st = st if st is not None else load_state()
    today = today_str()
    if st.get("date") != today:
        st["date"] = today
        st["sign"] = {"status": "none", "message": "", "time": ""}
        st["share"] = {"status": "none", "message": "", "time": "", "link": ""}
    return st


def record_result(kind, ok, message, link=None):
    st = roll_state_day()
    key = "sign" if kind == "sign" else "share"
    entry = {
        "status": "success" if ok else "failed",
        "message": message or ("成功" if ok else "失败"),
        "time": datetime.now().strftime("%H:%M:%S"),
    }
    if key == "share":
        entry["link"] = link or st.get(key, {}).get("link", "")
    st[key] = entry
    save_state(st)
    return st


# ---------------------------------------------------------------- H5 渠道签名与请求

def build_h5_signature(method, path, params=None, ts_ms=None, nonce=None, *, secret=None):
    ts = str(int(time.time() * 1000)) if ts_ms is None else str(ts_ms)
    nce = str(uuid.uuid4()).upper() if nonce is None else nonce
    sign_headers = {
        "X-Ca-Key": CA_KEY,
        "X-Ca-Nonce": nce,
        "X-Ca-Signature-Method": "HmacSHA256",
        "X-Ca-Timestamp": ts,
    }
    signed_path = path
    if params:
        query = urllib.parse.urlencode(sorted(params.items()))
        signed_path = "{0}?{1}".format(path, query) if query else path
    parts = [method.upper(), "*/*", "", "application/json", ""]
    for key in ("X-Ca-Key", "X-Ca-Nonce", "X-Ca-Signature-Method", "X-Ca-Timestamp"):
        parts.append("{0}:{1}".format(key, sign_headers[key]))
    parts.append(signed_path)
    string_to_sign = "\n".join(parts)
    signature = base64.b64encode(
        hmac.new((secret or _signing_secret("CA_SECRET")).encode("utf-8"), string_to_sign.encode("utf-8"), hashlib.sha256).digest()
    ).decode("ascii")
    headers = dict(sign_headers)
    headers["X-Ca-Signature-Headers"] = CA_SIGN_HEADERS
    headers["X-Ca-Signature"] = signature
    headers["Accept"] = "*/*"
    return headers


def _urllib_json(req, timeout, verbose=False):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        err_header = exc.headers.get("X-Ca-Error-Message", "")
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                parsed.setdefault("code", "http_{0}".format(exc.code))
                parsed.setdefault("message", err_header or raw[:200])
                return parsed
        except Exception:
            pass
        return {"code": "http_{0}".format(exc.code), "message": err_header or raw[:200]}
    except (urllib.error.URLError, OSError) as exc:
        return {"code": "network_error", "message": str(exc)}
    try:
        parsed = json.loads(raw) if raw else {}
        if not isinstance(parsed, dict):
            parsed = {"code": "invalid_response", "message": str(parsed)[:200]}
        return parsed
    except Exception as exc:
        return {"code": "invalid_json", "message": "{0}: {1}".format(exc, raw[:200])}


def h5_json(method, base, path, token=None, body=None, params=None,
            extra_headers=None, timeout=25, verbose=False):
    url = base.rstrip("/") + path
    if params:
        query = urllib.parse.urlencode(sorted(params.items()))
        url = "{0}?{1}".format(url, query)
    headers = build_h5_signature(method, path, params)
    headers["Content-Type"] = "application/json"
    tok = normalize_token(token)
    if tok:
        headers["token"] = tok
    if extra_headers:
        headers.update(extra_headers)
    body_bytes = None
    if body is not None:
        body_bytes = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    elif method.upper() in ("POST", "PUT", "PATCH"):
        body_bytes = b""
    req = urllib.request.Request(url, data=body_bytes, headers=headers, method=method.upper())
    if verbose:
        log("H5 {0} {1}".format(method.upper(), url))
    return _urllib_json(req, timeout, verbose)


# ---------------------------------------------------------------- 原生渠道签名与请求

def build_native_headers(method, path_with_query, token=None, body_bytes=None,
                         ts_ms=None, nonce=None, date=None, extra=None, *, secret=None):
    method = method.upper()
    ts = str(int(time.time() * 1000)) if ts_ms is None else str(ts_ms)
    nce = str(uuid.uuid4()).lower() if nonce is None else nonce
    date_str = date or format_datetime(datetime.now(timezone.utc), usegmt=True)
    if method == "GET":
        content_type = "application/x-www-form-urlencoded; charset=utf-8"
    else:
        content_type = "application/json; charset=utf-8"
    content_md5 = ""
    if body_bytes is not None:
        content_md5 = base64.b64encode(hashlib.md5(body_bytes).digest()).decode("ascii")
    accept = "application/json; charset=utf-8"
    signed = {}
    tok = str(token or "").strip()
    if tok:
        signed["token"] = tok
    signed["x-ca-appcode"] = NATIVE_APPCODE
    signed["x-ca-key"] = NATIVE_KEY
    signed["x-ca-nonce"] = nce
    signed["x-ca-timestamp"] = ts
    lines = [method, accept, content_md5, content_type, date_str]
    for key in sorted(signed):
        lines.append("{0}:{1}".format(key, signed[key]))
    lines.append(path_with_query)
    string_to_sign = "\n".join(lines)
    signature = base64.b64encode(
        hmac.new((secret or _signing_secret("NATIVE_SECRET")).encode("utf-8"), string_to_sign.encode("utf-8"), hashlib.sha256).digest()
    ).decode("ascii")
    headers = {
        "Accept": accept,
        "Content-Type": content_type,
        "Date": date_str,
        "X-Ca-Appcode": NATIVE_APPCODE,
        "Ca_version": "1",
        "X-Ca-Key": NATIVE_KEY,
        "X-Ca-Nonce": nce,
        "X-Ca-Timestamp": ts,
        "X-Ca-Signature-Method": "HmacSHA256",
        "X-Ca-Signature-Headers": ",".join(sorted(signed.keys())),
        "X-Ca-Signature": signature,
        "User-Agent": "ALIYUN-ANDROID-UA",
    }
    if content_md5:
        headers["Content-MD5"] = content_md5
    if tok:
        headers["token"] = tok
    if extra:
        headers.update(extra)
    return headers, ts, nce


def native_json(method, base, path, token=None, body=None, params=None,
                extra_headers=None, timeout=25, verbose=False):
    method = method.upper()
    token = normalize_token(token)
    url = base.rstrip("/") + path
    path_with_query = path
    if params:
        query = urllib.parse.urlencode(sorted(params.items()))
        url = "{0}?{1}".format(url, query)
        path_with_query = "{0}?{1}".format(path, query)
    body_bytes = None
    if body is not None:
        body_bytes = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    headers, ts, nonce = build_native_headers(method, path_with_query, token, body_bytes, extra=extra_headers)
    req = urllib.request.Request(url, data=body_bytes, headers=headers, method=method)
    if verbose:
        log("NATIVE {0} {1}".format(method, url))
    return _urllib_json(req, timeout, verbose), ts, nonce


# ---------------------------------------------------------------- 会话与业务 API

def refresh_session(session, force=False, *, persist=True):
    """先用只读接口校验续期结果，再更新会话。"""
    refresh_token = normalize_token(session.get("uaa_refresh_token"))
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
    resp = h5_json("GET", OAUTH_BASE, REFRESH_PATH, params=params, extra_headers=extra, timeout=25)
    if str(resp.get("code")) != "success":
        return False, "刷新失败: {0} {1}".format(resp.get("code"), str(resp.get("message", ""))[:80])
    dto = (resp.get("data") or {}).get("centerTokenDto") or {}
    new_token = normalize_token(dto.get("token"))
    if not new_token:
        return False, "刷新响应缺少 token"
    candidate = dict(session, uaa_token=new_token,
                     uaa_refresh_token=normalize_token(dto.get("refreshToken")) or refresh_token,
                     uaa_expire_at=dto.get("expireAt") or 0,
                     uaa_refresh_expire_at=dto.get("refreshExpireAt") or session.get("uaa_refresh_expire_at"))
    if candidate["uaa_expire_at"] and token_remaining_seconds(candidate) <= 0:
        return False, "续期令牌已过期，未覆盖会话"
    info, error = get_sign_day_info(new_token)
    if error or not info or (session.get("account_id") and not info.get("user_id")):
        return False, "续期验证失败，未覆盖会话：" + (error or "无账号信息")
    if session.get("account_id") and info.get("user_id") and str(info["user_id"]) != str(session["account_id"]):
        return False, "续期账号不一致，未覆盖会话"
    if persist:
        _save_verified_session(candidate)
    if isinstance(session, _ScheduledSession):
        session.reported_expiry = parse_expiry(dto.get("refreshExpireAt"))
    session.update(candidate)
    return True, None


def _save_verified_session(session):
    save_session(session)
    write_json(data_path("session.verified.json"), session)


def _query_with_session(session, query, force_refresh=False):
    """只重试未续期过的只读查询，业务写操作不进入重试路径。"""
    cached = not force_refresh and session.get("uaa_token") and token_remaining_seconds(session) > 300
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
    if not session_ready(session):
        return None, "尚未绑定账号"
    if not force_refresh and session.get("uaa_token") and not session.get("uaa_refresh_token") and not session.get("uaa_expire_at"):
        return session["uaa_token"], None
    remaining = token_remaining_seconds(session)
    if not force_refresh and session.get("uaa_token") and remaining > 300:
        return normalize_token(session["uaa_token"]), None
    before = parse_expiry(session.get("uaa_refresh_expire_at"))
    try:
        ok, err = refresh_session(session)
    except Exception:
        if isinstance(session, _ScheduledSession):
            session.report_renewal(before, False)
        raise
    if isinstance(session, _ScheduledSession):
        session.report_renewal(before, ok)
    if ok:
        return normalize_token(session["uaa_token"]), None
    # 续期失败但当前 token 仍有效，可短期继续使用
    if not force_refresh and session.get("uaa_token") and token_remaining_seconds(session) > 60:
        return normalize_token(session["uaa_token"]), None
    return None, err


def get_sign_day_info(token):
    resp = h5_json("GET", API_BASE, EP_SIGN_INFO, token=token)
    if str(resp.get("code")) != "200":
        return None, "查询签到状态失败: {0} {1}".format(resp.get("code"), str(resp.get("message", ""))[:80])
    data = resp.get("data") or {}
    return {
        "signed": str(data.get("signStatus")) == "1",
        "user_id": str(data.get("userId") or ""),
        "date": data.get("date"),
    }, None


def get_sign_card(token):
    resp = h5_json("GET", API_BASE, EP_SIGN_CARD, token=token)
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
    resp = h5_json("POST", API_BASE, EP_SIGN_CALENDAR, token=token, body=body)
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
    resp = h5_json("GET", API_BASE, EP_TASKS_ENERGY, token=token)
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
    resp = h5_json("GET", API_BASE, EP_USER_COUNT, token=token)
    if str(resp.get("code")) != "success" or not isinstance(resp.get("data"), dict):
        return {}
    d = resp["data"]
    return {
        "growth": d.get("growth"),
        "point_balance": d.get("pointBalance"),
        "coupon_count": d.get("couponCount"),
    }


def get_user_info(token):
    resp = h5_json("GET", API_BASE, EP_USER_INFO, token=token)
    if str(resp.get("code")) != "success" or not isinstance(resp.get("data"), dict):
        return {}
    d = resp["data"]
    return {
        "name": str(d.get("displayName") or d.get("nickName") or "").strip(),
        "user_id": str(d.get("id") or ""),
        "city": d.get("city") or "",
    }


def get_my_energy(token):
    resp = h5_json("GET", API_BASE, EP_MY_ENERGY, token=token)
    if str(resp.get("code")) == "success" and isinstance(resp.get("data"), dict):
        return resp["data"]
    return {}


# ---------------------------------------------------------------- 签到 / 分享动作

def get_sign_secret(token):
    resp, _, _ = native_json("GET", API_BASE, EP_SIGN_SECRET, token=token,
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
        headers, ts, nonce = build_native_headers(
            "POST", EP_SIGN_SECURED, token, body, extra={"use_security": "true"}
        )
        scene_params = json.dumps({"path": "/sign/upgrade/secured"}, separators=(",", ":"))
        raw_sig = "{0}|{1}|{2}|{3}|{4}".format(ts, nonce, scene_params, scene, secret)
        headers["X-Signature"] = hashlib.sha256(raw_sig.encode("utf-8")).hexdigest()
        req = urllib.request.Request(API_BASE + EP_SIGN_SECURED, data=body, headers=headers, method="POST")
        parsed = _urllib_json(req, 25)
        code = str(parsed.get("code"))
        if code == "40002" and attempt == 0:
            log("签到密钥已轮转（40002），重取密钥后重试", "WARN")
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
    for path in (EP_SIGN_UPGRADE, EP_SIGN_OLD):
        resp, _, _ = native_json("POST", API_BASE, path, token=token, body={},
                                 extra_headers={"use_security": "true"})
        if str(resp.get("code")) == "200":
            data = resp.get("data") or {}
            return True, "签到成功（{0}）".format(data.get("messageTip") or "旧版接口")
        last_err = "签到失败: {0} {1}".format(resp.get("code"), str(resp.get("message", ""))[:80])
    return False, last_err or "签到失败"


def build_share_url(content_id, share_code):
    deeplink = "lynkco://wx/?routeUrl=/pages/exploration/article/index.js?id={0}".format(content_id)
    return SHARE_URL_TEMPLATE.format(
        cid=content_id,
        is_share=urllib.parse.quote(deeplink, safe=""),
        code=share_code,
    )


def pick_article():
    resp = h5_json("GET", API_BASE, EP_EXPLORE_LIST, params={"pageNum": "1", "pageSize": "5"})
    items = (((resp.get("data") or {}).get("queryResult") or {}).get("items") or [])
    for it in items:
        if it.get("id"):
            return str(it["id"]), str(it.get("title") or ""), None
    return None, None, "获取推荐文章失败"


def do_share_task(token, fallback_content_id=None):
    """完成「分享热爱」任务。返回 (ok, message, link)。"""
    content_id, title, err = pick_article()
    if err or not content_id:
        content_id = fallback_content_id or DEFAULT_CONTENT_ID
        title = ""
    deeplink = "lynkco://wx/?routeUrl=/pages/exploration/article/index.js?id={0}".format(content_id)
    page_url = "{0}?id={1}&isShare={2}".format(SHARE_PAGE, content_id, urllib.parse.quote(deeplink, safe=""))
    risk_info = json.dumps({
        "openTimeStamp": int(time.time() * 1000),
        "shareContentType": 1,
        "shareContentURL": page_url,
    }, separators=(",", ":"))
    code_resp = h5_json(
        "GET", API_BASE, EP_SHARE_CODE, token=token,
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
        ("reporting", EP_SHARE_REPORTING, {"type": "99"}, token, event),
        ("countingservice", EP_SHARE_COUNT, {"itemId": content_id, "types": "ShareCount"}, token, {}),
        ("shareReporting", EP_SHARE_VIEW, {"shareCode": share_code}, None, event),
    ]
    for name, path, params, tok, body in steps:
        resp = h5_json("POST", API_BASE, path, token=tok, params=params, body=body)
        if str(resp.get("code")) != "success":
            return False, "分享步骤 {0} 失败: {1} {2}".format(
                name, resp.get("code"), str(resp.get("message", ""))[:80]), None
    time.sleep(1.2)
    tasks, _ = get_energy_tasks(token)
    done = ((tasks or {}).get(TASK_ID_SHARE) or {}).get("status") == 1
    link = build_share_url(content_id, share_code)
    if done:
        return True, "分享热爱任务已完成（文章：{0}）".format(title or content_id), link
    return True, "分享上报已提交（文章：{0}）".format(title or content_id), link


# ---------------------------------------------------------------- 动作封装（写状态）

def action_sign(session=None, force_refresh=False):
    """执行签到（幂等）。返回 dict: ok, status, message, already"""
    session = session if session is not None else load_session()
    token, info, info_err = _query_with_session(session, get_sign_day_info, force_refresh)
    if info_err:
        record_result("sign", False, info_err)
        return {"ok": False, "status": "failed", "message": info_err}
    if info.get("user_id") and not session.get("uaa_device_id"):
        session["uaa_device_id"] = info["user_id"]
        session["account_id"] = info["user_id"]
        save_session(session)
    if info.get("signed"):
        msg = "今日已签到"
        record_result("sign", True, msg)
        return {"ok": True, "status": "success", "message": msg, "already": True}
    ok, msg = do_sign(token)
    if ok:
        time.sleep(0.8)
        check, _ = get_sign_day_info(token)
        if check and check.get("signed"):
            msg = msg + " · 已复核"
    record_result("sign", ok, msg)
    return {"ok": ok, "status": "success" if ok else "failed", "message": msg, "already": False}


def action_share(session=None, force_refresh=False):
    session = session if session is not None else load_session()
    token, tasks, task_err = _query_with_session(session, get_energy_tasks, force_refresh)
    if task_err:
        record_result("share", False, task_err)
        return {"ok": False, "status": "failed", "message": task_err, "link": ""}
    if ((tasks or {}).get(TASK_ID_SHARE) or {}).get("status") == 1:
        st = load_state()
        link = (st.get("share") or {}).get("link") or ""
        msg = "分享热爱任务今日已完成"
        record_result("share", True, msg, link)
        return {"ok": True, "status": "success", "message": msg, "already": True, "link": link}
    cfg = load_config()
    ok, msg, link = do_share_task(token, cfg.get("share_content_id") or None)
    record_result("share", ok, msg, link)
    return {"ok": ok, "status": "success" if ok else "failed", "message": msg, "link": link or ""}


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

    cfg = load_config()
    st = roll_state_day()
    session = load_session()
    state_account = st.get("account") or {}
    data = {
        "ok": True,
        "need_setup": not session_ready(session),
        "today": today_str(),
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
        "calendar": {"month": month, "available": False, "signed": [], "today": today_str()},
        "schedule": cfg.get("schedule", {}),
        "tasks": cfg.get("tasks", {}),
        "push": cfg.get("push", {}),
        "token_ok": True,
        "notice": "",
    }
    if data["need_setup"]:
        return data

    token, err = ensure_token(session)
    if not token:
        data["token_ok"] = False
        data["notice"] = err or "登录态已失效，请重新绑定账号"
    else:
        day_info, day_err = get_sign_day_info(token)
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
                    save_session(session)
                if not session.get("account_id"):
                    session["account_id"] = day_info["user_id"]
                    save_session(session)
                data["account"]["user_id"] = session.get("account_id") or day_info["user_id"]
            if day_info.get("signed"):
                if (st.get("sign") or {}).get("status") != "success":
                    st["sign"] = {"status": "success", "message": "今日已签到", "time": (st.get("sign") or {}).get("time", "")}
                    save_state(st)
                    data["status"]["sign"] = st["sign"]
            elif (st.get("sign") or {}).get("status") == "success":
                # 服务端显示未签而本地记录成功（极少见），以服务端为准
                st["sign"] = {"status": "none", "message": "", "time": ""}
                save_state(st)
                data["status"]["sign"] = st["sign"]

        card = get_sign_card(token)
        data["account"]["streak"] = card.get("streak", 0)

        tasks, task_error = get_energy_tasks(token)
        if task_error and not data["notice"]:
            data["notice"] = task_error
        task10_done = ((tasks or {}).get(TASK_ID_SHARE) or {}).get("status") == 1
        if task10_done:
            if (st.get("share") or {}).get("status") != "success":
                st["share"] = {
                    "status": "success", "message": "分享热爱任务已完成",
                    "time": (st.get("share") or {}).get("time", ""),
                    "link": (st.get("share") or {}).get("link", ""),
                }
                save_state(st)
                data["status"]["share"] = st["share"]
        elif not task_error and (st.get("share") or {}).get("status") == "success":
            st["share"] = {"status": "none", "message": "", "time": "", "link": ""}
            save_state(st)
            data["status"]["share"] = st["share"]

        counts = get_user_counts(token)
        if counts:
            if counts.get("point_balance") not in (None, ""):
                data["account"]["points"] = str(counts.get("point_balance"))
            if counts.get("growth") not in (None, ""):
                data["account"]["energy"] = str(counts.get("growth"))
        uinfo = get_user_info(token)
        if uinfo.get("name"):
            data["account"]["name"] = uinfo["name"]
            if session.get("name") != uinfo["name"]:
                session["name"] = uinfo["name"]
                save_session(session)
        elif not data["account"]["name"]:
            data["account"]["name"] = "领克车主"
        if data["account"]["name"] != (st.get("account") or {}).get("name"):
            st["account"] = {"name": data["account"]["name"], "user_id": data["account"]["user_id"]}
            save_state(st)

        cal, cal_err = get_calendar(token, month)
        data["calendar"]["available"] = cal is not None or month in (st.get("calendar_cache") or {})
        if cal is not None:
            data["calendar"]["signed"] = cal
            cache = st.get("calendar_cache") or {}
            cache[month] = {"signed": cal, "fetched_at": now_str()}
            st["calendar_cache"] = cache
            save_state(st)
        else:
            cached = ((st.get("calendar_cache") or {}).get(month) or {}).get("signed") or []
            data["calendar"]["signed"] = cached

    with _overview_lock:
        _overview_cache.update({"ts": time.time(), "month": month, "data": data})
    return data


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


def import_session(path):
    raw = read_json(path)
    session = _session_from_raw(raw)
    if not session_ready(session):
        return False, "文件无效，请选择包含 token 或 refreshToken 的会话 JSON"
    session["uaa_device_id"] = session["uaa_device_id"] or session["account_id"]
    if not session["uaa_token"] and not session["uaa_device_id"]:
        return False, "仅提供 refreshToken 时还需要 deviceId 或 accountId"
    if session["uaa_refresh_token"] and (not session["uaa_token"] or token_remaining_seconds(session) <= 300):
        if not session["uaa_device_id"]:
            info, error = get_sign_day_info(session["uaa_token"])
            if error or not info or not info.get("user_id"):
                return False, error or "缺少 deviceId 或 accountId"
            session["uaa_device_id"] = info["user_id"]
        ok, error = refresh_session(session, persist=False)
        if not ok:
            return False, error
    elif session["uaa_expire_at"] and token_remaining_seconds(session) <= 60:
        return False, "会话即将过期，请提供有效期更长的会话或 refreshToken"
    info, error = get_sign_day_info(session["uaa_token"])
    if error or not info:
        return False, error or "无法验证账号"
    user_id = info.get("user_id") or session["account_id"]
    session["account_id"] = user_id
    session["uaa_device_id"] = session["uaa_device_id"] or user_id
    _save_verified_session(session)
    save_state({"date": today_str(), "account": {"name": session["name"], "user_id": user_id}})
    clear_overview_cache()
    return True, {"name": session["name"], "user_id": user_id}


def export_session(path=None):
    """导出当前会话 JSON。path 为 None 或 '-' 时返回 JSON 文本；否则写入文件。
    返回 (ok, text_or_filepath_or_error)。导出文件与 import_session 兼容。"""
    session = load_session()
    if not session_ready(session):
        return False, "尚未绑定账号，无法导出会话"
    now = datetime.now()
    expire = parse_expiry(session.get("uaa_expire_at"))
    refresh_expire = parse_expiry(session.get("uaa_refresh_expire_at"))
    token_expired = bool(expire and expire <= now)
    refresh_expired = bool(refresh_expire and refresh_expire <= now)
    if token_expired and (not session.get("uaa_refresh_token") or refresh_expired):
        return False, "会话已过期且无法续期，请重新读取微信登录态后再导出"
    # 尽量携带新 token；续期失败不阻断（refreshToken 仍有效，导入端可再续期）
    if session.get("uaa_refresh_token") and (not session.get("uaa_token") or token_remaining_seconds(session) <= 300):
        try:
            refresh_session(session)
        except Exception as exc:
            log("导出前续期失败: {0}".format(exc), "WARN")
    if not path or path == "-":
        return True, json.dumps(session, ensure_ascii=False, indent=2)
    target = os.path.abspath(os.path.expanduser(str(path)))
    if os.path.isdir(target):
        return False, "导出路径是目录，请指定文件名"
    parent = os.path.dirname(target)
    if not os.path.isdir(parent):
        return False, "导出目录不存在：{0}".format(parent)
    try:
        write_json(target, session)
    except OSError as exc:
        return False, "写入导出文件失败：{0}".format(exc)
    log("会话已导出: {0}".format(os.path.basename(target)))
    return True, target


def _scan_wechat_auth(progress=None):
    """按平台读取微信登录态：Windows 扫描进程内存，macOS 扫描微信 WebView 缓存。"""
    if sys.platform == "darwin":
        from lynk_macos import scan_wechat_auth
        return scan_wechat_auth(progress=progress)
    from lynk_windows import scan_wechat_auth
    return scan_wechat_auth(progress=progress)


def setup_from_memory(progress=None):
    """从微信读取凭据并完成账号绑定。返回 (ok, result_dict_or_error)。"""
    try:
        auth = _scan_wechat_auth(progress=progress)
    except Exception as exc:
        log("读取微信登录态失败: {0}".format(exc), "WARN")
        return False, str(exc)

    session = {
        "uaa_token": normalize_token(auth.get("token")),
        "uaa_refresh_token": normalize_token(auth.get("refreshToken")),
        "uaa_expire_at": auth.get("expireAt") or 0,
        "uaa_refresh_expire_at": auth.get("refreshExpireAt") or 0,
        # 缓存响应自带用户中心 ID，可作为续期 deviceId 的候选
        "uaa_device_id": str(auth.get("userId") or ""),
        "account_id": str(auth.get("userId") or ""),
        "name": str(auth.get("name") or ""),
    }
    refreshed = False
    if not session["uaa_token"] or token_remaining_seconds(session) <= 60:
        # 缓存里的 token 可能已过期，先用 refreshToken 换新（deviceId 取缓存中的用户 ID）
        ok, rerr = refresh_session(session, persist=False)
        if not ok:
            return False, "读取到的登录态已过期（{0}），请在微信中重新打开领克小程序并进入「我的」页后再试".format(rerr)
        refreshed = True
    info, err = get_sign_day_info(session["uaa_token"])
    if err or not info:
        return False, "读取到的登录态验证失败（{0}），请在微信小程序里重新进入领克小程序后再试".format(err or "无响应")
    user_id = info.get("user_id") or session["account_id"]
    session["uaa_device_id"] = user_id or session["uaa_device_id"]
    session["account_id"] = user_id
    # 续期延长有效期
    if not refreshed or token_remaining_seconds(session) <= 300:
        ok, rerr = refresh_session(session)
        if not ok:
            log("绑定后续期失败: {0}".format(rerr), "WARN")
    uinfo = get_user_info(session["uaa_token"])
    if uinfo.get("name"):
        session["name"] = uinfo["name"]
    save_session(session)

    # 重置该账号的当日状态与日历缓存
    st = {
        "date": today_str(),
        "sign": {"status": "success" if info.get("signed") else "none",
                 "message": "今日已签到" if info.get("signed") else "", "time": ""},
        "share": {"status": "none", "message": "", "time": "", "link": ""},
        "account": {"name": session.get("name") or "领克车主", "user_id": user_id},
        "calendar_cache": {},
    }
    save_state(st)
    clear_overview_cache()
    log("账号绑定成功: {0} (userId={1})".format(mask(session.get("name"), 2), mask(user_id, 4)))
    return True, {"name": session.get("name") or "领克车主", "user_id": user_id}


# ---------------------------------------------------------------- Windows 计划任务

def _ps_quote(s):
    return "'" + str(s).replace("'", "''") + "'"


def _valid_time(t):
    return bool(re.match(r"^([01]\d|2[0-3]):[0-5]\d$", str(t or "").strip()))


def _task_command(kind):
    if getattr(sys, "frozen", False):
        return sys.executable, "--run {0}".format(kind)
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_main.py")
    return sys.executable, '"{0}" --run {1}'.format(script, kind)


def install_schedule(enabled, sign_time, share_time):
    """注册/更新两个每日计划任务（签到、分享）。返回 tasks dict。"""
    exe_for_task, _ = _task_command("sign")
    tasks = {
        "sign": {"name": TASK_SIGN_NAME, "time": sign_time if enabled else "", "registered": False, "error": "", "exe": exe_for_task},
        "share": {"name": TASK_SHARE_NAME, "time": share_time if enabled else "", "registered": False, "error": "", "exe": exe_for_task},
    }
    if enabled:
        if not _valid_time(sign_time) or not _valid_time(share_time):
            for k in tasks:
                tasks[k]["error"] = "时间格式应为 HH:MM"
            return tasks

    if sys.platform == "darwin":
        from lynk_schedule import apply_launch_agents
        apply_launch_agents(tasks, enabled, get_data_dir())
        return tasks
    if os.name != "nt":
        for task in tasks.values():
            task["error"] = "请使用 --cron 生成定时任务"
        return tasks

    exe, sign_args = _task_command("sign")
    _, share_args = _task_command("share")
    workdir = os.path.dirname(exe) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
    lines = [
        "$ErrorActionPreference = 'SilentlyContinue'",
        "Unregister-ScheduledTask -TaskName {0} -Confirm:$false".format(_ps_quote(LEGACY_TASK_NAME)),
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
                _ps_quote(TASK_SIGN_NAME), _ps_quote(sign_time), _ps_quote(sign_args)),
            "Set-LynkTask {0} {1} {2} 'LynkAuto daily share task'".format(
                _ps_quote(TASK_SHARE_NAME), _ps_quote(share_time), _ps_quote(share_args)),
            "$ok1 = [bool](Get-ScheduledTask -TaskName {0} -ErrorAction SilentlyContinue)".format(_ps_quote(TASK_SIGN_NAME)),
            "$ok2 = [bool](Get-ScheduledTask -TaskName {0} -ErrorAction SilentlyContinue)".format(_ps_quote(TASK_SHARE_NAME)),
            "Write-Output ('SIGN=' + $ok1)",
            "Write-Output ('SHARE=' + $ok2)",
        ]
    else:
        lines += [
            "Unregister-ScheduledTask -TaskName {0} -Confirm:$false".format(_ps_quote(TASK_SIGN_NAME)),
            "Unregister-ScheduledTask -TaskName {0} -Confirm:$false".format(_ps_quote(TASK_SHARE_NAME)),
            "Write-Output 'SIGN=False'",
            "Write-Output 'SHARE=False'",
        ]

    script_path = data_path("apply_schedule.ps1")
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
        log("已关闭定时任务")
        return tasks
    sign_ok = "SIGN=True" in out
    share_ok = "SHARE=True" in out
    tasks["sign"]["registered"] = sign_ok
    tasks["share"]["registered"] = share_ok
    if not sign_ok:
        tasks["sign"]["error"] = (out.strip()[:200] or "注册失败")
    if not share_ok:
        tasks["share"]["error"] = (out.strip()[:200] or "注册失败")
    log("计划任务已应用: sign={0} {1} ({2}), share={3} {4} ({5})".format(
        sign_time, sign_ok, tasks["sign"]["error"], share_time, share_ok, tasks["share"]["error"]))
    return tasks


def apply_schedule_and_save(enabled, sign_time, share_time):
    cfg = load_config()
    cfg["schedule"] = {"enabled": bool(enabled), "sign_time": sign_time, "share_time": share_time}
    tasks = install_schedule(bool(enabled), sign_time, share_time)
    cfg["tasks"] = tasks
    clear_overview_cache()
    save_config(cfg)
    return cfg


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
    lines.append("**日期**：{0}".format(today_str()))
    return title, "\n".join(lines)


class _ScheduledSession(dict):
    """监控信息只留在本次任务中，不写入会话 JSON。"""
    renewal = ""
    failure_sent = False
    reported_expiry = None

    def report_renewal(self, before, ok):
        after = self.reported_expiry
        if not ok:
            self.renewal = "刷新令牌续期失败，请检查网络并重新登录，导入新会话。"
            log(self.renewal, "WARN")
            if not self.failure_sent:
                cfg = load_config().get("push") or {}
                if cfg.get("enabled") and cfg.get("target"):
                    self.failure_sent, _ = send_push(cfg, "领克会话续期失败", self.renewal)
                    log("续期失败提醒推送" + ("成功" if self.failure_sent else "失败"))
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
        log(self.renewal)


def _expiry_notice(session):
    expiry = parse_expiry(session.get("uaa_refresh_expire_at"))
    if not expiry:
        log("刷新令牌有效期未知，无法计算剩余时间", "WARN")
        return "刷新令牌有效期未知", ""
    seconds = (expiry - datetime.now()).total_seconds()
    hours = max(0, int(seconds // 3600))
    left = "已过期" if seconds <= 0 else (
        "剩余不足 1 小时" if hours == 0 else "剩余约 {0} 天 {1} 小时".format(*divmod(hours, 24)))
    summary = "刷新令牌{0}，到期时间 {1:%Y-%m-%d %H:%M:%S}".format(left, expiry)
    log(summary)
    if seconds >= 7 * 86400:
        return summary, ""
    key = "{0}/{1}/{2}".format(today_str(), expiry.isoformat(), seconds <= 0)
    if load_state().get("expiry_notice_sent") == key:
        return summary, ""
    return summary + "。请重新登录并导入新会话。", key


def run_headless(kind="all"):
    """计划任务入口：--run sign|share|all。返回退出码。"""
    kind = (kind or "all").lower()
    if kind not in ("sign", "share", "all"):
        kind = "all"
    log("==== 计划任务开始：{0} ====".format(kind))
    session = _ScheduledSession(load_session())
    if not session_ready(session):
        log("尚未绑定账号，无法执行。请先导入账号会话（--import-session 文件路径）。", "ERROR")
        return 2
    results = {}
    if kind in ("sign", "all"):
        results["sign"] = action_sign(session)
        log("签到结果: {0} - {1}".format("成功" if results["sign"]["ok"] else "失败", results["sign"]["message"]))
    if kind in ("share", "all"):
        results["share"] = action_share(session)
        log("分享结果: {0} - {1} {2}".format(
            "成功" if results["share"]["ok"] else "失败", results["share"]["message"], results["share"].get("link", "")))
    clear_overview_cache()
    overview = {}
    try:
        if all(r.get("ok") for r in results.values()):
            overview = get_overview(force=True)
    except Exception:
        pass
    summary, notice_key = _expiry_notice(session)
    cfg = load_config()
    push_cfg = cfg.get("push") or {}
    if push_cfg.get("enabled") and push_cfg.get("target"):
        title, text = build_push_text(kind, results, overview)
        if notice_key:
            title = "会话到期提醒 · " + title
        text += "\n" + summary
        if session.renewal:
            text += "\n" + session.renewal
        ok, _ = send_push(push_cfg, title, text)
        log("推送结果: " + ("成功" if ok else "失败"))
        if ok and notice_key:
            state = load_state()
            state["expiry_notice_sent"] = notice_key
            save_state(state)
    else:
        log("推送未启用，跳过")
    all_ok = all(v.get("ok") for v in results.values())
    log("==== 计划任务结束：{0} ====".format("成功" if all_ok else "失败"))
    return 0 if all_ok else 1


def selftest():
    h1, _, _ = build_native_headers(
        "GET", "/up/api/v1/user/sign/day/info",
        token="bearer00000000-0000-4000-8000-000000000001",
        ts_ms="1797222291841", nonce="9d9cbc2c-c045-49a2-a4b1-2defd3c2aba5",
        secret="offline-test", date="Mon, 14 Dec 2026 04:24:51 GMT",
    )
    assert h1["X-Ca-Signature"] == "XeLVyzYUqR4S2IIdJ3KsNMIO7qjxuAG1rA8IO9xVlCY="
    h2, _, _ = build_native_headers(
        "POST", "/app/api/userwhite/isHitQuery", token=None, body_bytes=b'{"ruleCode":"APPXSMS"}',
        ts_ms="1797221326510", nonce="4573488a-78f2-4356-9ef3-522e4a29e10a",
        secret="offline-test", date="Mon, 14 Dec 2026 04:08:46 GMT",
    )
    assert h2["Content-MD5"] == "ukYRayH5HLYck1iTDXf8DA=="
    assert h2["X-Ca-Signature"] == "W9dD59J/DbSq8KVQ8zHcEW8Pe/9PwSrbycIRE+WkHz0="
    sig = build_h5_signature("GET", "/auth/login/refresh", {"deviceId": "abc", "refreshToken": "t"},
                             ts_ms=1797222291841, nonce="TEST-NONCE", secret="offline-test")
    assert sig["X-Ca-Signature-Headers"] == CA_SIGN_HEADERS and sig["X-Ca-Key"] == CA_KEY
    raw = "1797222291841|9d9cbc2c-c045-49a2-a4b1-2defd3c2aba5|{\"path\":\"/sign/upgrade/secured\"}|SIGN_IN|offline-test"
    assert hashlib.sha256(raw.encode()).hexdigest() == "c8801175c5977c560992ce94006cb704cc65398b2e6deb47e1a133ab2b957a37"
    assert normalize_token("bearerabc") == "abc" and normalize_token("abc") == "abc"
    assert "shareCode=" in build_share_url("123", "a" * 32)
    log("selftest OK")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        sys.exit(selftest())
    print("lynk_auto module")
