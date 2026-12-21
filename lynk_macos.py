#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""macOS 微信登录态读取：从微信 WebView 本地缓存提取领克小程序登录响应。

Windows 版通过读取微信小程序进程内存获取 auth JSON；macOS 受 SIP 与
Hardened Runtime 限制无法跨进程读内存，但微信内置 WebView（Chromium）
会把微信小程序的 code2Session 登录响应明文缓存到用户容器目录：

  ~/Library/Containers/com.tencent.xinWeChat/Data/Documents/app_data/radium/
      web/profiles/webview_*/Cache/Cache_Data/*

缓存响应中的 centerTokenDto 与 Windows 内存中的结构一致（token /
refreshToken / expireAt / refreshExpireAt），因此改为只读扫描本地缓存。
"""
import json
import os
import re
import sys
import time

LYNK_APP_ID = "wx4e8c1172fe132106"
CONTAINER_ENV = "LYNK_WECHAT_DATA_DIR"
DEFAULT_CONTAINER = "~/Library/Containers/com.tencent.xinWeChat/Data"
MAX_CACHE_FILE = 8 * 1024 * 1024
JSON_START = re.compile(rb'\{"code"\s*:')
PERMISSION_MESSAGE = (
    "无法读取微信缓存：macOS 需要「完全磁盘访问权限」才能访问微信数据。"
    "请打开 系统设置 → 隐私与安全性 → 完全磁盘访问权限，点「+」添加 "
    "/Applications/LynkAuto.app（或把应用拖入列表）并打开开关，然后退出并重新打开本应用。"
)


class WeChatPermissionError(RuntimeError):
    """未授予「完全磁盘访问权限」，无法读取微信容器数据。"""


def _container_root():
    override = os.environ.get(CONTAINER_ENV, "").strip()
    if override:
        return os.path.expanduser(override)
    return os.path.expanduser(DEFAULT_CONTAINER)


def _cache_dirs(root):
    """返回微信 WebView 的 Cache_Data 目录列表（兼容 4.x 与旧版目录结构）。"""
    dirs = []
    profiles = os.path.join(root, "Documents", "app_data", "radium", "web", "profiles")
    try:
        names = sorted(os.listdir(profiles))
    except PermissionError:
        raise WeChatPermissionError(PERMISSION_MESSAGE)
    except FileNotFoundError:
        names = []
    for name in names:
        if not name.startswith("webview_"):
            continue
        cache = os.path.join(profiles, name, "Cache", "Cache_Data")
        try:
            if os.path.isdir(cache):
                dirs.append(cache)
        except PermissionError:
            raise WeChatPermissionError(PERMISSION_MESSAGE)
    if dirs:
        return dirs
    # 旧版微信（3.8 等）可能位于 Application Support 下，限制遍历深度
    alt = os.path.join(root, "Library", "Application Support", "com.tencent.xinWeChat")
    try:
        os.listdir(alt)
    except PermissionError:
        raise WeChatPermissionError(PERMISSION_MESSAGE)
    except FileNotFoundError:
        return dirs
    base_depth = alt.rstrip(os.sep).count(os.sep)
    for cur, sub, _ in os.walk(alt):
        depth = cur.rstrip(os.sep).count(os.sep) - base_depth
        if depth > 8:
            sub[:] = []
            continue
        if os.path.basename(cur) == "Cache_Data":
            dirs.append(cur)
            sub[:] = []
        elif os.path.basename(cur) in ("Cache", "GPUCache", "Code Cache"):
            sub[:] = []
    return dirs


def _parse_json_at(text, start):
    depth = 0
    in_string = False
    escaped = False
    for i in range(start, min(len(text), start + 16384)):
        ch = text[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except Exception:
                    return None
    return None


def _extract_candidates(raw, path):
    if b"centerTokenDto" not in raw and b"refreshExpireAt" not in raw:
        return []
    found = []
    for marker in re.finditer(rb'"centerTokenDto"', raw):
        starts = list(JSON_START.finditer(raw, max(0, marker.start() - 4096), marker.start()))
        if not starts:
            continue
        start = starts[-1].start()
        prefix = raw[max(0, start - 512):start].decode("utf-8", "ignore")
        if "code2Session" not in prefix or LYNK_APP_ID not in prefix:
            continue
        try:
            text = raw[start:start + 16384].decode("utf-8", "ignore")
        except Exception:
            continue
        obj = _parse_json_at(text, 0)
        if not isinstance(obj, dict):
            continue
        data = obj.get("data") or {}
        dto = data.get("centerTokenDto") or {}
        user = data.get("centerUserInfoDto") or {}
        token = str(dto.get("token") or "").strip()
        refresh = str(dto.get("refreshToken") or "").strip()
        if not token or not refresh:
            continue
        try:
            expire_at = int(dto.get("expireAt") or 0)
            refresh_expire_at = int(dto.get("refreshExpireAt") or 0)
        except (TypeError, ValueError):
            continue
        found.append({
            "token": token,
            "refreshToken": refresh,
            "expireAt": expire_at,
            "refreshExpireAt": refresh_expire_at,
            "name": str(user.get("displayName") or "").strip(),
            "mobile": str(user.get("mobile") or "").strip(),
            "userId": str(user.get("id") or "").strip(),
            "source": path,
        })
    return found


def scan_wechat_auth(progress=None):
    """只读扫描微信本地缓存，返回最新可用的领克登录态 dict；失败抛 RuntimeError。"""
    if sys.platform != "darwin" and not os.environ.get(CONTAINER_ENV):
        raise RuntimeError("仅支持 macOS")
    root = _container_root()
    try:
        os.stat(root)
    except PermissionError:
        raise WeChatPermissionError(PERMISSION_MESSAGE)
    except FileNotFoundError:
        raise RuntimeError("未找到微信数据目录，请确认已安装并登录 Mac 版微信")
    dirs = _cache_dirs(root)
    if not dirs:
        raise RuntimeError("未找到微信 WebView 缓存目录，请在 Mac 微信中打开「领克」小程序并进入「我的」页后再试")
    if progress:
        progress("发现 {0} 个微信缓存目录，正在扫描登录态…".format(len(dirs)))

    candidates = {}
    scanned = 0
    for folder in dirs:
        try:
            names = sorted(os.listdir(folder))
        except PermissionError:
            raise WeChatPermissionError(PERMISSION_MESSAGE)
        except OSError:
            continue
        for name in names:
            path = os.path.join(folder, name)
            try:
                if not os.path.isfile(path) or os.path.getsize(path) > MAX_CACHE_FILE:
                    continue
                with open(path, "rb") as f:
                    raw = f.read()
            except PermissionError:
                raise WeChatPermissionError(PERMISSION_MESSAGE)
            except OSError:
                continue
            scanned += 1
            for item in _extract_candidates(raw, path):
                current = candidates.get(item["token"])
                if current is None or item["expireAt"] > current["expireAt"]:
                    candidates[item["token"]] = item
        if progress:
            progress("已扫描 {0} 个缓存文件…".format(scanned))

    if not candidates:
        raise RuntimeError("未在微信缓存中找到领克小程序登录态，请在微信中打开「领克」小程序并进入「我的」页后再试")

    now_ms = int(time.time() * 1000)
    usable = [c for c in candidates.values()
              if c["expireAt"] > now_ms or c["refreshExpireAt"] > now_ms]
    if not usable:
        latest = max(candidates.values(), key=lambda c: c["refreshExpireAt"])
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(latest["refreshExpireAt"] / 1000))
        raise RuntimeError("找到的领克登录态已过期（刷新凭据已于 {0} 失效），请打开微信中的「领克」小程序重新登录后再读取".format(when))

    best = max(usable, key=lambda c: (c["expireAt"], c["refreshExpireAt"]))
    if progress:
        progress("已找到领克登录态，正在验证账号…")
    return best
