"""签到日历与月份导航"""

import calendar as calmod
import threading
import tkinter as tk
from datetime import date, datetime
from lynkauto import core

from lynkauto.ui import theme
from lynkauto.ui.theme import F, WEEKDAYS


class CalendarMixin:
    def build_calendar(self, parent):
        card = self.make_card(parent)
        card.pack(fill="x")
        wrap = tk.Frame(card, bg=theme.CARD)
        wrap.pack(fill="both", expand=True, padx=23, pady=(23, 20))

        head = tk.Frame(wrap, bg=theme.CARD)
        head.pack(fill="x")
        left = tk.Frame(head, bg=theme.CARD)
        left.pack(side="left")
        tk.Label(left, text="签到日历", font=F(13, "bold"), bg=theme.CARD, fg=theme.TEXT).pack(side="left")
        self.cal_sub = tk.Label(left, text="", font=F(9), bg=theme.CARD, fg=theme.MUTED)
        self.cal_sub.pack(side="left", padx=(10, 0), pady=(3, 0))
        right = tk.Frame(head, bg=theme.CARD)
        right.pack(side="right")
        self.btn_prev = self.make_button(right, "‹", lambda: self.change_month(-1), kind="ghost", small=True, width=2)
        self.btn_prev.pack(side="left")
        self.month_label = tk.Label(right, text="", font=F(11, "bold"), bg=theme.CARD, fg=theme.TEXT, width=10)
        self.month_label.pack(side="left", padx=4)
        self.btn_next = self.make_button(right, "›", lambda: self.change_month(1), kind="ghost", small=True, width=2)
        self.btn_next.pack(side="left")

        self.cal_canvas = tk.Canvas(wrap, bg=theme.CARD, highlightthickness=0, height=300)
        self.cal_canvas.pack(fill="x", pady=(2, 0))
        self.cal_canvas.bind("<Configure>", lambda e: self.render_calendar())

        legend = tk.Frame(wrap, bg=theme.CARD)
        legend.pack(pady=(12, 0))
        self._legend_item(legend, theme.SIGNED, "已签到", filled=True)
        self._legend_item(legend, theme.ACCENT, "今天", filled=True)
        self._legend_item(legend, theme.MUTED, "漏签", filled=False)
        self.cal_hint = tk.Label(legend, text="", font=F(9), bg=theme.CARD, fg=theme.FAINT)
        self.cal_hint.pack(side="right")

    def _legend_item(self, parent, color, text, filled):
        box = tk.Frame(parent, bg=theme.CARD)
        box.pack(side="left", padx=(0, 16))
        c = tk.Canvas(box, width=14, height=14, bg=theme.CARD, highlightthickness=0)
        c.pack(side="left")
        if filled:
            c.create_oval(2, 2, 12, 12, fill=color, outline="")
        else:
            c.create_oval(2, 2, 12, 12, fill="", outline=color, dash=(2, 2))
        tk.Label(box, text=text, font=F(9), bg=theme.CARD, fg=theme.MUTED).pack(side="left", padx=(5, 0))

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
        self.cal_hint.configure(text="加载中…", fg=theme.MUTED)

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
        self.cal_hint.configure(text="日历加载失败", fg=theme.RED)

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
            self.btn_next.configure(state="disabled", fg=theme.FAINT)
        else:
            self.btn_next.configure(state="normal", fg=theme.TEXT)
        self.cal_hint.configure(text="")

        pad_x = 6
        col_w = (width - 2 * pad_x) / 7.0
        for i, wd in enumerate(WEEKDAYS):
            c.create_text(pad_x + col_w * i + col_w / 2, 12, text=wd, fill=theme.MUTED, font=F(10))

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
            color = theme.MUTED
            if is_signed:
                c.create_oval(*coords, fill=theme.ACCENT if is_today else theme.SIGNED, outline="")
                color = theme.ACCENT_DARK if is_today else theme.ACCENT
            elif is_today:
                c.create_oval(*coords, outline=theme.ACCENT, width=2)
                color = theme.TEXT
            elif not is_future and self.overview and not self.overview.get("need_setup") and self.cal_month in self.cal_cache:
                c.create_oval(*coords, outline=theme.MUTED, dash=(3, 3))
                color = theme.TEXT
            c.create_text(cx, cy, text=str(d), fill=color, font=F(13, "bold" if is_signed else "normal"))
        # 今天不在本月时，底部提示
        if (today.year, today.month) != (y, m):
            self.cal_hint.configure(text="今天：{0}-{1:02d}-{2:02d}".format(today.year, today.month, today.day))
