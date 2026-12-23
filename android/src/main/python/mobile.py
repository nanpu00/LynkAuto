"""Small JSON boundary for Android. Never send credentials to the view."""
import json
import os
import tempfile
from datetime import datetime, timedelta

from lynkauto import core
from lynkauto.services import storage


def settings():
    return core.read_json(core.data_path("secrets.json")) or {}


def valid_keys(data):
    return isinstance(data, dict) and all(
        isinstance(data.get(key), str) and data[key].strip()
        for key in ("CA_SECRET", "NATIVE_SECRET")
    )


def snapshot():
    state = core.roll_state_day()
    today = storage.today_str()
    month = today[:7]
    previous = (datetime.fromisoformat(today) - timedelta(days=6)).strftime("%Y-%m")
    months = state.get("calendar_cache", {})
    signed = (months.get(month) or {}).get("signed") or []
    recent = list(signed)
    if previous != month:
        recent.extend((months.get(previous) or {}).get("signed") or [])
    cached = core.read_json(core.data_path("mobile.json")) or {}
    return {
        "today": today,
        "keys": valid_keys(settings()),
        "bound": core.session_ready(core.load_session()),
        "account": cached.get("account") or state.get("account") or {},
        "signed": signed,
        "calendar_known": month in months,
        "recent": recent,
        "sign_time": (state["sign"].get("time") or "")[:5],
        "share_time": (state["share"].get("time") or "")[:5],
        "sign": state["sign"]["status"],
        "share": state["share"]["status"],
        "updated": cached.get("updated", ""),
        "last": state.get("mobile_result", ""),
    }


def execute(action, content):
    if action == "local":
        return ""
    if action == "clear":
        for name in ("session.json", "session.verified.json", "secrets.json", "mobile.json", "state.json", "gric-device.json"):
            try:
                os.unlink(core.data_path(name))
            except FileNotFoundError:
                pass
        core.clear_overview_cache()
        return "本机数据已清除"
    if action == "test":
        core.selftest()
        return "离线自检通过"
    if action == "keys":
        data = json.loads(content)
        if not valid_keys(data):
            return "请选择包含 CA_SECRET 和 NATIVE_SECRET 的密钥文件"
        core.write_json(core.data_path("secrets.json"),
                        {k: data[k].strip() for k in ("CA_SECRET", "NATIVE_SECRET")})
        return "密钥已保存，联网时验证"
    if not valid_keys(settings()):
        return "请先导入密钥"
    if action == "session":
        with tempfile.TemporaryDirectory(dir=core.get_data_dir()) as folder:
            path = os.path.join(folder, "candidate.json")
            core.write_json(path, json.loads(content))
            ok, _ = core.import_session(path)
        if not ok:
            return "会话验证失败，请检查文件、有效期和网络"
        core.write_json(core.data_path("mobile.json"), {})
    if not core.session_ready(core.load_session()):
        return "请先导入账号会话"
    message = ""
    if action in ("sign", "share", "all"):
        ok = core.run_headless(action) == 0
        label = {"sign": "签到", "share": "分享", "all": "签到与分享"}[action]
        message = label + ("已完成" if ok else "未全部完成，请检查网络和会话")
        state = core.roll_state_day()
        state["mobile_result"] = datetime.now().strftime("%m/%d %H:%M ") + message
        core.save_state(state)
    data = core.get_overview(force=action == "refresh")
    if data.get("notice") or not data.get("token_ok"):
        return message or "同步失败，请检查网络、密钥及会话"
    core.write_json(core.data_path("mobile.json"), {
        "account": {k: data["account"].get(k) for k in ("name", "streak", "points", "energy")},
        "updated": datetime.now().strftime("%m/%d %H:%M"),
    })
    return message or "账号已同步"


def dispatch(folder, action, content=""):
    os.environ["LYNK_DATA_DIR"] = folder
    storage.log = lambda *args, **kwargs: None
    if action.startswith("vehicle_"):
        return json.dumps(vehicle_query(action, content), ensure_ascii=False)
    if action in ("session", "keys", "clear"):
        vehicle_query("vehicle_disconnect", "")
    try:
        message = execute(action, content)
    except (ValueError, TypeError):
        message = "文件或数据格式错误"
    except Exception:
        message = "操作失败，请检查网络与配置"
    return json.dumps(dict(snapshot(), message=message), ensure_ascii=False)


_vehicle_client = None


def vehicle_query(action, content):
    global _vehicle_client
    from lynkauto.services.vehicle import Client, VehicleError, access_code
    try:
        if action == "vehicle_disconnect":
            _vehicle_client = None
            return {}
        if action == "vehicle_check":
            if not valid_keys(settings()):
                return {"error": "请先在设置中导入签到密钥"}
            access_code()
            return {"accountReady": True}
        if action == "vehicle_connect":
            _vehicle_client = None
            if not valid_keys(settings()):
                return {"error": "请先在设置中完成签到账号配置"}
            client = Client()
            result = client.connect()
            _vehicle_client = client
            return result
        if action == "vehicle_status" and _vehicle_client:
            return _vehicle_client.status(content, include_messages=True)
        return {"error": "请重新连接车辆"}
    except VehicleError as exc:
        return {"error": str(exc)}
    except (ValueError, TypeError):
        return {"error": "车辆数据格式异常"}
    except Exception:
        return {"error": "车辆读取失败，请检查授权与网络"}
