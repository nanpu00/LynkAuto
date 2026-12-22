"""数据目录、日志、本地配置与会话存储"""

import json
import os
import sys
import tempfile
import threading
from datetime import datetime, timedelta, timezone

from lynkauto.services import defaults


# ---------------------------------------------------------------- 路径与日志

def get_data_dir():
    env = os.environ.get("LYNK_DATA_DIR", "").strip()
    if env:
        d = os.path.abspath(os.path.expanduser(env))
    elif sys.platform == "darwin":
        d = os.path.expanduser("~/Library/Application Support/" + defaults.APP_NAME)
    elif sys.platform.startswith("linux"):
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        d = os.path.join(base, defaults.APP_NAME)
    else:
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or os.path.expanduser("~")
        d = os.path.join(base, defaults.APP_NAME)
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
    return os.path.join(defaults.PROJECT_ROOT, rel)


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
    path = data_path("secrets.json")
    config = read_json(path)
    value = config.get(name) if isinstance(config, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise RuntimeError(
            "缺少签名密钥 {0}：请在 {1} 中填写 {0} 和 NATIVE_SECRET（格式见 secrets.example.json）".format(name, path)
        )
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
    return _deep_merge(defaults.DEFAULT_CONFIG, cfg if isinstance(cfg, dict) else {})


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
            os.path.join(defaults.PROJECT_ROOT, ".lynkco_session.json"),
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
