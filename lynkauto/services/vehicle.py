"""Owner-authorized vehicle queries. No remote-control endpoints or disk cache."""
from concurrent.futures import ThreadPoolExecutor
# Vehicle status and message-count mapping adapted from STlxx-lin/lynkco-assistant
# LynkCoApiClient.kt @ 07596b7. MIT notice in android/src/main/assets/licenses.
import base64
import hashlib
import hmac
import json
import math
import re
import time
import urllib.error
import urllib.request
import uuid

from . import gric, defaults, sessions, storage, transport

HOME = "https://gric-api.geely.com"
TSP = "https://gric-hf-api.geely.com"
EXCHANGE = "/ms-midground-user/api/v1.0/user/auth/get/token"
REFRESH = "/ms-midground-user/api/v1.0/user/auth/refresh/token"
LIST = "/ms-vehicle-core/api/v1.0/vehicle/favorite-vehicles"
STATUS = "/ms-vehicle-status/api/v2.0/vehicle/status/latest?latest=&target=new"
MESSAGES = "/ms-app-message-center/api/v2.0/car/message/messageCount"
SOC = "/ms-charge-manage/api/v1.0/charge/getLatestSoc"
ELECTRIFIED = {"PHEV", "BEV", "EV", "REEV"}
WHEELS = ("Driver", "Passenger", "DriverRear", "PassengerRear")


VEHICLE_HOSTS = frozenset((HOME, TSP, "https://gric-g-api.geely.com"))


def vehicle_host(value):
    raw = str(value or TSP).strip().rstrip("/")
    if raw.isascii() and raw.lower().removesuffix(":443") in VEHICLE_HOSTS:
        return raw.lower().removesuffix(":443")
    raise VehicleError("暂不支持此车辆服务地址")


class VehicleError(Exception):
    """Only fixed, display-safe messages."""


