"""定时任务与推送设置"""

import threading
import tkinter as tk
from tkinter import ttk
from lynkauto import core

from lynkauto.ui import theme
from lynkauto.ui.theme import F, PUSH_HINTS, PUSH_LABELS, PUSH_ORDER
from lynkauto.ui.widgets import CheckToggle


class SettingsMixin:
    def build_schedule(self, parent):
        card = self.make_card(parent)
        card.pack(fill="x", pady=(0, 10))
        wrap = tk.Frame(card, bg=theme.CARD)
        wrap.pack(fill="x", padx=24, pady=22)

        head = tk.Frame(wrap, bg=theme.CARD)
        head.pack(fill="x")
        tk.Label(head, text="定时任务", font=F(13, "bold"), bg=theme.CARD, fg=theme.TEXT).pack(side="left")
        tk.Label(head, text="使用系统定时任务，每天自动执行", font=F(9), bg=theme.CARD, fg=theme.MUTED).pack(side="left", padx=(10, 0), pady=(3, 0))
        self.sch_enabled = tk.BooleanVar(value=True)
        self.chk_sch = CheckToggle(head, "启用每日定时", self.sch_enabled, F(10), theme.CARD, theme.TEXT)
        self.chk_sch.pack(side="right")

        row = tk.Frame(wrap, bg=theme.CARD)
        row.pack(fill="x", pady=(9, 0))
        tk.Label(row, text="签到时间", font=F(10), bg=theme.CARD, fg=theme.MUTED).pack(side="left")
        self.sign_h, self.sign_m = self._time_selectors(row)
        tk.Label(row, text="分享时间", font=F(10), bg=theme.CARD, fg=theme.MUTED).pack(side="left", padx=(24, 0))
        self.share_h, self.share_m = self._time_selectors(row)
        self.btn_save_sched = self.make_button(row, "保存并应用", self.on_save_schedule, kind="primary", small=True)
        self.btn_save_sched.pack(side="right")
        self.sch_hint = tk.Label(wrap, text="", font=F(9), bg=theme.CARD, fg=theme.FAINT, anchor="w", justify="left")
        self.sch_hint.pack(fill="x", pady=(6, 0))

    def _time_selectors(self, parent):
        hours = ["{0:02d}".format(h) for h in range(24)]
        mins = ["{0:02d}".format(m) for m in range(60)]
        h = ttk.Combobox(parent, values=hours, width=3, state="readonly", style="Dark.TCombobox", font=F(11))
        h.pack(side="left", padx=(8, 2))
        tk.Label(parent, text=":", font=F(11, "bold"), bg=theme.CARD, fg=theme.MUTED).pack(side="left")
        m = ttk.Combobox(parent, values=mins, width=3, state="readonly", style="Dark.TCombobox", font=F(11))
        m.pack(side="left", padx=(2, 0))
        return h, m

    def build_push(self, parent):
        card = self.make_card(parent)
        card.pack(fill="x")
        wrap = tk.Frame(card, bg=theme.CARD)
        wrap.pack(fill="x", padx=24, pady=22)

        head = tk.Frame(wrap, bg=theme.CARD)
        head.pack(fill="x")
        tk.Label(head, text="推送通知", font=F(13, "bold"), bg=theme.CARD, fg=theme.TEXT).pack(side="left")
        tk.Label(head, text="每日任务完成后推送到手机", font=F(9), bg=theme.CARD, fg=theme.MUTED).pack(side="left", padx=(10, 0), pady=(3, 0))
        self.push_enabled = tk.BooleanVar(value=False)
        self.chk_push = CheckToggle(head, "启用推送", self.push_enabled, F(10), theme.CARD, theme.TEXT)
        self.chk_push.pack(side="right")

        row = tk.Frame(wrap, bg=theme.CARD)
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
        self.push_hint = tk.Label(wrap, text="", font=F(9), bg=theme.CARD, fg=theme.FAINT, anchor="w", justify="left")
        self.push_hint.pack(fill="x", pady=(6, 0))

    def auto_apply_schedule(self, sign_time, share_time):
        def worker():
            try:
                core.apply_schedule_and_save(True, sign_time, share_time)
                core.clear_overview_cache()
                self.callbacks.put(lambda: self.load_overview(force=True))
            except Exception as exc:
                core.log("自动应用定时任务失败: {0}".format(exc), "ERROR")
        threading.Thread(target=worker, daemon=True).start()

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
            self.sch_hint.configure(text="尚未应用定时任务，点击「保存并应用」后生效", fg=theme.FAINT)
            return
        sign = tasks.get("sign", {})
        share = tasks.get("share", {})
        errs = [x for x in (sign.get("error"), share.get("error")) if x]
        if sign.get("registered") and share.get("registered"):
            self.sch_hint.configure(
                text="✔ 计划任务已生效：签到每天 {0} · 分享每天 {1}（后台静默运行，离线后不弹窗）".format(
                    sign.get("time", "--"), share.get("time", "--")),
                fg=theme.GREEN,
            )
        elif errs:
            self.sch_hint.configure(text="✖ 计划任务注册失败：{0}".format(errs[0][:90]), fg=theme.RED)
        else:
            self.sch_hint.configure(text="计划任务未注册（可能已关闭定时），可重新保存应用", fg=theme.AMBER)

    def update_push_hint(self):
        label = self.push_type.get() or PUSH_ORDER[0]
        key = PUSH_LABELS.get(label, "wecom")
        self.push_hint.configure(text=PUSH_HINTS.get(key, ""))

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

    def build_appearance(self, parent):
        card = self.make_card(parent)
        card.pack(fill="x", pady=(0, 12))
        row = tk.Frame(card, bg=theme.CARD)
        row.pack(fill="x", padx=24, pady=16)
        tk.Label(row, text="外观与主题", font=F(13, "bold"), bg=theme.CARD,
                 fg=theme.TEXT).pack(side="left", padx=(0, 14))
        self.theme_buttons = {}
        for key, title in theme.NAMES.items():
            palette = theme.PALETTES[key]
            button = self.make_button(row, ("✓ " if theme.current == key else "") + title,
                                      lambda k=key: self.change_theme(k), "ghost", small=True)
            button.configure(bg=palette["BG"], fg=palette["ACCENT"], hover=palette["CARD_2"])
            button.pack(side="left", padx=4)
            self.theme_buttons[key] = button
        accent = ttk.Combobox(row, values=list(theme.ACCENTS), state="readonly",
                              style="Dark.TCombobox", width=6, font=F(11))
        accent.set(theme.emphasis)
        accent.bind("<<ComboboxSelected>>", lambda e: self.change_theme(theme.current, accent.get()))
        accent.pack(side="right")
        tk.Label(row, text="强调色", font=F(10), bg=theme.CARD, fg=theme.MUTED).pack(side="right", padx=10)

    def change_theme(self, key, accent="默认"):
        if (key, accent) == (theme.current, theme.emphasis):
            return
        try:
            theme.save(key, accent)
        except OSError as exc:
            self.show_toast(f"无法保存外观设置：{exc}", "error")
            return
        # Rebuild only the views. Keep pending work, cached data and unsaved edits.
        fields = ("sch_enabled", "sign_h", "sign_m", "share_h", "share_m",
                  "push_enabled", "push_type", "push_target_var")
        draft = {name: getattr(self, name).get() for name in fields}
        page = self.page
        self.outer.destroy()
        self.toast_label.destroy()
        self.root.configure(bg=theme.BG)
        self.setup_style()
        self.build_layout()
        self.render_overview()
        for name, value in draft.items():
            getattr(self, name).set(value)
        self.update_push_hint()
        self.show_page(page)
