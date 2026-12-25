"""主题、字体与界面文案"""

import json
from pathlib import Path
import os
import sys
import tkinter as tk
from lynkauto import core


# ---------------------------------------------------------------- 主题
NAMES = {"default": "原主题", "blue": "雾白蓝", "orange": "石墨橙", "forest": "松林绿"}
_DEFAULT = dict(
    BG="#0F1317",
    SIDEBAR="#131720",
    CARD="#1A1F24",
    CARD_2="#1B2230",
    BORDER="#30363C",
    TEXT="#E8EEF7",
    MUTED="#A2ABB1",
    FAINT="#89959C",
    ACCENT="#C0FA58",
    ACCENT_DARK="#101408",
    ACCENT_HOVER="#B4E04A",
    GREEN="#3DDC97",
    GREEN_BG="#123326",
    RED="#FF7A7A",
    RED_BG="#3A1B1E",
    AMBER="#FFB454",
    AMBER_BG="#3A2B12",
    SIGNED="#303F29",
    GRAY_BG="#232A36",
    ENTRY="#0E141C", HOVER="#252E3E", DARK_HOVER="#1D2432", OFF="#434E56",
    DIS_BG="#2A3A22", DIS_FG="#788C5B", STEPS="#11161E",
)
_LIGHT = dict(_DEFAULT, ACCENT_DARK="#FFFFFF", GREEN="#176447", GREEN_BG="#DCFAEB",
              RED="#B32F38", RED_BG="#FCE5E6", AMBER="#854900", AMBER_BG="#FFF0CD",
              OFF="#BAC6D2", DIS_BG="#E3E9EF", DIS_FG="#576678")
PALETTES = {
    "default": _DEFAULT,
    "blue": dict(_LIGHT, BG="#F1F6FD", SIDEBAR="#E2EEFF", CARD="#FFFFFF", CARD_2="#EEF4FF",
                 BORDER="#CBD9EF", TEXT="#10294F", MUTED="#465E80", FAINT="#576C89",
                 ACCENT="#115DD7", ACCENT_HOVER="#094AB5", SIGNED="#DCEBFF", GRAY_BG="#E9EFF7",
                 ENTRY="#F8FAFF", HOVER="#DEEAFF", DARK_HOVER="#D4E5FF", STEPS="#EEF4FF"),
    "orange": dict(_DEFAULT, BG="#101113", SIDEBAR="#252629", CARD="#1D1E21", CARD_2="#292B30",
                   BORDER="#42454B", TEXT="#FAFAFA", MUTED="#BEC0C6", FAINT="#A4A5AB",
                   ACCENT="#FF912B", ACCENT_HOVER="#FFAD56", SIGNED="#45301E", GRAY_BG="#303135",
                   ENTRY="#151618", HOVER="#36383C", DARK_HOVER="#36383C", STEPS="#151618",
                   DIS_BG="#45301E", DIS_FG="#DBB694"),
    "forest": dict(_LIGHT, BG="#F1EFE5", SIDEBAR="#E0E8DA", CARD="#FCFAF2", CARD_2="#EAEFE4",
                   BORDER="#D4D8C9", TEXT="#16372C", MUTED="#496456", FAINT="#596E60",
                   ACCENT="#1B6349", ACCENT_HOVER="#114732", SIGNED="#D5E7D7", GRAY_BG="#E3E9DE",
                   ENTRY="#F7F6EB", HOVER="#DDE7D8", DARK_HOVER="#D4E2D2", STEPS="#EAEFE4"),
}
# Each pair has a dark and a light surface variant.
ACCENTS = {"默认": None, "蓝": ("#80B7FF", "#145DC8"), "橙": ("#FF993C", "#AD4600"),
           "绿": ("#74E2AB", "#146544"), "紫": ("#CAA2FF", "#733AC1")}


def apply(key, accent):
    global current, emphasis
    current = key if isinstance(key, str) and key in NAMES else "default"
    emphasis = accent if isinstance(accent, str) and accent in ACCENTS else "默认"
    palette = PALETTES[current].copy()
    if ACCENTS[emphasis]:
        color = ACCENTS[emphasis][int(current in ("blue", "forest"))]
        palette.update(ACCENT=color, ACCENT_HOVER=color)
    globals().update(palette)


def load():
    try:
        saved = json.loads(Path(core.data_path("appearance.json")).read_text(encoding="utf-8"))
        apply(saved.get("theme"), saved.get("accent"))
    except (OSError, ValueError, AttributeError):
        apply("default", "默认")


def save(key, accent):
    path = Path(core.data_path("appearance.json"))
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps({"theme": key, "accent": accent}), encoding="utf-8")
    temp.replace(path)
    apply(key, accent)


apply("default", "默认")

MAC = sys.platform == "darwin"
# Standalone Python builds used by uv can resolve Tcl scripts relative to the
# virtual environment instead of their base installation.
if MAC and not getattr(sys, "frozen", False):
    for library, version in (("tcl", tk.TclVersion), ("tk", tk.TkVersion)):
        directory = os.path.join(sys.base_prefix, "lib", f"{library}{version}")
        if os.path.isdir(directory):
            os.environ.setdefault(library.upper() + "_LIBRARY", directory)

FONT = "PingFang SC" if MAC else "Microsoft YaHei UI"


def F(size, weight="normal"):
    return (FONT, -(size + 3), weight)


PUSH_LABELS = {v: k for k, v in core.PUSH_TYPES.items()}
PUSH_ORDER = [core.PUSH_TYPES[k] for k in ("wecom", "dingtalk", "feishu", "pushplus", "serverchan", "bark", "custom")]
PUSH_HINTS = {
    "wecom": "粘贴企业微信机器人 Webhook 地址（https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=...）",
    "dingtalk": "粘贴钉钉机器人 Webhook 地址（https://oapi.dingtalk.com/robot/send?access_token=...）",
    "feishu": "粘贴飞书机器人 Webhook 地址（https://open.feishu.cn/open-apis/bot/v2/hook/...）",
    "pushplus": "填写 PushPlus Token（在 pushplus.plus 微信扫码获取）",
    "serverchan": "填写 Server酱 SendKey（sct.ftqq.com 获取）",
    "bark": "填写 Bark Key，或完整地址 https://api.day.app/你的Key",
    "custom": "填写接收 POST JSON 的 Webhook 地址（会发送 title / text 字段）",
}
WEEKDAYS = ["一", "二", "三", "四", "五", "六", "日"]
