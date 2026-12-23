"""请求封装与签名"""

import base64
import hashlib
import hmac
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from email.utils import format_datetime

from lynkauto.services import defaults, storage


# ---------------------------------------------------------------- H5 渠道签名与请求

def build_h5_signature(method, path, params=None, ts_ms=None, nonce=None, *, secret=None):
    ts = str(int(time.time() * 1000)) if ts_ms is None else str(ts_ms)
    nce = str(uuid.uuid4()).upper() if nonce is None else nonce
    sign_headers = {
        "X-Ca-Key": defaults.CA_KEY,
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
        hmac.new((secret or storage._signing_secret("CA_SECRET")).encode("utf-8"), string_to_sign.encode("utf-8"), hashlib.sha256).digest()
    ).decode("ascii")
    headers = dict(sign_headers)
    headers["X-Ca-Signature-Headers"] = defaults.CA_SIGN_HEADERS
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


def access_header(token):
    """UAA 请求头要求小写 bearer 紧接令牌。存储和刷新参数仍用裸值。"""
    raw = storage.normalize_token(token)
    return "bearer" + raw if raw else ""


def h5_json(method, base, path, token=None, body=None, params=None,
            extra_headers=None, timeout=25, verbose=False):
    url = base.rstrip("/") + path
    if params:
        query = urllib.parse.urlencode(sorted(params.items()))
        url = "{0}?{1}".format(url, query)
    headers = build_h5_signature(method, path, params)
    headers["Content-Type"] = "application/json"
    tok = access_header(token)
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
        storage.log("H5 {0} {1}".format(method.upper(), url))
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
    tok = access_header(token)
    if tok:
        signed["token"] = tok
    signed["x-ca-appcode"] = defaults.NATIVE_APPCODE
    signed["x-ca-key"] = defaults.NATIVE_KEY
    signed["x-ca-nonce"] = nce
    signed["x-ca-timestamp"] = ts
    lines = [method, accept, content_md5, content_type, date_str]
    for key in sorted(signed):
        lines.append("{0}:{1}".format(key, signed[key]))
    lines.append(path_with_query)
    string_to_sign = "\n".join(lines)
    signature = base64.b64encode(
        hmac.new((secret or storage._signing_secret("NATIVE_SECRET")).encode("utf-8"), string_to_sign.encode("utf-8"), hashlib.sha256).digest()
    ).decode("ascii")
    headers = {
        "Accept": accept,
        "Content-Type": content_type,
        "Date": date_str,
        "X-Ca-Appcode": defaults.NATIVE_APPCODE,
        "Ca_version": "1",
        "X-Ca-Key": defaults.NATIVE_KEY,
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
        storage.log("NATIVE {0} {1}".format(method, url))
    return _urllib_json(req, timeout, verbose), ts, nonce
