#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LynkAuto 桌面界面（tkinter，深色主题）。"""

import calendar as calmod
import os
import sys
import threading
import queue
import tkinter as tk
from datetime import date, datetime
from tkinter import ttk, filedialog

import lynk_auto as core

# ---------------------------------------------------------------- 主题
BG = "#0E1116"
SIDEBAR = "#131720"
CARD = "#161C25"
CARD_2 = "#1B2230"
BORDER = "#242C3A"
TEXT = "#E8EEF7"
MUTED = "#8B96A8"
FAINT = "#5B6677"
ACCENT = "#C8F560"
ACCENT_DARK = "#101408"
ACCENT_HOVER = "#B4E04A"
GREEN = "#3DDC97"
GREEN_BG = "#123326"
RED = "#FF7A7A"
RED_BG = "#3A1B1E"
AMBER = "#FFB454"
AMBER_BG = "#3A2B12"
TODAY_RED = "#FF4D4F"
GRAY_BG = "#232A36"

MAC = sys.platform == "darwin"
FONT = "PingFang SC" if MAC else "Microsoft YaHei UI"


def F(size, weight="normal"):
    return (FONT, size + 2 if MAC else size, weight)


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
STATUS_STYLE = {
    "success": ("成功", GREEN, GREEN_BG),
    "none": ("未执行", "#A9B4C4", GRAY_BG),
    "failed": ("失败", RED, RED_BG),
    "running": ("执行中", AMBER, AMBER_BG),
}
WEEKDAYS = ["一", "二", "三", "四", "五", "六", "日"]


class FlatButton(tk.Frame):
    """自绘扁平按钮。

    Tk 9 在 macOS 上改用原生外观渲染 tk.Button，会忽略 bg，导致深色主题下按钮变白。
    这里用 Frame + Label 实现，保留 configure(text/state/bg/fg/cursor) 接口。
    """

    def __init__(self, parent, text, command, font, bg, fg, hover, dis_bg, dis_fg,
                 padx=0, pady=0, width=None, cursor="hand2"):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, takefocus=0)
        self._command = command
        self._enabled = True
        self._hovered = False
        self._pressed = False
        self._normal_bg, self._normal_fg = bg, fg
        self._hover = hover
        self._dis_bg, self._dis_fg = dis_bg, dis_fg
        self._cursor = cursor
        self.label = tk.Label(
            self, text=text, font=font, bg=bg, fg=fg, padx=padx, pady=pady,
            bd=0, highlightthickness=0, cursor=cursor,
        )
        self.label.pack(fill="both", expand=True)
        if width:
            self.label.configure(width=width)
        for widget in (self, self.label):
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)
            widget.bind("<ButtonPress-1>", self._on_press)
            widget.bind("<ButtonRelease-1>", self._on_release)

    def _paint(self):
        if self._enabled:
            bg = self._hover if (self._hovered or self._pressed) else self._normal_bg
            fg, cur = self._normal_fg, self._cursor
        else:
            bg, fg, cur = self._dis_bg, self._dis_fg, "arrow"
        tk.Frame.configure(self, bg=bg)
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
            tk.Frame.configure(self, **kw)

    config = configure

    def __getitem__(self, key):
        if key == "state":
            return "normal" if self._enabled else "disabled"
        return super().__getitem__(key)


class CheckToggle(tk.Frame):
    """深色主题复选框（原生 tk.Checkbutton 在 Tk 9 macOS 上会渲染成浅色方块）。"""

    def __init__(self, parent, text, variable, font, bg, fg):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, takefocus=0)
        self.variable = variable
        self._bg, self._fg = bg, fg
        self.canvas = tk.Canvas(self, width=18, height=18, bg=bg, highlightthickness=0, cursor="hand2")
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
        if bool(self.variable.get()):
            c.create_rectangle(1, 1, 17, 17, fill=ACCENT, outline=ACCENT)
            c.create_line(4, 9, 8, 13, 14, 5, fill=ACCENT_DARK, width=2)
        else:
            c.create_rectangle(1, 1, 17, 17, fill="#0E141C", outline="#3A4456")


