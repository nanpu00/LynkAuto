"""窗口布局与通用控件工厂"""

import tkinter as tk
from tkinter import ttk
from lynkauto import core

from lynkauto.ui import theme
from lynkauto.ui.theme import F, MAC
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
            fieldbackground=theme.CARD_2,
            background=theme.CARD_2,
            foreground=theme.TEXT,
            arrowcolor=theme.TEXT,
            bordercolor=theme.BORDER,
            lightcolor=theme.CARD_2,
            darkcolor=theme.CARD_2,
            selectbackground=theme.CARD_2,
            selectforeground=theme.TEXT,
            padding=5,
            arrowsize=13,
            relief="flat",
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", theme.CARD_2), ("disabled", theme.CARD)],
            foreground=[("readonly", theme.TEXT), ("disabled", theme.FAINT)],
            background=[("active", theme.CARD_2), ("readonly", theme.CARD_2)],
            arrowcolor=[("disabled", theme.FAINT), ("!disabled", theme.TEXT)],
            bordercolor=[("focus", theme.ACCENT), ("!focus", theme.BORDER)],
        )
        self.root.option_add("*TCombobox*Listbox.background", theme.CARD_2)
        self.root.option_add("*TCombobox*Listbox.foreground", theme.TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", theme.ACCENT)
        self.root.option_add("*TCombobox*Listbox.selectForeground", theme.ACCENT_DARK)
        self.root.option_add("*TCombobox*Listbox.font", F(11))

    # ------------------------------------------------------------ 通用控件
    def make_button(self, parent, text, command, kind="primary", small=False, width=None):
        pad_y = 7 if small else 11
        pad_x = 10 if small else 16
        size = 11 if small else 12
        if kind == "primary":
            bg, fg, hover = theme.ACCENT, theme.ACCENT_DARK, theme.ACCENT_HOVER
            dis_bg, dis_fg = theme.DIS_BG, theme.DIS_FG
        elif kind == "ghost":
            bg, fg, hover = theme.CARD_2, theme.TEXT, theme.HOVER
            dis_bg, dis_fg = theme.CARD, theme.FAINT
        else:  # dark
            bg, fg, hover = theme.SIDEBAR, theme.TEXT, theme.DARK_HOVER
            dis_bg, dis_fg = theme.CARD, theme.FAINT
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
        card = tk.Canvas(parent, bg=theme.BG, highlightthickness=0, bd=0, **kw)
        card.bind("<Configure>", lambda e: rounded(card, e.width, e.height, theme.CARD, 20))
        return card

    def make_entry(self, parent, textvariable=None, width=None, show=None):
        e = tk.Entry(
            parent, textvariable=textvariable, font=F(11), bg=theme.ENTRY, fg=theme.TEXT,
            insertbackground=theme.TEXT, relief="flat", highlightthickness=1,
            highlightbackground=theme.BORDER, highlightcolor=theme.ACCENT, width=width or 24,
        )
        if show:
            e.configure(show=show)
        return e

    # ------------------------------------------------------------ 布局
    def build_layout(self):
        self.logo = tk.PhotoImage(file=core.resource_path("assets/logo.png"))
        self.dusk = tk.PhotoImage(file=core.resource_path("assets/dusk.png"))
        self.outer = outer = tk.Frame(self.root, bg=theme.BG)
        outer.pack(fill="both", expand=True, padx=30, pady=(12, 16))
        self.build_header(outer)
        self.build_banner(outer)
        self.canvas = tk.Canvas(outer, bg=theme.BG, bd=0, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.main = tk.Frame(self.canvas, bg=theme.BG)
        win = self.canvas.create_window((0, 0), window=self.main, anchor="nw")
        self.main.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(win, width=e.width))
        if not hasattr(self, "home"):
            self.bind_navigation()

        self.home = tk.Frame(self.main, bg=theme.BG)
        self.left = tk.Frame(self.home, bg=theme.BG, width=466)
        self.right = tk.Frame(self.home, bg=theme.BG)
        self.build_meter(self.left)
        self.build_status_row(self.left)
        self.build_calendar(self.right)
        self.build_summary(self.right)
        self.settings = tk.Frame(self.main, bg=theme.BG)
        self.build_appearance(self.settings)
        account = self.make_card(self.settings)
        account.pack(fill="x", pady=(0, 12))
        row = tk.Frame(account, bg=theme.CARD)
        row.pack(fill="x", padx=24, pady=24)
        self.account_label = tk.Label(row, text="我的账号", font=F(14, "bold"), bg=theme.CARD, fg=theme.TEXT)
        self.account_label.pack(side="left")
        self.acc_uid = tk.Label(row, font=F(10), bg=theme.CARD, fg=theme.MUTED)
        self.acc_uid.pack(side="left", padx=14)
        self.make_button(row, "切换账号", self.open_setup_switch).pack(side="right")
        self.make_button(row, "导出会话", self.on_export_session, "ghost").pack(side="right", padx=14)
        self.build_schedule(self.settings)
        self.build_push(self.settings)
        self.toast_label = tk.Label(self.root, font=F(11), bg=theme.CARD_2, fg=theme.TEXT,
                                    padx=18, pady=9, highlightthickness=1, highlightbackground=theme.BORDER)
        self.show_page("今日概览")

    def on_mousewheel(self, event):
        if self.main.winfo_height() > self.canvas.winfo_height() and not self.setup_modal:
            self.canvas.yview_scroll(-event.delta if MAC else int(-event.delta / 120), "units")

    def show_page(self, name):
        self.page = name
        for key, item in self.tabs.items():
            item.configure(fg=theme.ACCENT if name == key else theme.MUTED)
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

    def bind_navigation(self):
        self.root.bind_all("<MouseWheel>", self.on_mousewheel)
        key = "Command" if MAC else "Control"
        for i, page in enumerate(("今日概览", "签到日历", "设置"), 1):
            self.root.bind(f"<{key}-{i}>", lambda e, name=page: self.show_page(name))
