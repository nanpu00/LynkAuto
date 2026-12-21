#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LynkAuto 桌面界面（tkinter，深色主题）。"""

import calendar as calmod
import math
import os
import sys
import threading
import queue
import tkinter as tk
from datetime import date, datetime
from tkinter import ttk, filedialog

import lynk_auto as core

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


def rounded(canvas, w, h, color, r):
    canvas.delete("surface")
    r = min(r, w / 2, h / 2)
    style = dict(fill=color, outline="", tags="surface")
    canvas.create_rectangle(r, 0, w-r, h, **style)
    canvas.create_rectangle(0, r, w, h-r, **style)
    for x in (0, w-2*r):
        for y in (0, h-2*r):
            canvas.create_oval(x, y, x+2*r, y+2*r, **style)
    canvas.tag_lower("surface")


class FlatButton(tk.Canvas):
    """自绘扁平按钮。

    Tk 9 在 macOS 上改用原生外观渲染 tk.Button，会忽略 bg，导致深色主题下按钮变白。
    这里用 Canvas + Label 实现，保留 configure(text/state/bg/fg/cursor) 接口。
    """

    def __init__(self, parent, text, command, font, bg, fg, hover, dis_bg, dis_fg,
                 padx=0, pady=0, width=None, cursor="hand2"):
        super().__init__(parent, bg=parent.cget("bg"), highlightthickness=0, bd=0, takefocus=0)
        self.bind("<Configure>", lambda e: self._paint())
        self.configure_focus_keys()
        self._command = command
        self._enabled = True
        self._hovered = False
        self._pressed = False
        self._normal_bg, self._normal_fg = bg, fg
        self._hover = hover
        self._dis_bg, self._dis_fg = dis_bg, dis_fg
        self._cursor = cursor
        self.label = tk.Label(
            self, text=text, font=font, bg=bg, fg=fg, padx=0, pady=0,
            bd=0, highlightthickness=0, cursor=cursor,
        )
        self.label.pack(padx=padx, pady=pady, expand=True)
        if width:
            self.label.configure(width=width)
        for widget in (self, self.label):
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)
            widget.bind("<ButtonPress-1>", self._on_press)
            widget.bind("<ButtonRelease-1>", self._on_release)

    def configure_focus_keys(self):
        tk.Canvas.configure(self, takefocus=1)
        self.bind("<Return>", self._activate)
        self.bind("<space>", self._activate)
        self.bind("<FocusIn>", lambda e: self._paint())
        self.bind("<FocusOut>", lambda e: self._paint())

    def _activate(self, _event):
        if self._enabled and self._command:
            self._command()

    def _paint(self):
        if self._enabled:
            bg = self._hover if (self._hovered or self._pressed) else self._normal_bg
            fg, cur = self._normal_fg, self._cursor
        else:
            bg, fg, cur = self._dis_bg, self._dis_fg, "arrow"
        rounded(self, self.winfo_width(), self.winfo_height(), bg, 11)
        self.delete("focus")
        if self.focus_get() is self:
            self.create_line(12, self.winfo_height()-4, self.winfo_width()-12,
                             self.winfo_height()-4, fill=fg, width=2, tags="focus")
        self.label.configure(bg=bg, fg=fg, cursor=cur)

    def _on_enter(self, _e=None):
        if self._enabled:
            self._hovered = True
            self._paint()

    def _on_leave(self, _e=None):
        self._hovered = False
        self._pressed = False
        self._paint()

    def _on_press(self, _e=None):
        if self._enabled:
            self._pressed = True
            self._paint()

    def _on_release(self, event):
        if not self._enabled or not self._pressed:
            return
        self._pressed = False
        inside = (0 <= event.x <= event.widget.winfo_width()
                  and 0 <= event.y <= event.widget.winfo_height())
        self._paint()
        if inside and callable(self._command):
            self._command()

    def configure(self, **kw):
        state = kw.pop("state", None)
        text = kw.pop("text", None)
        bg = kw.pop("bg", None)
        fg = kw.pop("fg", None)
        hover = kw.pop("hover", None)
        command = kw.pop("command", None)
        cursor = kw.pop("cursor", None)
        if state is not None:
            self._enabled = str(state) not in ("disabled", "readonly")
        if command is not None:
            self._command = command
        if text is not None:
            self.label.configure(text=text)
        if hover is not None:
            self._hover = hover
        if cursor is not None:
            self._cursor = cursor
        if bg is not None:
            if self._enabled:
                self._normal_bg = bg
            else:
                self._dis_bg = bg
        if fg is not None:
            if self._enabled:
                self._normal_fg = fg
            else:
                self._dis_fg = fg
        self._paint()
        if kw:
            tk.Canvas.configure(self, **kw)

    config = configure

    def __getitem__(self, key):
        if key == "state":
            return "normal" if self._enabled else "disabled"
        return super().__getitem__(key)


class CheckToggle(tk.Frame):
    """深色主题复选框（原生 tk.Checkbutton 在 Tk 9 macOS 上会渲染成浅色方块）。"""

    def __init__(self, parent, text, variable, font, bg, fg):
        super().__init__(parent, bg=parent.cget("bg"), highlightthickness=0, bd=0, takefocus=0)
        self.variable = variable
        self._bg, self._fg = bg, fg
        self.canvas = tk.Canvas(self, width=42, height=24, bg=bg, highlightthickness=0, cursor="hand2")
        self.canvas.pack(side="left")
        self.label = tk.Label(self, text=text, font=font, bg=bg, fg=fg, cursor="hand2")
        self.label.pack(side="left", padx=(6, 0))
        self._trace = variable.trace_add("write", lambda *a: self._draw())
        for widget in (self, self.canvas, self.label):
            widget.bind("<Button-1>", self._toggle)
        self._draw()

    def _toggle(self, _e=None):
        self.variable.set(not bool(self.variable.get()))

    def _draw(self):
        c = self.canvas
        c.delete("all")
        on = bool(self.variable.get())
        rounded(c, 42, 24, ACCENT if on else "#434E56", 12)
        x = 21 if on else 3
        c.create_oval(x, 3, x+18, 21, fill=BG if on else TEXT, outline="")


