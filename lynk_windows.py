import ctypes
import json
import os
from ctypes import wintypes

# ---------------------------------------------------------------- 微信内存读取

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000
READABLE = (0x02, 0x04, 0x08, 0x20, 0x40)
TH32CS_SNAPPROCESS = 0x00000002
_kernel32 = None


class _MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", wintypes.DWORD), ("PartitionId", wintypes.WORD),
        ("RegionSize", ctypes.c_size_t), ("State", wintypes.DWORD),
        ("Protect", wintypes.DWORD), ("Type", wintypes.DWORD),
    ]


class _PROCESSENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)), ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_char * wintypes.MAX_PATH),
    ]


def _list_wechat_processes():
    global _kernel32
    if os.name != "nt":
        return []
    if _kernel32 is None:
        _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32 = _kernel32
    snapshot = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snapshot == -1:
        return []
    result = []
    try:
        entry = _PROCESSENTRY32()
        entry.dwSize = ctypes.sizeof(_PROCESSENTRY32)
        ok = k32.Process32First(snapshot, ctypes.byref(entry))
        while ok:
            name = entry.szExeFile.decode("utf-8", "ignore")
            if "wechatappex.exe" in name.lower():
                result.append((entry.th32ProcessID, name))
            ok = k32.Process32Next(snapshot, ctypes.byref(entry))
    finally:
        k32.CloseHandle(snapshot)
    return result


def _readable_regions(k32, handle):
    mbi = _MEMORY_BASIC_INFORMATION()
    address = 0
    max_addr = 0x7FFFFFFF0000 if ctypes.sizeof(ctypes.c_void_p) == 8 else 0x7FFFFFFF
    while address < max_addr:
        ret = k32.VirtualQueryEx(handle, ctypes.c_void_p(address), ctypes.byref(mbi), ctypes.sizeof(mbi))
        if not ret:
            break
        base = mbi.BaseAddress or 0
        size = mbi.RegionSize or 0
        if size == 0:
            break
        if mbi.State == MEM_COMMIT and mbi.Protect in READABLE:
            yield base, min(size, 32 * 1024 * 1024)
        address = base + size


def _balanced_json(text, start):
    depth = 0
    in_string = False
    escaped = False
    for i in range(start, min(len(text), start + 4096)):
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
                return text[start:i + 1]
    return None


def _extract_auth_json(text):
    found = []
    idx = 0
    while True:
        idx = text.find('{"token":', idx)
        if idx < 0:
            break
        blob = _balanced_json(text, idx)
        if blob and "refreshToken" in blob and "expireAt" in blob:
            try:
                data = json.loads(blob)
                if data.get("token") and data.get("refreshToken"):
                    found.append(data)
            except Exception:
                pass
        idx += 9
    return found


def scan_wechat_auth(progress=None):
    """只读扫描微信小程序进程，返回最新 authToken dict；失败抛 RuntimeError。"""
    if os.name != "nt":
        raise RuntimeError("仅支持 Windows")
    global _kernel32
    if _kernel32 is None:
        _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32 = _kernel32
    targets = _list_wechat_processes()
    if not targets:
        raise RuntimeError("未检测到微信 PC 小程序进程，请先打开微信 PC 并进入领克小程序")
    if progress:
        progress("发现 {0} 个微信小程序进程，正在扫描登录态…".format(len(targets)))

    ascii_marker = b"refreshExpireAt"
    utf16_marker = "refreshExpireAt".encode("utf-16-le")
    candidates = {}
    for n, (pid, name) in enumerate(targets):
        if progress:
            progress("正在扫描微信小程序进程（{0}/{1}）…".format(n + 1, len(targets)))
        handle = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
        if not handle:
            continue
        try:
            for base, size in _readable_regions(k32, handle):
                if size < 2048:
                    continue
                buf = ctypes.create_string_buffer(size)
                read = ctypes.c_size_t(0)
                ok = k32.ReadProcessMemory(handle, ctypes.c_void_p(base), buf, size, ctypes.byref(read))
                if not ok or not read.value:
                    continue
                raw = buf.raw[: read.value]
                if ascii_marker in raw:
                    for data in _extract_auth_json(raw.decode("utf-8", "ignore")):
                        candidates[data["token"]] = data
                if utf16_marker in raw:
                    for data in _extract_auth_json(raw.decode("utf-16-le", "ignore")):
                        candidates[data["token"]] = data
        finally:
            k32.CloseHandle(handle)

    if not candidates:
        raise RuntimeError("未在微信内存中找到领克小程序登录态，请确认已在微信 PC 中打开领克小程序并完成登录")
    best = max(candidates.values(), key=lambda d: int(d.get("expireAt") or 0))
    if progress:
        progress("已找到登录态，正在验证账号…")
    return best
