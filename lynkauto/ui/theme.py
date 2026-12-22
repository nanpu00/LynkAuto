"""主题、字体与界面文案"""

import os
import sys
import tkinter as tk
from lynkauto import core


# ---------------------------------------------------------------- 主题
BG = "#0F1317"
SIDEBAR = "#131720"
CARD = "#1A1F24"
CARD_2 = "#1B2230"
BORDER = "#30363C"
TEXT = "#E8EEF7"
MUTED = "#A2ABB1"
FAINT = "#89959C"
ACCENT = "#C0FA58"
ACCENT_DARK = "#101408"
ACCENT_HOVER = "#B4E04A"
GREEN = "#3DDC97"
GREEN_BG = "#123326"
RED = "#FF7A7A"
RED_BG = "#3A1B1E"
AMBER = "#FFB454"
AMBER_BG = "#3A2B12"
SIGNED = "#303F29"
GRAY_BG = "#232A36"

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