class App:
    def __init__(self, root):
        self.root = root
        root.title("领克自动助手")
        root.minsize(1080, 760)
        root.configure(bg=BG)
        self.center_window(1200, 820)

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
        pad_y = 5 if small else 8
        pad_x = 10 if small else 16
        size = 10 if small else 11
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
        return tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=BORDER, **kw)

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
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True)

        # 左侧主区（可滚动）
        self.main_holder = tk.Frame(outer, bg=BG)
        self.main_holder.pack(side="left", fill="both", expand=True)

        self.canvas = tk.Canvas(self.main_holder, bg=BG, highlightthickness=0, bd=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.main = tk.Frame(self.canvas, bg=BG)
        self.canvas_win = self.canvas.create_window((0, 0), window=self.main, anchor="nw")
        self.main.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.canvas_win, width=e.width))
        self.root.bind_all("<MouseWheel>", self.on_mousewheel)

        pad = tk.Frame(self.main, bg=BG)
        pad.pack(fill="both", expand=True, padx=26, pady=(12, 8))

        self.build_header(pad)
        self.build_banner(pad)
        self.build_status_row(pad)
        self.build_calendar(pad)
        self.build_schedule(pad)
        self.build_push(pad)

        # 右侧账号栏
        self.build_sidebar(outer)

        # 浮层 toast
        self.toast_label = tk.Label(self.root, text="", font=F(11), bg=CARD_2, fg=TEXT,
                                    padx=18, pady=9, highlightthickness=1, highlightbackground=BORDER)

    def on_mousewheel(self, event):
        try:
            widget = self.root.winfo_containing(event.x_root, event.y_root)
            if widget is not None and str(widget).startswith(str(self.main)):
                self.canvas.yview_scroll(-event.delta if MAC else int(-event.delta / 120), "units")
        except Exception:
            pass

    def build_header(self, parent):
        row = tk.Frame(parent, bg=BG)
        row.pack(fill="x", pady=(0, 8))

        logo = tk.Label(row, text="L", font=F(16, "bold"), bg=ACCENT, fg=ACCENT_DARK, width=2, height=1)
        logo.pack(side="left", ipady=2)
        title_box = tk.Frame(row, bg=BG)
        title_box.pack(side="left", padx=(12, 0))
        tk.Label(title_box, text="领克自动助手", font=F(17, "bold"), bg=BG, fg=TEXT).pack(anchor="w")
        tk.Label(title_box, text="自动签到 · 分享热爱 · 每日能量体", font=F(9), bg=BG, fg=MUTED).pack(anchor="w")

        right = tk.Frame(row, bg=BG)
        right.pack(side="right")
        self.today_label = tk.Label(right, text="", font=F(10), bg=BG, fg=MUTED)
        self.today_label.pack(side="left", padx=(0, 12))
        self.btn_refresh = self.make_button(right, "↻  刷新", self.on_refresh, kind="ghost", small=True)
        self.btn_refresh.pack(side="left")

    def build_banner(self, parent):
        self.banner = tk.Frame(parent, bg=AMBER_BG, highlightthickness=1, highlightbackground="#5A4218")
        self.banner_label = tk.Label(self.banner, text="", font=F(10), bg=AMBER_BG, fg=AMBER, anchor="w", justify="left")
        self.banner_label.pack(side="left", padx=12, pady=8, fill="x", expand=True)
        self.banner_btn = self.make_button(self.banner, "重新绑定账号", self.open_setup_switch, kind="primary", small=True)
        self.banner_btn.pack(side="right", padx=8, pady=5)
        self.banner.pack_forget()

    def build_status_row(self, parent):
        row = tk.Frame(parent, bg=BG)
        self.status_row = row
        row.pack(fill="x", pady=(0, 10))
        row.grid_columnconfigure(0, weight=1, uniform="st")
        row.grid_columnconfigure(1, weight=1, uniform="st")

        # ---- 签到状态卡 ----
        c1 = self.make_card(row)
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        inner1 = tk.Frame(c1, bg=CARD)
        inner1.pack(fill="both", expand=True, padx=18, pady=14)
        icon1 = tk.Canvas(inner1, width=44, height=44, bg=CARD, highlightthickness=0)
        icon1.pack(side="left")
        icon1.create_oval(2, 2, 42, 42, fill="#1F2A1A", outline="")
        icon1.create_text(22, 21, text="✓", fill=ACCENT, font=F(15, "bold"))
        box1 = tk.Frame(inner1, bg=CARD)
        box1.pack(side="left", padx=(12, 0), fill="x", expand=True)
        head1 = tk.Frame(box1, bg=CARD)
        head1.pack(anchor="w")
        tk.Label(head1, text="今日签到", font=F(11), bg=CARD, fg=MUTED).pack(side="left")
        self.sign_badge = tk.Label(head1, text="未执行", font=F(9, "bold"), padx=9, pady=1)
        self.sign_badge.pack(side="left", padx=(8, 0))
        self.sign_msg = tk.Label(box1, text="", font=F(10), bg=CARD, fg=TEXT, anchor="w", justify="left")
        self.sign_msg.pack(anchor="w", pady=(5, 0))
        self.sign_time = tk.Label(box1, text="", font=F(9), bg=CARD, fg=FAINT, anchor="w")
        self.sign_time.pack(anchor="w", pady=(1, 0))
        self.btn_sign = self.make_button(inner1, "补操作", self.on_action_sign, kind="primary")
        self.btn_sign.pack(side="right", padx=(10, 0))

        # ---- 分享状态卡 ----
        c2 = self.make_card(row)
        c2.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        inner2 = tk.Frame(c2, bg=CARD)
        inner2.pack(fill="both", expand=True, padx=18, pady=14)
        icon2 = tk.Canvas(inner2, width=44, height=44, bg=CARD, highlightthickness=0)
        icon2.pack(side="left")
        icon2.create_oval(2, 2, 42, 42, fill="#182A33", outline="")
        icon2.create_text(22, 21, text="↗", fill="#5BD3FF", font=F(16, "bold"))
        box2 = tk.Frame(inner2, bg=CARD)
        box2.pack(side="left", padx=(12, 0), fill="x", expand=True)
        head2 = tk.Frame(box2, bg=CARD)
        head2.pack(anchor="w")
        tk.Label(head2, text="今日分享", font=F(11), bg=CARD, fg=MUTED).pack(side="left")
        self.share_badge = tk.Label(head2, text="未执行", font=F(9, "bold"), padx=9, pady=1)
        self.share_badge.pack(side="left", padx=(8, 0))
        self.share_msg = tk.Label(box2, text="", font=F(10), bg=CARD, fg=TEXT, anchor="w", justify="left")
        self.share_msg.pack(anchor="w", pady=(5, 0))
        self.share_time = tk.Label(box2, text="", font=F(9), bg=CARD, fg=FAINT, anchor="w")
        self.share_time.pack(anchor="w", pady=(1, 0))
        btns2 = tk.Frame(inner2, bg=CARD)
        btns2.pack(side="right", padx=(10, 0))
        self.btn_share = self.make_button(btns2, "补操作", self.on_action_share, kind="primary")
        self.btn_share.pack(side="right")
        self.btn_copy_link = self.make_button(btns2, "复制链接", self.on_copy_link, kind="ghost", small=True)
        self.btn_copy_link.pack(side="right", padx=(0, 6))
        self.btn_copy_link.pack_forget()

    def build_calendar(self, parent):
        card = self.make_card(parent)
        card.pack(fill="x", pady=(0, 10))
        wrap = tk.Frame(card, bg=CARD)
        wrap.pack(fill="both", expand=True, padx=20, pady=(10, 7))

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

        self.cal_canvas = tk.Canvas(wrap, bg=CARD, highlightthickness=0, height=216)
        self.cal_canvas.pack(fill="x", pady=(2, 0))
        self.cal_canvas.bind("<Configure>", lambda e: self.render_calendar())

        legend = tk.Frame(wrap, bg=CARD)
        legend.pack(fill="x", pady=(2, 0))
        self._legend_item(legend, ACCENT, "已签到", filled=True)
        self._legend_item(legend, TODAY_RED, "今天", filled=False)
        self._legend_item(legend, "#6B7688", "未签到", filled=False)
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
            c.create_oval(2, 2, 12, 12, fill="", outline=color, width=2)
        tk.Label(box, text=text, font=F(9), bg=CARD, fg=MUTED).pack(side="left", padx=(5, 0))

    def build_schedule(self, parent):
        card = self.make_card(parent)
        card.pack(fill="x", pady=(0, 10))
        wrap = tk.Frame(card, bg=CARD)
        wrap.pack(fill="x", padx=20, pady=(10, 8))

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
        wrap.pack(fill="x", padx=20, pady=(11, 9))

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

    def build_sidebar(self, parent):
        side = tk.Frame(parent, bg=SIDEBAR, width=272, highlightthickness=1, highlightbackground=BORDER)
        side.pack(side="right", fill="y")
        side.pack_propagate(False)

        wrap = tk.Frame(side, bg=SIDEBAR)
        wrap.pack(fill="both", expand=True, padx=22, pady=24)

        tk.Label(wrap, text="当前账号", font=F(9), bg=SIDEBAR, fg=MUTED, anchor="w").pack(fill="x")
        self.avatar = tk.Canvas(wrap, width=64, height=64, bg=SIDEBAR, highlightthickness=0)
        self.avatar.pack(anchor="w", pady=(12, 10))
        self._draw_avatar("领")
        self.acc_name = tk.Label(wrap, text="未绑定", font=F(16, "bold"), bg=SIDEBAR, fg=TEXT,
                                 anchor="w", justify="left", wraplength=224)
        self.acc_name.pack(fill="x")
        self.acc_uid = tk.Label(wrap, text="", font=F(9), bg=SIDEBAR, fg=FAINT, anchor="w")
        self.acc_uid.pack(fill="x", pady=(4, 0))
        tk.Frame(wrap, bg=BORDER, height=1).pack(fill="x", pady=(16, 6))

        self.stat_streak = self._stat_block(wrap, "连续签到", "天")
        self.stat_points = self._stat_block(wrap, "积分", "")
        self.stat_energy = self._stat_block(wrap, "能量体", "")

        self.btn_switch = self.make_button(wrap, "⇄  切换账号", self.open_setup_switch, kind="ghost")
        self.btn_switch.pack(fill="x", pady=(22, 0), ipady=4)
        self.btn_export = self.make_button(wrap, "⇩  导出会话", self.on_export_session, kind="ghost")
        self.btn_export.pack(fill="x", pady=(8, 0), ipady=4)
        tk.Label(wrap, text="本地运行 · 凭据仅保存在本机", font=F(8),
                 bg=SIDEBAR, fg=FAINT, justify="center").pack(side="bottom", pady=(12, 0))

    def _draw_avatar(self, ch):
        c = self.avatar
        c.delete("all")
        c.create_oval(2, 2, 62, 62, fill="#243118", outline=ACCENT, width=2)
        c.create_text(32, 31, text=ch or "领", fill=ACCENT, font=F(20, "bold"))

    def _stat_block(self, parent, label, unit):
        box = tk.Frame(parent, bg=SIDEBAR)
        box.pack(fill="x", pady=8)
        top = tk.Frame(box, bg=SIDEBAR)
        top.pack(fill="x")
        tk.Label(top, text=label, font=F(10), bg=SIDEBAR, fg=MUTED).pack(side="left", pady=(6, 0))
        right = tk.Frame(top, bg=SIDEBAR)
        right.pack(side="right")
        val = tk.Label(right, text="--", font=F(20, "bold"), bg=SIDEBAR, fg=TEXT)
        val.pack(side="left")
        if unit:
            tk.Label(right, text=unit, font=F(9), bg=SIDEBAR, fg=MUTED).pack(side="left", padx=(4, 0), pady=(10, 0))
        tk.Frame(box, bg=BORDER, height=1).pack(fill="x", pady=(7, 0))
        return val

    # ------------------------------------------------------------ 数据加载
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
        self.set_refreshing(False)
        self.show_toast("加载失败：{0}".format(err), "error")

    def on_overview(self, data):
        self.set_refreshing(False)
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
        self.acc_name.configure(text=name)
        self._draw_avatar(name[0] if name and name != "未绑定" else "领")
        uid = acc.get("user_id") or ""
        self.acc_uid.configure(text=("UID " + uid) if uid else "")
        self.stat_streak.configure(text=str(acc.get("streak", 0)))
        self.stat_points.configure(text=str(acc.get("points", "--")))
        self.stat_energy.configure(text=str(acc.get("energy", "--")))

        today = datetime.now()
        wd = "一二三四五六日"[today.weekday()]
        self.today_label.configure(text="{0}年{1}月{2}日 周{3}".format(today.year, today.month, today.day, wd))

        # 提示横幅
        notice = data.get("notice") or ""
        if notice and not data.get("need_setup"):
            self.banner_label.configure(text="⚠  " + notice)
            if not self.banner.winfo_ismapped():
                self.banner.pack(fill="x", pady=(0, 14), before=self.status_row)
        else:
            self.banner.pack_forget()

        # 今日状态卡
        status = data.get("status", {})
        sign = status.get("sign", {})
        share = status.get("share", {})
        if self.sign_busy:
            self.apply_card("sign", "running", "正在签到，请稍候…", "")
            self.set_button_enabled(self.btn_sign, False, "处理中…")
        else:
            self.apply_card("sign", sign.get("status", "none"), sign.get("message", ""), sign.get("time", ""))
            succ = sign.get("status") == "success"
            self.set_button_enabled(self.btn_sign, not succ, "已完成" if succ else "补操作")
        if self.share_busy:
            self.apply_card("share", "running", "正在提交分享任务，请稍候…", "")
            self.set_button_enabled(self.btn_share, False, "处理中…")
        else:
            self.apply_card("share", share.get("status", "none"), share.get("message", ""), share.get("time", ""))
            succ = share.get("status") == "success"
            self.set_button_enabled(self.btn_share, not succ, "已完成" if succ else "补操作")
            link = share.get("link") or ""
            self._share_link = link
            if succ and link:
                if not self.btn_copy_link.winfo_ismapped():
                    self.btn_copy_link.pack(side="right", padx=(0, 6), before=self.btn_share)
            else:
                if self.btn_copy_link.winfo_ismapped():
                    self.btn_copy_link.pack_forget()

        # 配置区
        sched = data.get("schedule", {})
        self.sch_enabled.set(bool(sched.get("enabled", True)))
        self.set_time(self.sign_h, self.sign_m, sched.get("sign_time", "09:00"))
        self.set_time(self.share_h, self.share_m, sched.get("share_time", "09:20"))
        self.render_schedule_hint(data.get("tasks", {}))

        push = data.get("push", {})
        self.push_enabled.set(bool(push.get("enabled", False)))
        ptype_label = core.PUSH_TYPES.get(push.get("type", "wecom"), PUSH_ORDER[0])
        self.push_type.set(ptype_label)
        self.push_target_var.set(push.get("target", ""))
        self.update_push_hint()

        # 日历
        cal = data.get("calendar", {})
        cal_month = cal.get("month") or self.cal_month
        self.cal_cache[cal_month] = cal.get("signed", [])
        if cal_month == self.cal_month:
            self.render_calendar()
        self._initialized = True

    def apply_card(self, kind, status, message, time_text):
        label, fg, bg = STATUS_STYLE.get(status, STATUS_STYLE["none"])
        badge = self.sign_badge if kind == "sign" else self.share_badge
        msg_lbl = self.sign_msg if kind == "sign" else self.share_msg
        time_lbl = self.sign_time if kind == "sign" else self.share_time
        badge.configure(text=label, fg=fg, bg=bg)
        if message:
            text = message
        elif status == "success":
            text = "今日已完成"
        elif status == "failed":
            text = "执行失败，可点击右侧按钮重试"
        else:
            text = "今日尚未执行，可点击右侧「补操作」立即完成"
        if len(text) > 30:
            text = text[:29] + "…"
        msg_lbl.configure(text=text)
        time_lbl.configure(text=("最近执行 " + time_text) if time_text else "")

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
        if self.cal_month in self.cal_cache:
            self.render_calendar()
        else:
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
        self.cal_hint.configure(text="日历加载失败", fg=RED)
        self.render_calendar()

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
        self.cal_sub.configure(text="本月已签到 {0} 天".format(len(signed_set)))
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
        grid_top = 24
        row_h = 31
        radius = 12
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
            if is_signed and is_today:
                # 今天已签到：绿色实心 + 外圈红色圆环
                c.create_oval(cx - radius - 2, cy - radius - 2, cx + radius + 2, cy + radius + 2,
                              fill="", outline=TODAY_RED, width=2)
                c.create_oval(cx - radius + 3, cy - radius + 3, cx + radius - 3, cy + radius - 3, fill=ACCENT, outline="")
                c.create_text(cx, cy, text=str(d), fill=ACCENT_DARK, font=F(10, "bold"))
            elif is_today:
                # 今天未签到：红色圆圈
                c.create_oval(cx - radius, cy - radius, cx + radius, cy + radius, fill="#241417", outline=TODAY_RED, width=2)
                c.create_text(cx, cy, text=str(d), fill="#FF7A7A", font=F(10, "bold"))
            elif is_signed:
                c.create_oval(cx - radius, cy - radius, cx + radius, cy + radius, fill=ACCENT, outline="")
                c.create_text(cx, cy, text=str(d), fill=ACCENT_DARK, font=F(10, "bold"))
                c.create_text(cx + radius - 3, cy + radius - 5, text="✓", fill=ACCENT_DARK, font=F(8, "bold"))
            else:
                fill = "#59647A" if is_future else TEXT
                c.create_text(cx, cy, text=str(d), fill=fill, font=F(11))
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
        def worker():
            try:
                session = core.load_session()
                if core.session_ready(session):
                    core.refresh_session(session)
                core.clear_overview_cache()
                self.callbacks.put(lambda: self.load_overview(force=True))
                self.callbacks.put(lambda: self.show_toast("已刷新账号状态", "success"))
            except Exception as exc:
                self.callbacks.put(lambda exc=exc: self.show_toast("刷新失败：{0}".format(exc), "error"))

        self.set_refreshing(True)
        threading.Thread(target=worker, daemon=True).start()

    def on_action_sign(self):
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
        if ok and not enabled:
            self.show_toast("已关闭每日定时任务", "info")
        elif ok:
            self.show_toast("定时任务已生效：签到 {0} · 分享 {1}".format(sign_time, share_time), "success")
        else:
            err = (tasks.get("sign", {}).get("error") or tasks.get("share", {}).get("error") or "未知错误")
            self.show_toast("定时任务注册失败：{0}".format(err[:60]), "error")
        self.load_overview(force=False)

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
        if self.overview is not None:
            self.overview["push"] = cfg["push"]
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

        badge = tk.Label(wrap, text="⇄" if is_switch else "L", font=F(18, "bold"), bg="#243118", fg=ACCENT, width=3, height=1)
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