class AuthorizationExpired(VehicleError):
    """A login failure, distinct from a permission or network failure."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _send(url, headers, body=None):
    request = urllib.request.Request(url, data=body, headers=headers)
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=12) as response:
            data = json.loads(response.read(2 ** 20))
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            raise AuthorizationExpired("登录已失效，请重新连接") from None
        if exc.code == 403:
            raise VehicleError("车联网授权无效，请检查账号和配置") from None
        raise VehicleError("车辆服务暂不可用") from None
    except (OSError, ValueError):
        raise VehicleError("网络或车辆服务响应异常") from None
    if isinstance(data, dict) and str(data.get("code")) in (
            "401", "user-login-invalid-expired", "uaa.oauthAccessToken.not.exist"):
        raise AuthorizationExpired("登录已失效，请重新连接")
    if not isinstance(data, dict) or str(data.get("code")) not in ("0", "success"):
        raise VehicleError("请求未获通过，请检查车辆授权和会话")
    return data.get("data")


def access_code():
    """Get a fresh one-time code. Only retry the read after an explicit login rejection."""
    session = storage.load_session()
    if not storage.session_ready(session):
        raise VehicleError("请先在设置中导入签到会话")

    def request(token):
        path = "/auth/oauth2/access-code"
        params = {"scope": "openid", "state": "vehiclenet"}
        headers = transport.build_h5_signature("GET", path, params)
        headers.update({"token": transport.access_header(token), "Content-Type": "application/json"})
        try:
            auth = _send(defaults.OAUTH_BASE + path + "?scope=openid&state=vehiclenet", headers)
        except AuthorizationExpired:
            return None, "401"
        code = _obj(auth).get("accessCode")
        if not code:
            raise VehicleError("当前账号未取得车联网授权码")
        return str(code), None

    _, code, error = sessions._query_with_session(session, request)
    if error or not code:
        raise VehicleError("账号验证失败，请在设置中检查签到会话和网络")
    return code


def _b64(data):
    return base64.b64encode(data).decode("ascii")


def _identifier(vin, key, iv):
    try:
        from javax.crypto import Cipher
        from javax.crypto.spec import IvParameterSpec, SecretKeySpec
    except ImportError:
        try:
            from cryptography.hazmat.primitives import padding
            from cryptography.hazmat.primitives.ciphers import Cipher as DesktopCipher, algorithms, modes
        except ImportError:
            raise VehicleError("桌面车况查询需安装 cryptography") from None
        pad = padding.PKCS7(128).padder()
        plain = pad.update(vin.encode("ascii")) + pad.finalize()
        encryptor = DesktopCipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        return _b64(encryptor.update(plain) + encryptor.finalize())

    cipher = Cipher.getInstance("AES/CBC/PKCS5Padding")
    cipher.init(Cipher.ENCRYPT_MODE, SecretKeySpec(key, "AES"), IvParameterSpec(iv))
    return _b64(bytes(cipher.doFinal(vin.encode("ascii"))))


def _number(value, limit, minimum=0):
    if isinstance(value, bool) or not isinstance(value, (float, int, str)):
        return None
    try:
        n = float(value)
    except (ValueError, OverflowError):
        return None
    return n if math.isfinite(n) and minimum <= n <= limit else None


def _obj(value):
    return value if isinstance(value, dict) else {}


def _count(value):
    n = _number(value, 10**7)
    return int(n) if n is not None and n.is_integer() else None


def normalize(data, charge=None, messages=None):
    running = _obj(data.get("runningStatus"))
    basic = _obj(data.get("basic"))
    maint = _obj(data.get("additionalMaintenanceStatus"))
    safety = _obj(data.get("drivingSafetyStatus"))
    soc = None
    for group, field in (("bigdataVehicleStatus", "meterDisplaySoc"),
                         ("electricVehicleStatus", "chargeLevel"), ("electricStatus", "soc")):
        soc = _number(_obj(data.get(group)).get(field), 100)
        if soc is not None:
            break
    battery_range = None
    for group in ("bigdataVehicleStatus", "electricVehicleStatus"):
        battery_range = _number(_obj(data.get(group)).get("distanceToEmptyOnBatteryOnly"), 5000)
        if battery_range is not None:
            break
    secondary_soc = soc is None
    if secondary_soc:
        soc = _number(_obj(charge).get("soc"), 100)
    fuel = _number(running.get("fuelLevelPct"), 100)
    liters = None
    if fuel is not None:
        liters = _number(running.get("fuelLevel"), 150)
    elif "fuelLevelPct" not in running:
        fuel = _number(running.get("fuelLevel"), 100)
    values = [fuel, soc,
              _number(basic.get("distanceToEmpty"), 5000),
              _number(maint.get("odometer"), 10000000)]
    locks = []
    numeric_locks = False
    for suffix in WHEELS:
        kpa = _number(maint.get("tyreStatus" + suffix), 600)
        values.append(round(kpa / 100, 2) if kpa is not None else None)
        raw = str(safety.get("doorLockStatus" + suffix, "")).upper()
        numeric_locks |= raw in ("0", "1")
        locks.append({"LOCKED": "已锁", "UNLOCKED": "未锁", "1": "已锁（待核实）",
                      "0": "未确认锁定"}.get(raw, "未知"))
    msg = _obj(messages)
    engine = str(basic.get("engineStatus", "")).upper()
    brake = str(safety.get("electricParkBrakeStatus", "")).upper()
    return {"values": values, "locks": locks, "fuelLiters": liters,
            "batteryRangeKm": battery_range,
            "alarms": _count(msg.get("alarmsUnreadTotal")),
            "reminders": _count(msg.get("remindUnreadTotal")),
            "unread": _count(msg.get("unreadTotal")),
            "fuelAverage": _number(running.get("aveFuelConsumption"), 100),
            "engine": {"ON":"运行中", "OFF":"已关闭", "RUNNING":"运行中",
                       "STOPPED":"已停止"}.get(engine),
            "parkingBrake": {"1":"已启用（待核实）", "0":"未确认启用",
                             "ENGAGED":"已启用", "RELEASED":"已解除"}.get(brake),
            "numericLocks": numeric_locks,
            "cabinTemp": _number(_obj(data.get("climateStatus")).get("interiorTemp"), 85, -50),
            "voltage": _number(maint.get("voltage"), 18, 1),
            "serviceKm": _number(maint.get("distanceToService"), 100000),
            "serviceDays": _number(maint.get("daysToService"), 3650),
            "reported": _number(data.get("updateTime"), 10**13),
            "socSeparate": secondary_soc and soc is not None,
            "socReported": (_number(_obj(charge).get("updateTime"), 10**13)
                            if secondary_soc and soc is not None else None)}


def device_id():
    path = storage.data_path("gric-device.json")
    saved = _obj(storage.read_json(path)).get("deviceId")
    if isinstance(saved, str) and re.fullmatch(r"[a-zA-Z0-9._-]{1,128}", saved):
        return saved
    value = str(uuid.uuid4())
    storage.write_json(path, {"deviceId": value})
    return value


class Client:
    def __init__(self):
        self.device = device_id()
        self.token = self.refresh_token = None
        self.expires = 0
        self.cars = {}

    def _apply_session(self, result, renewing=False):
        result = _obj(result)
        token = result.get("accessToken")
        if not isinstance(token, str) or not token.strip():
            raise AuthorizationExpired("未取得有效的车联网会话")
        # Claims only supply metadata for the session returned by the server.
        claims = {}
        if token.count(".") == 2:
            try:
                payload = token.split(".")[1]
                claims = _obj(json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))))
            except (ValueError, UnicodeError):
                pass
        expiry = _number(result.get("accessExpiresTimestamp"), 10**13) or _number(claims.get("exp"), 10**11)
        if expiry and expiry < 10**11:
            expiry *= 1000
        if expiry and expiry <= time.time()*1000:
            raise AuthorizationExpired("车辆会话已过期")
        assigned = claims.get("deviceId")
        if isinstance(assigned, str) and re.fullmatch(r"[a-zA-Z0-9._-]{1,128}", assigned) and assigned != self.device:
            storage.write_json(storage.data_path("gric-device.json"), {"deviceId": assigned})
            self.device = assigned
        self.token = token
        self.expires = expiry or 0
        self.refresh_token = result.get("refreshToken") or (self.refresh_token if renewing else None)


    def _request(self, path, car=None, payload=None):
        host = HOME
        headers = {
            "x-app-id": gric.GRIC_APP_ID, "x-device-id": self.device,
            "x-platform": "Android", "x-app-version": "4.3.1",
            "x-tenant-id": "LYNKCO", "x-sales-platform": "LYNKCO",
            "accept-language": "zh_CN", "x-api-signature-version": gric.GRIC_SIGN_VERSION,
            "x-api-signature-nonce": str(uuid.uuid4()), "x-timestamp": str(int(time.time()*1000)),
        }
        try:
            from android.os import Build
            brand, model = Build.BRAND, Build.MODEL
            version = f"Android {Build.VERSION.RELEASE} (API {Build.VERSION.SDK_INT})"
        except ImportError:
            import platform
            brand, model, version = "LynkAuto", platform.machine(), platform.system()
        for field, value in (("brand", brand), ("model", model), ("os-version", version)):
            headers["x-device-" + field] = str(value).encode("ascii", "replace").decode()
        if self.token:
            headers["authorization"] = self.token
        if car:
            host = vehicle_host(car.get("tspHost"))
            headers["x-vehicle-identifier"] = _identifier(car["vin"], gric.GRIC_AES_KEY, gric.GRIC_AES_IV)
            headers["x-vehicle-brand"] = "LYNKCO"
            if car.get("seriesCode"):
                headers["x-vehicle-series"] = _b64(car["seriesCode"].encode())
            headers["x-tsp-platform"] = str(car.get("tspPlatform") if car.get("tspPlatform") is not None else 2)
        resource, _, query = path.partition("?")
        canonical = "".join(f"{k}:{headers[k]}\n" for k in sorted(headers))
        if query:
            canonical += query + "\n"  # only STATUS has a query, already in lexical order
        body = None
        if payload is not None:
            body = json.dumps(payload, separators=(",", ":")).encode()
            canonical += _b64(hashlib.md5(body).digest()) + "\n"
        canonical += ("POST" if body else "GET") + "\n" + resource
        headers["x-signature"] = _b64(hmac.digest(gric.GRIC_APP_SECRET, canonical.encode(), "sha256"))
        headers["Content-Type"] = "application/json; charset=UTF-8"
        headers["Accept"] = "application/json; charset=UTF-8"
        return _send(host + path, headers, body)

    def connect(self):
        # Never carry a previous bearer into a new authorization exchange.
        self.token = self.refresh_token = None
        self.expires = 0
        self.cars.clear()
        code = access_code()
        try:
            result = self._request(EXCHANGE, payload={"authCode": code, "identityType": "1"})
        except VehicleError as exc:
            raise VehicleError("账号已通过，车辆会话申请失败：" + str(exc)) from None
        self._apply_session(result)
        try:
            cars = self._request(LIST)
        except VehicleError as exc:
            raise VehicleError("车辆列表读取失败：" + str(exc)) from None
        if not isinstance(cars, list):
            raise VehicleError("车辆列表格式异常")
        items = []
        for car in cars:
            vin = _obj(car).get("vin")
            if not isinstance(vin, str) or not re.fullmatch("[A-Z0-9]{17}", vin):
                continue
            handle = uuid.uuid4().hex
            self.cars[handle] = {k: car[k] for k in ("vin", "tspHost", "seriesCode", "tspPlatform", "engineType")
                                 if k in car}
            name = str(car.get("modelName") or car.get("seriesName") or "领克")[:32]
            items.append({"id": handle, "name": name + " · " + vin[-4:]})
        if not items:
            raise VehicleError("未找到可读取的绑定车辆")
        return {"cars": items}

    def status(self, handle, *, include_messages=False):
        if handle not in self.cars:
            raise VehicleError("请重新选择绑定车辆")
        # Engine.queue serializes account changes. Renew before spawning read workers.
        due = self.expires and self.expires <= time.time()*1000 + 300000
        if due:
            self._renew()
        try:
            return self._read(handle, self.cars[handle], include_messages)
        except AuthorizationExpired:
            if due:
                raise
            self._renew()
            return self._read(handle, self.cars[handle], include_messages)

    def _renew(self):
        if self.refresh_token:
            try:
                response = self._request(REFRESH, payload={"refreshToken": self.refresh_token})
                self._apply_session(response, renewing=True)
                return
            except AuthorizationExpired:
                self.refresh_token = None
        # Full reauthorization must confirm the same bindings, even after reordering.
        fresh = Client()
        fresh.connect()
        by_vin = {item["vin"]: item for item in fresh.cars.values()}
        if {item["vin"] for item in self.cars.values()} != set(by_vin):
            self.token = self.refresh_token = None
            self.cars.clear()
            raise VehicleError("绑定车辆已变化，请断开后重新连接")
        self.token, self.refresh_token = fresh.token, fresh.refresh_token
        self.device = fresh.device
        self.expires = fresh.expires
        self.cars = {key: by_vin[item["vin"]] for key, item in self.cars.items()}

    def _optional(self, path, car):
        try:
            result = _obj(self._request(path, car))
            if result.get("vin") in (None, car["vin"]):
                return result
        except VehicleError:
            pass  # An unavailable optional endpoint must not discard core telemetry.
        return None

    def _read(self, handle, car, include_messages):
        engine = str(car.get("engineType", "")).upper()
        # Join workers before any session renewal or vehicle switch.
        with ThreadPoolExecutor(max_workers=2) as pool:
            messages = pool.submit(self._optional, MESSAGES, car) if include_messages else None
            battery = pool.submit(self._optional, SOC, car) if engine in ELECTRIFIED else None
            data = self._request(STATUS, car)
            charge = battery.result() if battery else None
            counts = messages.result() if messages else None
        if not isinstance(data, dict) or not data:
            raise VehicleError("暂未收到车辆上报")
        if data.get("vin") and data["vin"] != car["vin"]:
            raise VehicleError("车辆信息不匹配")
        if engine not in ELECTRIFIED and engine != "ICE" and normalize(data)["values"][1] is None:
            charge = self._optional(SOC, car)
        return dict(normalize(data, charge, counts), id=handle)


def latest_reports():
    """One-shot desktop query. Keep session identifiers out of stdout."""
    client = Client()
    reports = []
    for car in client.connect()["cars"]:
        report = {"vehicle": car["name"]}
        try:
            status = client.status(car["id"], include_messages=True)
            status.pop("id")
            fuel, soc, remaining, distance, *tyres = status.pop("values")
            report.update(status, fuelPercent=fuel, socPercent=soc,
                          rangeKm=remaining, odometerKm=distance, tyreBar=tyres)
        except VehicleError as exc:
            report["error"] = str(exc)
        reports.append(report)
    return reports