class App:
    def __init__(self, root):
        self.root = root
        root.title("领克自动助手")
        root.minsize(1060, 650)
        root.configure(bg=BG)
        self.center_window(1080, 716)

        self.overview = None
        self.cal_month = datetime.now().strftime("%Y-%m")
        self.cal_cache = {}
        self.sign_busy = False
        self.share_busy = False
        self.setup_modal = None
        self.toast_label = None
        self.toast_after = None
        self._initialized = False
        self._auto_sched_done = False

        # Tk on macOS must only be accessed on the main thread.
        self.callbacks = queue.SimpleQueue()
        self.root.after(60, self.drain_callbacks)
        self.setup_style()
        self.build_layout()
        self.load_overview(force=False)

    def drain_callbacks(self):
        self.root.after(60, self.drain_callbacks)
        while not self.callbacks.empty():
            self.callbacks.get_nowait()()

    def center_window(self, w, h):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        outer_extra = 44  # 标题栏 + 边框
        work = sh - 48    # 预留任务栏
        h = max(700, min(h, work - outer_extra - 12))
        w = max(1040, min(w, sw - 40))
        x = max(0, (sw - w) // 2)
        y = max(4, (work - outer_extra - h) // 2)
        self.root.geometry("{0}x{1}+{2}+{3}".format(w, h, x, y))

    # ------------------------------------------------------------ ttk 样式
    def setup_style(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Dark.TCombobox",
            fieldbackground=CARD_2,
            background=CARD_2,
            foreground=TEXT,
            arrowcolor=TEXT,
            bordercolor=BORDER,
            lightcolor=CARD_2,
            darkcolor=CARD_2,
            selectbackground=CARD_2,
            selectforeground=TEXT,
            padding=5,
            arrowsize=13,
            relief="flat",
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", CARD_2), ("disabled", CARD)],
            foreground=[("readonly", TEXT), ("disabled", FAINT)],
            background=[("active", CARD_2), ("readonly", CARD_2)],
            arrowcolor=[("disabled", FAINT), ("!disabled", TEXT)],
            bordercolor=[("focus", ACCENT), ("!focus", BORDER)],
        )
        self.root.option_add("*TCombobox*Listbox.background", CARD_2)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.root.option_add("*TCombobox*Listbox.selectForeground", ACCENT_DARK)
        self.root.option_add("*TCombobox*Listbox.font", F(11))

    # ------------------------------------------------------------ 通用控件
    def make_button(self, parent, text, command, kind="primary", small=False, width=None):
        pad_y = 7 if small else 11
        pad_x = 10 if small else 16
        size = 11 if small else 12
        if kind == "primary":
            bg, fg, hover = ACCENT, ACCENT_DARK, ACCENT_HOVER
            dis_bg, dis_fg = "#2A3A22", "#788C5B"
        elif kind == "ghost":
            bg, fg, hover = CARD_2, TEXT, "#252E3E"
            dis_bg, dis_fg = CARD, FAINT
        else:  # dark
            bg, fg, hover = SIDEBAR, TEXT, "#1D2432"
            dis_bg, dis_fg = CARD, FAINT
        btn = FlatButton(
            parent, text=text, command=command, font=F(size, "bold" if kind == "primary" else "normal"),
            bg=bg, fg=fg, hover=hover, dis_bg=dis_bg, dis_fg=dis_fg,
            padx=pad_x, pady=pad_y, width=width, cursor="hand2",
        )
        btn._dis_bg = dis_bg
        btn._bg = bg
        btn._hover = hover
        btn._dis_fg = dis_fg
        btn._fg = fg
        return btn

    def set_button_enabled(self, btn, enabled, text=None, kind_bg=None):
        if text is not None:
            btn.configure(text=text)
        if enabled:
            btn.configure(state="normal", bg=kind_bg or btn._bg, cursor="hand2")
        else:
            btn.configure(state="disabled", bg=btn._dis_bg, cursor="arrow")

    def make_card(self, parent, **kw):
        card = tk.Canvas(parent, bg=BG, highlightthickness=0, bd=0, **kw)
        card.bind("<Configure>", lambda e: rounded(card, e.width, e.height, CARD, 20))
        return card

    def make_entry(self, parent, textvariable=None, width=None, show=None):
        e = tk.Entry(
            parent, textvariable=textvariable, font=F(11), bg="#0E141C", fg=TEXT,
            insertbackground=TEXT, relief="flat", highlightthickness=1,
            highlightbackground=BORDER, highlightcolor=ACCENT, width=width or 24,
        )
        if show:
            e.configure(show=show)
        return e

    # ------------------------------------------------------------ 布局
    def build_layout(self):
        self.logo = tk.PhotoImage(file=core.resource_path("assets/logo.png"))
        self.dusk = tk.PhotoImage(file=core.resource_path("assets/dusk.png"))
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True, padx=30, pady=(12, 16))
        self.build_header(outer)
        self.build_banner(outer)
        self.canvas = tk.Canvas(outer, bg=BG, bd=0, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.main = tk.Frame(self.canvas, bg=BG)
        win = self.canvas.create_window((0, 0), window=self.main, anchor="nw")
        self.main.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(win, width=e.width))
        self.root.bind_all("<MouseWheel>", self.on_mousewheel)
        key = "Command" if MAC else "Control"
        for i, page in enumerate(("今日概览", "签到日历", "设置"), 1):
            self.root.bind(f"<{key}-{i}>", lambda e, name=page: self.show_page(name))

        self.home = tk.Frame(self.main, bg=BG)
        self.left = tk.Frame(self.home, bg=BG, width=466)
        self.right = tk.Frame(self.home, bg=BG)
        self.build_meter(self.left)
        self.build_status_row(self.left)
        self.build_calendar(self.right)
        self.build_summary(self.right)
        self.settings = tk.Frame(self.main, bg=BG)
        account = self.make_card(self.settings)
        account.pack(fill="x", pady=(0, 12))
        row = tk.Frame(account, bg=CARD)
        row.pack(fill="x", padx=24, pady=24)
        self.account_label = tk.Label(row, text="我的账号", font=F(14, "bold"), bg=CARD, fg=TEXT)
        self.account_label.pack(side="left")
        self.acc_uid = tk.Label(row, font=F(10), bg=CARD, fg=MUTED)
        self.acc_uid.pack(side="left", padx=14)
        self.make_button(row, "切换账号", self.open_setup_switch).pack(side="right")
        self.make_button(row, "导出会话", self.on_export_session, "ghost").pack(side="right", padx=14)
        self.build_schedule(self.settings)
        self.build_push(self.settings)
        self.toast_label = tk.Label(self.root, font=F(11), bg=CARD_2, fg=TEXT,
                                    padx=18, pady=9, highlightthickness=1, highlightbackground=BORDER)
        self.show_page("今日概览")

    def on_mousewheel(self, event):
        if self.main.winfo_height() > self.canvas.winfo_height() and not self.setup_modal:
            self.canvas.yview_scroll(-event.delta if MAC else int(-event.delta / 120), "units")

    def show_page(self, name):
        self.page = name
        for key, item in self.tabs.items():
            item.configure(fg=ACCENT if name == key else MUTED)
        self.active_line.place(in_=self.tabs[name], relwidth=1, rely=1, y=8)
        self.active_line.lift()
        for panel in (self.home, self.settings, self.left, self.right, self.summary):
            panel.pack_forget()
        if name == "设置":
            self.settings.pack(fill="x")
        else:
            self.home.pack(fill="x")
            if name == "今日概览":
                self.left.pack(side="left", anchor="n", padx=(0, 22))
                self.summary.pack(fill="x", pady=(20, 0))
            self.right.pack(side="left", fill="x", expand=True, anchor="n")
            self.cal_canvas.configure(height=480 if name == "签到日历" else 300)
            self.render_calendar()
        self.canvas.yview_moveto(0)

    def build_header(self, parent):
        bar = tk.Frame(parent, bg=BG)
        bar.pack(fill="x", pady=(4, 22))
        tk.Label(bar, image=self.logo, bg=BG).pack(side="left")
        tk.Label(bar, text="LynkAuto", font=("Arial", -24, "bold"), bg=BG, fg=TEXT).pack(side="left", padx=(9, 48))
        self.tabs = {}
        self.active_line = tk.Frame(bar, height=2, bg=ACCENT)
        for name in ("今日概览", "签到日历", "设置"):
            item = tk.Label(bar, text=name, fg=MUTED, bg=BG, font=F(13, "bold"), cursor="hand2")
            item.pack(side="left", padx=16)
            item.bind("<Button-1>", lambda e, key=name: self.show_page(key))
            self.tabs[name] = item
        self.acc_name = tk.Label(bar, text="我的账号", fg=TEXT, bg=BG, font=F(13), cursor="hand2")
        self.acc_name.pack(side="right", padx=(9, 0))
        self.acc_name.bind("<Button-1>", lambda e: self.show_page("设置"))
        self.avatar = tk.Canvas(bar, width=36, height=36, highlightthickness=0, bg=BG)
        self.avatar.pack(side="right")
        self.btn_refresh = self.make_button(bar, "↻  刷新", self.on_refresh, "dark")
        self.btn_refresh.pack(side="right", padx=24)

    def build_meter(self, parent):
        self.meter = tk.Canvas(parent, width=466, height=370, bg=BG, highlightthickness=0)
        self.meter.pack()
        self.draw_meter({})

    def draw_meter(self, account):
        c = self.meter
        c.delete("all")
        rounded(c, 466, 370, CARD, 20)
        c.create_image(0, 0, image=self.dusk, anchor="nw")
        try:
            days = max(0, int(account.get("streak") or 0))
        except (TypeError, ValueError):
            days = 0
        stage = (days - 1) % 14 + 1 if days else 0
        hint = "今天开始签到"
        if days:
            hint = ("已连续签到 %d 周" % (days // 7) if stage == 14 else
                    "再签 %d 天，满 %d 周" % (14-stage, (days//14+1)*2))
        if not self.overview or self.overview.get("need_setup"):
            hint = "连接账号后同步"
        for extent, color in ((208, "#536064"), (208*stage/14, ACCENT)):
            if not extent:
                continue
            c.create_arc(112, 31, 354, 273, start=194, extent=-extent,
                         style="arc", width=9, outline=color)
            for deg in (-104, -104 + extent):
                x = 233 + 121 * math.sin(math.radians(deg))
                y = 152 - 121 * math.cos(math.radians(deg))
                c.create_oval(x-4.5, y-4.5, x+4.5, y+4.5, outline="", fill=color)
        for i in range(43):
            a = math.radians(-104 + i * 208 / 42)
            dx, dy = math.sin(a), -math.cos(a)
            r = 94 if i % 3 == 0 else 100
            c.create_line(233+105*dx, 152+105*dy, 233+r*dx, 152+r*dy,
                          width=2, fill=ACCENT if i <= stage*3 else MUTED)
        c.create_text(233, 88, text="连续签到", font=F(13, "bold"), fill=TEXT)
        size = 78 if days < 100 else 58 if days < 1000 else 45
        digits = c.create_text(226, 139, text=str(days), font=("Arial", -size, "bold italic"), fill=TEXT)
        c.create_text(c.bbox(digits)[2]+11, 159, text="天", font=F(13), fill=TEXT)
        c.create_text(233, 202, text=hint, font=F(11), fill=TEXT)
        c.create_line(233, 306, 233, 344, fill=BORDER)
        for x, symbol, title, key in ((39, "◎", "积分", "points"), (263, "ϟ", "能量体", "energy")):
            value = str(account.get(key, "—"))
            if value.isdecimal():
                value = format(int(value), ",")
            c.create_text(x, 325, text=symbol, fill=ACCENT, font=F(17))
            c.create_text(x+16, 325, text=title, anchor="w", fill=MUTED, font=F(12))
            c.create_text(x+77, 325, text=value, anchor="w", fill=TEXT,
                          font=("Arial", -25 if len(value) <= 6 else -18, "bold"))

    def build_status_row(self, parent):
        card = self.make_card(parent)
        card.pack(fill="x", pady=(20, 0))
        wrap = tk.Frame(card, bg=CARD)
        wrap.pack(fill="x", padx=25, pady=22)
        head = tk.Frame(wrap, bg=CARD)
        head.pack(fill="x", pady=(0, 8))
        tk.Label(head, text="今日任务", font=F(16, "bold"), bg=CARD, fg=TEXT).pack(side="left")
        self.task_count = tk.Label(head, text="0 / 2", font=F(12), bg=CARD, fg=MUTED)
        self.task_count.pack(side="left", padx=12)
        self.task_rows = {}
        for kind, title, command in (("sign", "每日签到", self.on_action_sign), ("share", "分享热爱", self.on_action_share)):
            if kind == "share":
                tk.Frame(wrap, height=1, bg=BORDER).pack(fill="x")
            row = tk.Frame(wrap, bg=CARD, height=68)
            row.pack(fill="x")
            row.pack_propagate(False)
            badge = tk.Canvas(row, bg=CARD, width=36, height=36, highlightthickness=0)
            badge.pack(side="left")
            tk.Label(row, text=title, font=F(13, "bold"), bg=CARD, fg=TEXT).pack(side="left", padx=12)
            button = self.make_button(row, "立即签到" if kind == "sign" else "立即分享", command)
            button.pack(side="right")
            label = tk.Label(row, bg=CARD, fg=MUTED, font=F(11))
            label.pack(side="right", padx=8)
            self.task_rows[kind] = (badge, label, button)
            if kind == "share":
                self.btn_copy_link = self.make_button(row, "复制链接", self.on_copy_link, "ghost", small=True)
        self.btn_sign = self.task_rows["sign"][2]
        self.btn_share = self.task_rows["share"][2]

    def build_summary(self, parent):
        self.summary = self.make_card(parent)
        wrap = tk.Frame(self.summary, bg=CARD)
        wrap.pack(fill="x", padx=26, pady=22)
        top = tk.Frame(wrap, bg=CARD)
        top.pack(fill="x")
        tk.Label(top, text="◷  每日计划", font=F(15, "bold"), bg=CARD, fg=TEXT).pack(side="left")
        self.quick_enabled = tk.BooleanVar()
        self.quick_toggle = CheckToggle(top, "", self.quick_enabled, F(10), CARD, TEXT)
        self.quick_toggle.pack(side="right")
        self.quick_enabled.trace_add("write", self.quick_schedule)
        row = tk.Frame(wrap, bg=CARD)
        row.pack(fill="x", pady=(9, 13))
        self.plan_times = tk.Label(row, font=F(13), bg=CARD, fg=TEXT)
        self.plan_times.pack(side="left")
        self.make_button(row, "编辑计划  ›", lambda: self.show_page("设置"), "ghost", True).pack(side="right")
        tk.Frame(wrap, height=1, bg=BORDER).pack(fill="x")
        end = tk.Frame(wrap, bg=CARD)
        end.pack(fill="x", pady=(14, 0))
        tk.Label(end, text="♢  推送通知", font=F(13, "bold"), bg=CARD, fg=TEXT).pack(side="left")
        self.push_summary = tk.Label(end, font=F(12), bg=CARD, fg=MUTED, cursor="hand2")
        self.push_summary.pack(side="right")
        self.push_summary.bind("<Button-1>", lambda e: self.show_page("设置"))

    def quick_schedule(self, *_):
        if getattr(self, "_syncing", False):
            return
        if not self.overview or self.overview.get("need_setup"):
            self.set_quick(False)
            self.open_setup_modal()
            return
        if self.btn_save_sched["state"] == "disabled":
            self.set_quick(not self.quick_enabled.get())
            return
        # The overview switch must not apply unsaved changes on the settings page.
        saved = self.overview.get("schedule", {})
        self.save_schedule(self.quick_enabled.get(), saved.get("sign_time", "09:00"),
                           saved.get("share_time", "09:20"))

    def set_quick(self, enabled):
        self._syncing = True
        self.quick_enabled.set(enabled)
        self._syncing = False

    def build_banner(self, parent):
        self.banner = tk.Frame(parent, bg=AMBER_BG, highlightthickness=1, highlightbackground="#5A4218")
        self.banner_label = tk.Label(self.banner, text="", font=F(10), bg=AMBER_BG, fg=AMBER, anchor="w", justify="left")
        self.banner_label.pack(side="left", padx=12, pady=8, fill="x", expand=True)
        self.banner_btn = self.make_button(self.banner, "重新绑定账号", self.open_setup_switch, kind="primary", small=True)
        self.banner_btn.pack(side="right", padx=8, pady=5)
        self.banner.pack_forget()

    def build_calendar(self, parent):
        card = self.make_card(parent)
        card.pack(fill="x")
        wrap = tk.Frame(card, bg=CARD)
        wrap.pack(fill="both", expand=True, padx=23, pady=(23, 20))

        head = tk.Frame(wrap, bg=CARD)
        head.pack(fill="x")
        left = tk.Frame(head, bg=CARD)
        left.pack(side="left")
        tk.Label(left, text="签到日历", font=F(13, "bold"), bg=CARD, fg=TEXT).pack(side="left")
        self.cal_sub = tk.Label(left, text="", font=F(9), bg=CARD, fg=MUTED)
        self.cal_sub.pack(side="left", padx=(10, 0), pady=(3, 0))
        right = tk.Frame(head, bg=CARD)
        right.pack(side="right")
        self.btn_prev = self.make_button(right, "‹", lambda: self.change_month(-1), kind="ghost", small=True, width=2)
        self.btn_prev.pack(side="left")
        self.month_label = tk.Label(right, text="", font=F(11, "bold"), bg=CARD, fg=TEXT, width=10)
        self.month_label.pack(side="left", padx=4)
        self.btn_next = self.make_button(right, "›", lambda: self.change_month(1), kind="ghost", small=True, width=2)
        self.btn_next.pack(side="left")

        self.cal_canvas = tk.Canvas(wrap, bg=CARD, highlightthickness=0, height=300)
        self.cal_canvas.pack(fill="x", pady=(2, 0))
        self.cal_canvas.bind("<Configure>", lambda e: self.render_calendar())

        legend = tk.Frame(wrap, bg=CARD)
        legend.pack(pady=(12, 0))
        self._legend_item(legend, SIGNED, "已签到", filled=True)
        self._legend_item(legend, ACCENT, "今天", filled=True)
        self._legend_item(legend, MUTED, "漏签", filled=False)
        self.cal_hint = tk.Label(legend, text="", font=F(9), bg=CARD, fg=FAINT)
        self.cal_hint.pack(side="right")

    def _legend_item(self, parent, color, text, filled):
        box = tk.Frame(parent, bg=CARD)
        box.pack(side="left", padx=(0, 16))
        c = tk.Canvas(box, width=14, height=14, bg=CARD, highlightthickness=0)
        c.pack(side="left")
        if filled:
            c.create_oval(2, 2, 12, 12, fill=color, outline="")
        else:
            c.create_oval(2, 2, 12, 12, fill="", outline=color, dash=(2, 2))
        tk.Label(box, text=text, font=F(9), bg=CARD, fg=MUTED).pack(side="left", padx=(5, 0))

    def build_schedule(self, parent):
        card = self.make_card(parent)
        card.pack(fill="x", pady=(0, 10))
        wrap = tk.Frame(card, bg=CARD)
        wrap.pack(fill="x", padx=24, pady=22)

        head = tk.Frame(wrap, bg=CARD)
        head.pack(fill="x")
        tk.Label(head, text="定时任务", font=F(13, "bold"), bg=CARD, fg=TEXT).pack(side="left")
        tk.Label(head, text="使用系统定时任务，每天自动执行", font=F(9), bg=CARD, fg=MUTED).pack(side="left", padx=(10, 0), pady=(3, 0))
        self.sch_enabled = tk.BooleanVar(value=True)
        self.chk_sch = CheckToggle(head, "启用每日定时", self.sch_enabled, F(10), CARD, TEXT)
        self.chk_sch.pack(side="right")

        row = tk.Frame(wrap, bg=CARD)
        row.pack(fill="x", pady=(9, 0))
        tk.Label(row, text="签到时间", font=F(10), bg=CARD, fg=MUTED).pack(side="left")
        self.sign_h, self.sign_m = self._time_selectors(row)
        tk.Label(row, text="分享时间", font=F(10), bg=CARD, fg=MUTED).pack(side="left", padx=(24, 0))
        self.share_h, self.share_m = self._time_selectors(row)
        self.btn_save_sched = self.make_button(row, "保存并应用", self.on_save_schedule, kind="primary", small=True)
        self.btn_save_sched.pack(side="right")
        self.sch_hint = tk.Label(wrap, text="", font=F(9), bg=CARD, fg=FAINT, anchor="w", justify="left")
        self.sch_hint.pack(fill="x", pady=(6, 0))

    def _time_selectors(self, parent):
        hours = ["{0:02d}".format(h) for h in range(24)]
        mins = ["{0:02d}".format(m) for m in range(60)]
        h = ttk.Combobox(parent, values=hours, width=3, state="readonly", style="Dark.TCombobox", font=F(11))
        h.pack(side="left", padx=(8, 2))
        tk.Label(parent, text=":", font=F(11, "bold"), bg=CARD, fg=MUTED).pack(side="left")
        m = ttk.Combobox(parent, values=mins, width=3, state="readonly", style="Dark.TCombobox", font=F(11))
        m.pack(side="left", padx=(2, 0))
        return h, m

    def build_push(self, parent):
        card = self.make_card(parent)
        card.pack(fill="x")
        wrap = tk.Frame(card, bg=CARD)
        wrap.pack(fill="x", padx=24, pady=22)

        head = tk.Frame(wrap, bg=CARD)
        head.pack(fill="x")
        tk.Label(head, text="推送通知", font=F(13, "bold"), bg=CARD, fg=TEXT).pack(side="left")
        tk.Label(head, text="每日任务完成后推送到手机", font=F(9), bg=CARD, fg=MUTED).pack(side="left", padx=(10, 0), pady=(3, 0))
        self.push_enabled = tk.BooleanVar(value=False)
        self.chk_push = CheckToggle(head, "启用推送", self.push_enabled, F(10), CARD, TEXT)
        self.chk_push.pack(side="right")

        row = tk.Frame(wrap, bg=CARD)
        row.pack(fill="x", pady=(9, 0))
        self.push_type = ttk.Combobox(row, values=PUSH_ORDER, width=14, state="readonly",
                                      style="Dark.TCombobox", font=F(10))
        self.push_type.pack(side="left")
        self.push_type.bind("<<ComboboxSelected>>", lambda e: self.update_push_hint())
        self.push_target_var = tk.StringVar()
        self.push_entry = self.make_entry(row, textvariable=self.push_target_var)
        self.push_entry.pack(side="left", fill="x", expand=True, padx=(10, 8), ipady=4)
        self.btn_test_push = self.make_button(row, "测试推送", self.on_test_push, kind="ghost", small=True)
        self.btn_test_push.pack(side="left", padx=(0, 6))
        self.btn_save_push = self.make_button(row, "保存", self.on_save_push, kind="primary", small=True)
        self.btn_save_push.pack(side="left")
        self.push_hint = tk.Label(wrap, text="", font=F(9), bg=CARD, fg=FAINT, anchor="w", justify="left")
        self.push_hint.pack(fill="x", pady=(6, 0))

    def load_overview(self, force=False, month=None):
        if month:
            self.cal_month = month
        self.set_refreshing(True)

        def worker():
            try:
                data = core.get_overview(month=self.cal_month, force=force)
                self.callbacks.put(lambda: self.on_overview(data))
            except Exception as exc:
                self.callbacks.put(lambda exc=exc: self.on_overview_error(str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def on_overview_error(self, err):
        self._refresh_requested = False
        self.set_refreshing(False)
        self.show_toast("加载失败：{0}".format(err), "error")

    def on_overview(self, data):
        self.set_refreshing(False)
        if getattr(self, "_refresh_requested", False) and not data.get("notice") and not data.get("need_setup"):
            self.show_toast("已刷新账号状态", "success")
        self._refresh_requested = False
        self.overview = data
        self.render_overview()
        if data.get("need_setup") and not self.setup_modal:
            self.root.after(250, lambda: self.open_setup_modal("setup"))
        if not data.get("need_setup") and not self._auto_sched_done:
            sched = data.get("schedule", {})
            tasks = data.get("tasks", {})
            cur_exe = core._task_command("sign")[0]
            registered = (tasks.get("sign", {}).get("registered") and tasks.get("share", {}).get("registered")
                          and tasks.get("sign", {}).get("exe") == cur_exe
                          and tasks.get("share", {}).get("exe") == cur_exe)
            if sched.get("enabled", True) and not registered:
                self._auto_sched_done = True
                self.auto_apply_schedule(sched.get("sign_time", "09:00"), sched.get("share_time", "09:20"))

    def auto_apply_schedule(self, sign_time, share_time):
        def worker():
            try:
                core.apply_schedule_and_save(True, sign_time, share_time)
                core.clear_overview_cache()
                self.callbacks.put(lambda: self.load_overview(force=True))
            except Exception as exc:
                core.log("自动应用定时任务失败: {0}".format(exc), "ERROR")
        threading.Thread(target=worker, daemon=True).start()

    def set_refreshing(self, busy):
        if busy:
            self.set_button_enabled(self.btn_refresh, False, "刷新中…")
        else:
            self.set_button_enabled(self.btn_refresh, True, "↻  刷新")

    def render_overview(self):
        data = self.overview
        if not data:
            return
        acc = data.get("account", {})
        name = acc.get("name") or ("未绑定" if data.get("need_setup") else "领克车主")
        self.acc_name.configure(text=name[:10] + "  ⌄")
        self.account_label.configure(text=name[:24])
        self.acc_uid.configure(text=("UID " + str(acc["user_id"])) if acc.get("user_id") else "")
        self.avatar.delete("all")
        self.avatar.create_oval(0, 0, 36, 36, fill=SIGNED, outline="")
        self.avatar.create_text(18, 18, text=name[0], fill=ACCENT, font=F(13, "bold"))
        self.draw_meter(acc)

        # 提示横幅
        notice = data.get("notice") or ""
        if notice and not data.get("need_setup"):
            self.banner_label.configure(text="⚠  " + notice)
            if not self.banner.winfo_ismapped():
                self.banner.pack(fill="x", pady=(0, 14), before=self.canvas)
        else:
            self.banner.pack_forget()

        # 今日状态卡
        status = data.get("status", {})
        count = sum(status.get(k, {}).get("status") == "success" for k in self.task_rows)
        self.task_count.configure(text=f"{count} / 2")
        self._share_link = status.get("share", {}).get("link", "")
        for key, busy in (("sign", self.sign_busy), ("share", self.share_busy)):
            item = status.get(key, {})
            state = "running" if busy else item.get("status", "none")
            self.apply_card(key, state, item.get("message", ""), item.get("time", ""))

        # 配置区
        sched = data.get("schedule", {})
        self.sch_enabled.set(bool(sched.get("enabled", False)))
        tasks = data.get("tasks") or {}
        self.set_quick(self.sch_enabled.get() and not any(t.get("error") for t in tasks.values()))
        self.plan_times.configure(text="签到   {}      分享   {}".format(
            sched.get("sign_time", "09:00"), sched.get("share_time", "09:20")))
        self.set_time(self.sign_h, self.sign_m, sched.get("sign_time", "09:00"))
        self.set_time(self.share_h, self.share_m, sched.get("share_time", "09:20"))
        self.render_schedule_hint(data.get("tasks", {}))

        push = data.get("push", {})
        self.push_enabled.set(bool(push.get("enabled", False)))
        ptype_label = core.PUSH_TYPES.get(push.get("type", "wecom"), PUSH_ORDER[0])
        self.push_summary.configure(text=(ptype_label if push.get("enabled") else "未启用") + "   ›")
        self.push_type.set(ptype_label)
        self.push_target_var.set(push.get("target", ""))
        self.update_push_hint()

        # 日历
        cal = data.get("calendar", {})
        cal_month = cal.get("month") or self.cal_month
        if not data.get("need_setup") and cal.get("available", True):
            self.cal_cache[cal_month] = cal.get("signed", [])
        if cal_month == self.cal_month:
            self.render_calendar()
        self._initialized = True

    def apply_card(self, kind, status, message, time_text):
        badge, label, button = self.task_rows[kind]
        ok = status == "success"
        failed = status == "failed"
        running = status == "running"
        badge.delete("all")
        badge.create_oval(0, 0, 36, 36, fill=SIGNED if ok else RED_BG if failed else BORDER, outline="")
        mark = "!" if failed else "✓" if ok or kind == "sign" else "↗"
        badge.create_text(18, 18, text=mark, fill=ACCENT if ok else RED if failed else TEXT, font=F(16))
        if kind == "share":
            self.btn_copy_link.pack_forget()
        label.pack_forget()
        button.pack_forget()
        if ok:
            label.configure(text=((time_text[:5]+" ") if time_text else "")+"已完成", fg=MUTED)
            label.pack(side="right", padx=6)
            if kind == "share" and self._share_link:
                self.btn_copy_link.pack(side="right", padx=8)
        else:
            title = "签到" if kind == "sign" else "分享"
            self.set_button_enabled(button, not running, "处理中…" if running else ("重试" if failed else "立即")+title)
            button.pack(side="right")
            if failed:
                label.configure(text=(message or "执行失败")[:12], fg=RED)
                label.pack(side="right", padx=8)

    def set_time(self, h_box, m_box, value):
        try:
            hh, mm = str(value).split(":")[:2]
            h_box.set("{0:02d}".format(int(hh)))
            m_box.set("{0:02d}".format(int(mm)))
        except Exception:
            h_box.set("09")
            m_box.set("00")

    def get_time(self, h_box, m_box):
        return "{0}:{1}".format(h_box.get() or "00", m_box.get() or "00")

    def render_schedule_hint(self, tasks):
        if not tasks:
            self.sch_hint.configure(text="尚未应用定时任务，点击「保存并应用」后生效", fg=FAINT)
            return
        sign = tasks.get("sign", {})
        share = tasks.get("share", {})
        errs = [x for x in (sign.get("error"), share.get("error")) if x]
        if sign.get("registered") and share.get("registered"):
            self.sch_hint.configure(
                text="✔ 计划任务已生效：签到每天 {0} · 分享每天 {1}（后台静默运行，离线后不弹窗）".format(
                    sign.get("time", "--"), share.get("time", "--")),
                fg=GREEN,
            )
        elif errs:
            self.sch_hint.configure(text="✖ 计划任务注册失败：{0}".format(errs[0][:90]), fg=RED)
        else:
            self.sch_hint.configure(text="计划任务未注册（可能已关闭定时），可重新保存应用", fg=AMBER)

    def update_push_hint(self):
        label = self.push_type.get() or PUSH_ORDER[0]
        key = PUSH_LABELS.get(label, "wecom")
        self.push_hint.configure(text=PUSH_HINTS.get(key, ""))

    # ------------------------------------------------------------ 日历绘制
    def change_month(self, delta):
        try:
            y, m = [int(x) for x in self.cal_month.split("-")[:2]]
        except Exception:
            now = datetime.now()
            y, m = now.year, now.month
        m += delta
        if m < 1:
            m, y = 12, y - 1
        if m > 12:
            m, y = 1, y + 1
        cur = datetime.now()
        if (y, m) > (cur.year, cur.month):
            return
        self.cal_month = "{0:04d}-{1:02d}".format(y, m)
        self.render_calendar()
        if self.cal_month not in self.cal_cache:
            self.fetch_calendar(self.cal_month)

    def fetch_calendar(self, month):
        self.cal_hint.configure(text="加载中…", fg=MUTED)

        def worker():
            try:
                session = core.load_session()
                token, err = core.ensure_token(session)
                if not token:
                    raise RuntimeError(err or "登录态不可用")
                signed, err = core.get_calendar(token, month)
                if signed is None:
                    raise RuntimeError(err or "查询失败")
                self.callbacks.put(lambda: self.on_calendar(month, signed))
            except Exception as exc:
                self.callbacks.put(lambda exc=exc: self.on_calendar_error(str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def on_calendar(self, month, signed):
        self.cal_cache[month] = signed
        if month == self.cal_month:
            self.render_calendar()

    def on_calendar_error(self, err):
        self.render_calendar()
        self.cal_hint.configure(text="日历加载失败", fg=RED)

    def render_calendar(self):
        c = self.cal_canvas
        c.delete("all")
        if not self._initialized and not self.cal_month:
            return
        try:
            y, m = [int(x) for x in self.cal_month.split("-")[:2]]
        except Exception:
            now = datetime.now()
            y, m = now.year, now.month
        width = c.winfo_width() if c.winfo_width() > 100 else 800
        signed_set = set(self.cal_cache.get(self.cal_month, []))
        today = date.today()
        cur_month = (today.year, today.month)
        self.month_label.configure(text="{0}年{1}月".format(y, m))
        self.cal_sub.configure(text=f"本月已签 {len(signed_set)} 天" if self.cal_month in self.cal_cache else "暂无记录")
        # 下月按钮状态
        if (y, m) >= cur_month:
            self.btn_next.configure(state="disabled", fg=FAINT)
        else:
            self.btn_next.configure(state="normal", fg=TEXT)
        self.cal_hint.configure(text="")

        pad_x = 6
        col_w = (width - 2 * pad_x) / 7.0
        for i, wd in enumerate(WEEKDAYS):
            c.create_text(pad_x + col_w * i + col_w / 2, 12, text=wd, fill=MUTED, font=F(10))

        first_weekday = date(y, m, 1).weekday()  # 周一=0
        ndays = calmod.monthrange(y, m)[1]
        grid_top = 32
        rows = (first_weekday + ndays + 6) // 7
        row_h = (int(c.cget("height")) - grid_top) / rows
        radius = min(25 if self.page == "签到日历" else 20, row_h / 2 - 3)
        for d in range(1, ndays + 1):
            ds = date(y, m, d)
            idx = first_weekday + d - 1
            row, col = divmod(idx, 7)
            cx = pad_x + col_w * col + col_w / 2
            cy = grid_top + row * row_h + row_h / 2
            key = ds.strftime("%Y-%m-%d")
            is_signed = key in signed_set
            is_today = ds == today
            is_future = ds > today
            coords = (cx-radius, cy-radius, cx+radius, cy+radius)
            color = MUTED
            if is_signed:
                c.create_oval(*coords, fill=ACCENT if is_today else SIGNED, outline="")
                color = ACCENT_DARK if is_today else ACCENT
            elif is_today:
                c.create_oval(*coords, outline=ACCENT, width=2)
                color = TEXT
            elif not is_future and self.overview and not self.overview.get("need_setup") and self.cal_month in self.cal_cache:
                c.create_oval(*coords, outline=MUTED, dash=(3, 3))
                color = TEXT
            c.create_text(cx, cy, text=str(d), fill=color, font=F(13, "bold" if is_signed else "normal"))
        # 今天不在本月时，底部提示
        if (today.year, today.month) != (y, m):
            self.cal_hint.configure(text="今天：{0}-{1:02d}-{2:02d}".format(today.year, today.month, today.day))

    # ------------------------------------------------------------ 交互动作
    def show_toast(self, msg, kind="info"):
        colors = {
            "info": (CARD_2, TEXT, BORDER),
            "success": (GREEN_BG, GREEN, "#1E5A42"),
            "error": (RED_BG, RED, "#6A2E33"),
            "warn": (AMBER_BG, AMBER, "#604617"),
        }
        bg, fg, br = colors.get(kind, colors["info"])
        if self.toast_after:
            try:
                self.root.after_cancel(self.toast_after)
            except Exception:
                pass
        self.toast_label.configure(text=msg, bg=bg, fg=fg, highlightbackground=br)
        self.toast_label.place(relx=0.5, rely=0.965, anchor="s")
        self.toast_label.lift()
        self.toast_after = self.root.after(3800, self.hide_toast)

    def hide_toast(self):
        self.toast_label.place_forget()
        self.toast_after = None

    def on_refresh(self):
        self._refresh_requested = True

        def worker():
            try:
                session = core.load_session()
                if core.session_ready(session):
                    core.refresh_session(session)
                core.clear_overview_cache()
                self.callbacks.put(lambda: self.load_overview(force=True))
            except Exception as exc:
                self.callbacks.put(lambda exc=exc: self.on_overview_error(str(exc)))

        self.set_refreshing(True)
        threading.Thread(target=worker, daemon=True).start()

    def on_action_sign(self):
        if not self.overview or self.overview.get("need_setup"):
            self.open_setup_modal()
            return
        if self.sign_busy:
            return
        self.sign_busy = True
        self.set_button_enabled(self.btn_sign, False, "处理中…")
        self.apply_card("sign", "running", "正在签到，请稍候…", "")

        def worker():
            try:
                res = core.action_sign()
                core.clear_overview_cache()
                self.callbacks.put(lambda: self.on_action_done("sign", res))
            except Exception as exc:
                self.callbacks.put(lambda exc=exc: self.on_action_done("sign", {"ok": False, "message": str(exc)}))

        threading.Thread(target=worker, daemon=True).start()

    def on_action_share(self):
        if not self.overview or self.overview.get("need_setup"):
            self.open_setup_modal()
            return
        if self.share_busy:
            return
        self.share_busy = True
        self.set_button_enabled(self.btn_share, False, "处理中…")
        self.apply_card("share", "running", "正在提交分享任务，请稍候…", "")

        def worker():
            try:
                res = core.action_share()
                core.clear_overview_cache()
                self.callbacks.put(lambda: self.on_action_done("share", res))
            except Exception as exc:
                self.callbacks.put(lambda exc=exc: self.on_action_done("share", {"ok": False, "message": str(exc)}))

        threading.Thread(target=worker, daemon=True).start()

    def on_action_done(self, kind, res):
        if kind == "sign":
            self.sign_busy = False
        else:
            self.share_busy = False
        ok = res.get("ok")
        msg = res.get("message") or ("操作成功" if ok else "操作失败")
        self.show_toast(("{0}：{1}" if ok else "{0}失败：{1}").format("签到" if kind == "sign" else "分享", msg),
                        "success" if ok else "error")
        self.load_overview(force=True)

    def on_copy_link(self):
        link = getattr(self, "_share_link", "")
        if not link:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(link)
        self.root.update()
        self.show_toast("分享链接已复制到剪贴板", "success")

    def on_export_session(self):
        session = core.load_session()
        if not core.session_ready(session):
            self.show_toast("尚未绑定账号，无法导出会话", "warn")
            return
        from tkinter import messagebox
        if not messagebox.askokcancel(
                "导出会话",
                "导出的会话文件包含你的领克登录凭据（明文），可用于登录该账号。\n"
                "请仅保存在本机安全位置，不要分享或上传到网盘/聊天工具。\n\n确定继续导出吗？",
                parent=self.root):
            return
        default_name = "LynkAuto-session-{0}.json".format(datetime.now().strftime("%Y%m%d"))
        path = filedialog.asksaveasfilename(
            parent=self.root, title="导出会话（含敏感凭据）", initialfile=default_name,
            defaultextension=".json", filetypes=[("JSON", "*.json")])
        if not path:
            return
        self.show_toast("正在导出会话…", "info")

        def worker():
            try:
                ok, res = core.export_session(path)
            except Exception as exc:
                ok, res = False, str(exc)
            self.callbacks.put(lambda: self.on_export_done(ok, res))

        threading.Thread(target=worker, daemon=True).start()

    def on_export_done(self, ok, res):
        if ok:
            self.show_toast("会话已导出：{0}".format(os.path.basename(res)), "success")
        else:
            self.show_toast("导出失败：{0}".format(str(res)[:80]), "error")

    def on_save_schedule(self):
        enabled = bool(self.sch_enabled.get())
        sign_time = self.get_time(self.sign_h, self.sign_m)
        share_time = self.get_time(self.share_h, self.share_m)
        self.save_schedule(enabled, sign_time, share_time)

    def save_schedule(self, enabled, sign_time, share_time):
        self.set_button_enabled(self.btn_save_sched, False, "应用中…")

        def worker():
            try:
                cfg = core.apply_schedule_and_save(enabled, sign_time, share_time)
                tasks = cfg.get("tasks", {})
                ok = all(not t["error"] and t["registered"] == enabled for t in tasks.values())
                self.callbacks.put(lambda: self.on_schedule_saved(ok, enabled, sign_time, share_time, tasks))
            except Exception as exc:
                self.callbacks.put(lambda exc=exc: self.on_schedule_saved(False, enabled, sign_time, share_time,
                                                                 {"sign": {"error": str(exc)}}))

        threading.Thread(target=worker, daemon=True).start()

    def on_schedule_saved(self, ok, enabled, sign_time, share_time, tasks):
        self.set_button_enabled(self.btn_save_sched, True, "保存并应用")
        self.render_schedule_hint(tasks)
        if ok:
            self.sch_enabled.set(enabled)
            self.set_quick(enabled)
            self.plan_times.configure(text=f"签到   {sign_time}      分享   {share_time}")
            if self.overview is not None:
                self.overview["schedule"] = dict(enabled=enabled, sign_time=sign_time, share_time=share_time)
                self.overview["tasks"] = tasks
        else:
            self.set_quick(any(t.get("registered") for t in tasks.values()))
        if ok and not enabled:
            self.show_toast("已关闭每日定时任务", "info")
        elif ok:
            self.show_toast("定时任务已生效：签到 {0} · 分享 {1}".format(sign_time, share_time), "success")
        else:
            err = (tasks.get("sign", {}).get("error") or tasks.get("share", {}).get("error") or "未知错误")
            self.show_toast("定时任务注册失败：{0}".format(err[:60]), "error")

    def on_save_push(self):
        label = self.push_type.get() or PUSH_ORDER[0]
        ptype = PUSH_LABELS.get(label, "wecom")
        target = self.push_target_var.get().strip()
        enabled = bool(self.push_enabled.get())
        if enabled and not target:
            self.show_toast("启用推送前请先填写 Webhook 地址 / Key", "warn")
            return
        cfg = core.load_config()
        cfg["push"] = {"enabled": enabled, "type": ptype, "target": target}
        core.save_config(cfg)
        core.clear_overview_cache()
        if self.overview is not None:
            self.overview["push"] = cfg["push"]
        self.push_summary.configure(text=(label if enabled else "未启用") + "   ›")
        self.show_toast("推送配置已保存", "success")

    def on_test_push(self):
        label = self.push_type.get() or PUSH_ORDER[0]
        ptype = PUSH_LABELS.get(label, "wecom")
        target = self.push_target_var.get().strip()
        if not target:
            self.show_toast("请先填写推送地址 / Key", "warn")
            return
        cfg = {"enabled": True, "type": ptype, "target": target}
        acc = (self.overview or {}).get("account", {})
        text = "这是一条来自「领克自动助手」的测试消息。\n当前账号：{0}\n签到状态：{1}\n分享状态：{2}".format(
            acc.get("name") or "领克车主",
            "成功" if ((self.overview or {}).get("status", {}).get("sign", {}).get("status") == "success") else "未完成",
            "成功" if ((self.overview or {}).get("status", {}).get("share", {}).get("status") == "success") else "未完成",
        )
        self.set_button_enabled(self.btn_test_push, False, "发送中…")

        def worker():
            ok, detail = core.send_push(cfg, "领克自动助手 · 测试推送", text)
            self.callbacks.put(lambda: self.on_test_push_done(ok, detail))

        threading.Thread(target=worker, daemon=True).start()

    def on_test_push_done(self, ok, detail):
        self.set_button_enabled(self.btn_test_push, True, "测试推送")
        if ok:
            self.show_toast("测试推送已发送，请查看手机", "success")
        else:
            self.show_toast("推送失败：{0}".format(detail[:70]), "error")

    # ------------------------------------------------------------ 引导 / 切换账号
    def open_setup_switch(self):
        self.open_setup_modal("switch")

    def open_setup_modal(self, mode="setup"):
        if self.setup_modal is not None:
            try:
                self.setup_modal.lift()
                self.setup_modal.focus_force()
            except Exception:
                pass
            return
        is_switch = (mode == "switch")
        top = tk.Toplevel(self.root)
        self.setup_modal = top
        top.title("切换账号" if is_switch else "连接领克账号")
        top.configure(bg=CARD)
        top.resizable(False, False)
        top.transient(self.root)
        if MAC:
            w, h = 520, 600 if not is_switch else 620
        else:
            w, h = 520, 520 if not is_switch else 540
        x = self.root.winfo_rootx() + (self.root.winfo_width() - w) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - h) // 2
        top.geometry("{0}x{1}+{2}+{3}".format(w, h, max(0, x), max(0, y)))
        top.protocol("WM_DELETE_WINDOW", lambda: self.close_setup_modal())
        try:
            top.grab_set()
        except Exception:
            pass

        wrap = tk.Frame(top, bg=CARD)
        wrap.pack(fill="both", expand=True, padx=32, pady=26)

        badge = tk.Label(wrap, image=self.logo, bg=CARD)
        badge.pack(anchor="w")
        tk.Label(wrap, text="切换领克账号" if is_switch else "连接你的领克账号", font=F(18, "bold"), bg=CARD, fg=TEXT,
                 anchor="w").pack(fill="x", pady=(14, 6))
        if MAC:
            desc = ("在 Mac 微信里切换到新的领克小程序账号并登录，然后一键读取即可。定时任务与推送设置会保留。"
                    if is_switch else
                    "无需抓包、无需输入密码。只需在 Mac 微信里打开领克小程序，本工具会只读读取本机微信保存的登录态并自动完成全部配置。")
        else:
            desc = ("在微信 PC 里切换到新的领克小程序账号并登录，然后一键读取即可。定时任务与推送设置会保留。"
                    if is_switch else
                    "无需抓包、无需输入密码。只需在电脑微信里打开领克小程序，本工具会只读读取本机登录态并自动完成全部配置。")
        tk.Label(wrap, text=desc, font=F(10), bg=CARD, fg=MUTED, wraplength=450, justify="left", anchor="w").pack(fill="x")

        steps_box = tk.Frame(wrap, bg="#11161E", highlightthickness=1, highlightbackground=BORDER)
        steps_box.pack(fill="x", pady=(16, 0))
        steps = [
            "打开微信 PC，进入「领克」小程序并登录要绑定的账号",
            "停留在小程序「我的」页面，保持微信窗口打开",
            "点击下方按钮，等待约 30~60 秒自动读取并校验",
        ]
        if MAC:
            steps = [
                "打开 Mac 微信，进入「领克」小程序并登录要绑定的账号",
                "停留在小程序「我的」页面，保持微信窗口打开",
                "点击下方按钮，自动读取本机微信登录态并校验",
            ]
        for i, s in enumerate(steps, 1):
            row = tk.Frame(steps_box, bg="#11161E")
            row.pack(fill="x", padx=14, pady=7)
            tk.Label(row, text=str(i), font=F(9, "bold"), bg=ACCENT, fg=ACCENT_DARK, width=2).pack(side="left")
            tk.Label(row, text=s, font=F(10), bg="#11161E", fg=TEXT, anchor="w", justify="left",
                     wraplength=390).pack(side="left", padx=(10, 0))

        self.setup_status_var = tk.StringVar(value="准备就绪，点击下方按钮开始")
        self.setup_status = tk.Label(wrap, textvariable=self.setup_status_var, font=F(10), bg=CARD, fg=MUTED,
                                     anchor="w", justify="left", wraplength=450)
        self.setup_status.pack(fill="x", pady=(14, 0))

        self.btn_setup_go = self.make_button(wrap, "一键读取凭据", lambda: self.start_setup_flow(top), kind="primary")
        self.btn_setup_go.pack(fill="x", pady=(14, 0), ipady=6)
        self.btn_fda = self.make_button(wrap, "打开系统设置授权", self.open_fda_settings, kind="ghost", small=True)

        foot = tk.Frame(wrap, bg=CARD)
        foot.pack(fill="x", pady=(10, 0))
        tk.Label(foot, text="请妥善保管会话文件，不要分享给他人", font=F(8), bg=CARD, fg=FAINT).pack(side="left")
        skip = tk.Label(foot, text="稍后再说", font=F(9), bg=CARD, fg=MUTED, cursor="hand2")
        skip.pack(side="right")
        skip.bind("<Button-1>", lambda e: self.close_setup_modal())
        if MAC:
            manual = tk.Label(foot, text="手动导入会话文件", font=F(9), bg=CARD, fg=MUTED, cursor="hand2")
            manual.pack(side="right", padx=(0, 14))
            manual.bind("<Button-1>", lambda e: self.start_manual_import(top))

    def close_setup_modal(self):
        if self.setup_modal is not None:
            try:
                self.setup_modal.grab_release()
            except Exception:
                pass
            try:
                self.setup_modal.destroy()
            except Exception:
                pass
            self.setup_modal = None

    def _apply_default_schedule(self):
        # 首次绑定后自动应用默认定时任务（仅当定时已启用且尚未注册）
        try:
            cfg = core.load_config()
            sch = cfg.get("schedule", {})
            tasks = cfg.get("tasks", {})
            if sch.get("enabled", True) and not (tasks.get("sign", {}).get("registered") and tasks.get("share", {}).get("registered")):
                core.apply_schedule_and_save(True, sch.get("sign_time", "09:00"), sch.get("share_time", "09:20"))
        except Exception:
            pass

    def start_setup_flow(self, top):
        if self.btn_fda.winfo_ismapped():
            self.btn_fda.pack_forget()
        self.setup_status.configure(fg=MUTED)
        self.set_button_enabled(self.btn_setup_go, False, "正在连接…")
        self.setup_status_var.set("正在读取微信登录态…" if MAC else "正在定位微信小程序进程…")

        def progress(msg):
            try:
                self.callbacks.put(lambda: self.setup_status_var.set(msg) if self.setup_modal is top else None)
            except Exception:
                pass

        def worker():
            try:
                ok, res = core.setup_from_memory(progress=progress)
            except Exception as exc:
                ok, res = False, str(exc)
            if not ok:
                self.callbacks.put(lambda: self.on_setup_failed(top, res))
                return
            self._apply_default_schedule()
            self.callbacks.put(lambda: self.on_setup_success(top, res))

        threading.Thread(target=worker, daemon=True).start()

    def start_manual_import(self, top):
        path = filedialog.askopenfilename(parent=top, title="选择账号会话",
                                          filetypes=[("JSON", "*.json")])
        if not path:
            return
        if self.btn_fda.winfo_ismapped():
            self.btn_fda.pack_forget()
        self.setup_status.configure(fg=MUTED)
        self.set_button_enabled(self.btn_setup_go, False, "正在验证…")
        self.setup_status_var.set("正在验证会话文件…")

        def worker():
            try:
                ok, res = core.import_session(path)
            except Exception as exc:
                ok, res = False, str(exc)
            if not ok:
                self.callbacks.put(lambda: self.on_setup_failed(top, res))
                return
            self._apply_default_schedule()
            self.callbacks.put(lambda: self.on_setup_success(top, res))

        threading.Thread(target=worker, daemon=True).start()

    def open_fda_settings(self):
        import subprocess
        urls = (
            "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles",
            "x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?Privacy_AllFiles",
        )
        opened = False
        for url in urls:
            try:
                res = subprocess.run(["/usr/bin/open", url], capture_output=True, text=True, timeout=10)
                if res.returncode == 0:
                    opened = True
                    break
            except Exception:
                continue
        if opened:
            self.setup_status_var.set("已打开系统设置：在「隐私与安全性 → 完全磁盘访问权限」点「+」添加 LynkAuto（或把应用拖入列表）并打开开关，然后退出并重新打开本应用。")
            self.setup_status.configure(fg=MUTED)
        else:
            self.setup_status_var.set("无法自动打开系统设置，请手动前往：系统设置 → 隐私与安全性 → 完全磁盘访问权限。")
            self.setup_status.configure(fg=AMBER)

    def on_setup_failed(self, top, msg):
        if self.setup_modal is not top:
            return
        text = str(msg)
        if "完全磁盘访问权限" in text:
            self.set_button_enabled(self.btn_setup_go, True, "我已授权，重新读取")
            self.setup_status_var.set("✖ " + text)
            self.setup_status.configure(fg=AMBER)
            if not self.btn_fda.winfo_ismapped():
                self.btn_fda.pack(fill="x", pady=(8, 0), after=self.btn_setup_go, ipady=2)
        else:
            self.set_button_enabled(self.btn_setup_go, True, "重新读取")
            self.setup_status_var.set("✖ " + text)
            self.setup_status.configure(fg=RED)
            if self.btn_fda.winfo_ismapped():
                self.btn_fda.pack_forget()

    def on_setup_success(self, top, res):
        self.close_setup_modal()
        self.cal_cache = {}
        self.cal_month = datetime.now().strftime("%Y-%m")
        core.clear_overview_cache()
        name = res.get("name") if isinstance(res, dict) else ""
        self.show_toast("已连接账号：{0}".format(name or "领克车主"), "success")
        self.load_overview(force=True)


def main():
    root = tk.Tk()
    try:
        ico = core.resource_path(os.path.join("assets", "app.ico"))
        if os.path.isfile(ico):
            root.iconbitmap(ico)
    except Exception:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
