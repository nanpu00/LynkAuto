"""窗口布局与通用控件工厂"""

import tkinter as tk
from tkinter import ttk
from lynkauto import core

from lynkauto.ui.theme import (
    ACCENT, ACCENT_DARK, ACCENT_HOVER, BG, BORDER, CARD, CARD_2, F, FAINT, MAC, MUTED,
    SIDEBAR, TEXT,
)
from lynkauto.ui.widgets import FlatButton, rounded


class LayoutMixin:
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
