"""首页概览与任务状态"""

import math
import threading
import tkinter as tk
from lynkauto import core

from lynkauto.ui import theme
from lynkauto.ui.theme import F, PUSH_ORDER
from lynkauto.ui.widgets import CheckToggle, rounded


class DashboardMixin:
    def build_header(self, parent):
        bar = tk.Frame(parent, bg=theme.BG)
        bar.pack(fill="x", pady=(4, 22))
        tk.Label(bar, image=self.logo, bg=theme.BG).pack(side="left")
        tk.Label(bar, text="LynkAuto", font=("Arial", -24, "bold"), bg=theme.BG, fg=theme.TEXT).pack(side="left", padx=(9, 48))
        self.tabs = {}
        self.active_line = tk.Frame(bar, height=2, bg=theme.ACCENT)
        for name in ("今日概览", "签到日历", "设置"):
            item = tk.Label(bar, text=name, fg=theme.MUTED, bg=theme.BG, font=F(13, "bold"), cursor="hand2")
            item.pack(side="left", padx=16)
            item.bind("<Button-1>", lambda e, key=name: self.show_page(key))
            self.tabs[name] = item
        self.acc_name = tk.Label(bar, text="我的账号", fg=theme.TEXT, bg=theme.BG, font=F(13), cursor="hand2")
        self.acc_name.pack(side="right", padx=(9, 0))
        self.acc_name.bind("<Button-1>", lambda e: self.show_page("设置"))
        self.avatar = tk.Canvas(bar, width=36, height=36, highlightthickness=0, bg=theme.BG)
        self.avatar.pack(side="right")
        self.btn_refresh = self.make_button(bar, "↻  刷新", self.on_refresh, "dark")
        self.btn_refresh.pack(side="right", padx=24)

    def build_meter(self, parent):
        self.meter = tk.Canvas(parent, width=466, height=370, bg=theme.BG, highlightthickness=0)
        self.meter.pack()
        self.draw_meter({})

    def draw_meter(self, account):
        c = self.meter
        c.delete("all")
        rounded(c, 466, 370, theme.CARD, 20)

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
        if theme.current == "default":
            c.create_image(0, 0, image=self.dusk, anchor="nw")
            self.draw_classic(days, stage, hint)
        elif theme.current == "orange":
            for x in range(26, 460, 32):
                c.create_line(x, 28, x, 244, fill=theme.CARD_2)
            for y in range(28, 245, 32):
                c.create_line(26, y, 440, y, fill=theme.CARD_2)
            for i in range(14):
                x = 30 + 29*i
                c.create_polygon(x, 218, x+9, 196, x+35, 196, x+26, 218,
                                 fill=theme.ACCENT if i < stage else theme.BORDER)
            c.create_text(38, 54, text="连续签到", anchor="w", font=F(15, "bold"), fill=theme.ACCENT)
            digits = c.create_text(34, 126, text=str(days), anchor="w", fill=theme.TEXT,
                          font=("Arial", -86 if days < 1000 else -62, "bold italic"))
            c.create_text(c.bbox(digits)[2]+17, 143, text="天", font=F(20, "bold"), fill=theme.ACCENT)
            c.create_text(34, 254, text=hint, anchor="w", font=F(11), fill=theme.MUTED)
        elif theme.current == "forest":
            if not hasattr(self, "forest"):
                self.forest = tk.PhotoImage(file=core.resource_path("assets/forest.png"))
            c.create_image(233, 140, image=self.forest)
            c.create_rectangle(0, 282, 466, 304, fill=theme.CARD, outline="")
            c.create_text(35, 55, text="连续签到", anchor="w", font=F(15, "bold"), fill=theme.TEXT)
            digits = c.create_text(32, 122, text=str(days), anchor="w", fill=theme.ACCENT,
                          font=("Georgia", -82 if days < 1000 else -60, "bold"))
            c.create_text(c.bbox(digits)[2]+12, 140, text="天", font=F(16), fill=theme.ACCENT)
            c.create_text(35, 189, text=hint, anchor="w", font=F(11), fill=theme.TEXT)
        else:
            c.create_oval(114, 24, 352, 262, width=7, outline=theme.SIGNED)
            c.create_arc(114, 24, 352, 262, start=90, extent=-359.99*stage/14,
                         style="arc", width=7, outline=theme.ACCENT)
            c.create_text(233, 82, text="连续签到", font=F(13, "bold"), fill=theme.TEXT)
            digits = c.create_text(220, 142, text=str(days), fill=theme.ACCENT,
                                   font=("Arial", -64 if days < 1000 else -44, "bold"))
            c.create_text(c.bbox(digits)[2]+13, 155, text="天", font=F(14), fill=theme.ACCENT)
            c.create_text(233, 205, text=hint, font=F(11), fill=theme.MUTED)
        c.create_line(233, 306, 233, 344, fill=theme.BORDER)
        for x, symbol, title, key in ((39, "◎", "积分", "points"), (263, "ϟ", "能量体", "energy")):
            value = str(account.get(key, "—"))
            if value.isdecimal():
                value = format(int(value), ",")
            c.create_text(x, 325, text=symbol, fill=theme.ACCENT, font=F(17))
            c.create_text(x+16, 325, text=title, anchor="w", fill=theme.MUTED, font=F(12))
            c.create_text(x+77, 325, text=value, anchor="w", fill=theme.TEXT,
                          font=("Arial", -25 if len(value) <= 6 else -18, "bold"))

    def build_status_row(self, parent):
        card = self.make_card(parent)
        card.pack(fill="x", pady=(20, 0))
        wrap = tk.Frame(card, bg=theme.CARD)
        wrap.pack(fill="x", padx=25, pady=22)
        head = tk.Frame(wrap, bg=theme.CARD)
        head.pack(fill="x", pady=(0, 8))
        tk.Label(head, text="今日任务", font=F(16, "bold"), bg=theme.CARD, fg=theme.TEXT).pack(side="left")
        self.task_count = tk.Label(head, text="0 / 2", font=F(12), bg=theme.CARD, fg=theme.MUTED)
        self.task_count.pack(side="left", padx=12)
        self.task_rows = {}
        for kind, title, command in (("sign", "每日签到", self.on_action_sign), ("share", "分享热爱", self.on_action_share)):
            if kind == "share":
                tk.Frame(wrap, height=1, bg=theme.BORDER).pack(fill="x")
            row = tk.Frame(wrap, bg=theme.CARD, height=68)
            row.pack(fill="x")
            row.pack_propagate(False)
            badge = tk.Canvas(row, bg=theme.CARD, width=36, height=36, highlightthickness=0)
            badge.pack(side="left")
            tk.Label(row, text=title, font=F(13, "bold"), bg=theme.CARD, fg=theme.TEXT).pack(side="left", padx=12)
            button = self.make_button(row, "立即签到" if kind == "sign" else "立即分享", command)
            button.pack(side="right")
            label = tk.Label(row, bg=theme.CARD, fg=theme.MUTED, font=F(11))
            label.pack(side="right", padx=8)
            self.task_rows[kind] = (badge, label, button)
            if kind == "share":
                self.btn_copy_link = self.make_button(row, "复制链接", self.on_copy_link, "ghost", small=True)
        self.btn_sign = self.task_rows["sign"][2]
        self.btn_share = self.task_rows["share"][2]

    def build_summary(self, parent):
        self.summary = self.make_card(parent)
        wrap = tk.Frame(self.summary, bg=theme.CARD)
        wrap.pack(fill="x", padx=26, pady=22)
        top = tk.Frame(wrap, bg=theme.CARD)
        top.pack(fill="x")
        tk.Label(top, text="◷  每日计划", font=F(15, "bold"), bg=theme.CARD, fg=theme.TEXT).pack(side="left")
        self.quick_enabled = tk.BooleanVar()
        self.quick_toggle = CheckToggle(top, "", self.quick_enabled, F(10), theme.CARD, theme.TEXT)
        self.quick_toggle.pack(side="right")
        self.quick_enabled.trace_add("write", self.quick_schedule)
        row = tk.Frame(wrap, bg=theme.CARD)
        row.pack(fill="x", pady=(9, 13))
        self.plan_times = tk.Label(row, font=F(13), bg=theme.CARD, fg=theme.TEXT)
        self.plan_times.pack(side="left")
        self.make_button(row, "编辑计划  ›", lambda: self.show_page("设置"), "ghost", True).pack(side="right")
        tk.Frame(wrap, height=1, bg=theme.BORDER).pack(fill="x")
        end = tk.Frame(wrap, bg=theme.CARD)
        end.pack(fill="x", pady=(14, 0))
        tk.Label(end, text="♢  推送通知", font=F(13, "bold"), bg=theme.CARD, fg=theme.TEXT).pack(side="left")
        self.push_summary = tk.Label(end, font=F(12), bg=theme.CARD, fg=theme.MUTED, cursor="hand2")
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
        self.banner = tk.Frame(parent, bg=theme.AMBER_BG, highlightthickness=1, highlightbackground="#5A4218")
        self.banner_label = tk.Label(self.banner, text="", font=F(10), bg=theme.AMBER_BG, fg=theme.AMBER, anchor="w", justify="left")
        self.banner_label.pack(side="left", padx=12, pady=8, fill="x", expand=True)
        self.banner_btn = self.make_button(self.banner, "重新绑定账号", self.open_setup_switch, kind="primary", small=True)
        self.banner_btn.pack(side="right", padx=8, pady=5)
        self.banner.pack_forget()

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
        self.avatar.create_oval(0, 0, 36, 36, fill=theme.SIGNED, outline="")
        self.avatar.create_text(18, 18, text=name[0], fill=theme.ACCENT, font=F(13, "bold"))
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
        badge.create_oval(0, 0, 36, 36, fill=theme.SIGNED if ok else theme.RED_BG if failed else theme.BORDER, outline="")
        mark = "!" if failed else "✓" if ok or kind == "sign" else "↗"
        badge.create_text(18, 18, text=mark, fill=theme.ACCENT if ok else theme.RED if failed else theme.TEXT, font=F(16))
        if kind == "share":
            self.btn_copy_link.pack_forget()
        label.pack_forget()
        button.pack_forget()
        if ok:
            label.configure(text=((time_text[:5]+" ") if time_text else "")+"已完成", fg=theme.MUTED)
            label.pack(side="right", padx=6)
            if kind == "share" and self._share_link:
                self.btn_copy_link.pack(side="right", padx=8)
        else:
            title = "签到" if kind == "sign" else "分享"
            self.set_button_enabled(button, not running, "处理中…" if running else ("重试" if failed else "立即")+title)
            button.pack(side="right")
            if failed:
                label.configure(text=(message or "执行失败")[:12], fg=theme.RED)
                label.pack(side="right", padx=8)

    def draw_classic(self, days, stage, hint):
        c = self.meter
        for extent, color in ((208, "#536064"), (208*stage/14, theme.ACCENT)):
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
                          width=2, fill=theme.ACCENT if i <= stage*3 else theme.MUTED)
        c.create_text(233, 88, text="连续签到", font=F(13, "bold"), fill=theme.TEXT)
        size = 78 if days < 100 else 58 if days < 1000 else 45
        digits = c.create_text(226, 139, text=str(days), font=("Arial", -size, "bold italic"), fill=theme.TEXT)
        c.create_text(c.bbox(digits)[2]+11, 159, text="天", font=F(13), fill=theme.TEXT)
        c.create_text(233, 202, text=hint, font=F(11), fill=theme.TEXT)
