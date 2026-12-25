"""账号绑定与切换"""

import threading
import tkinter as tk
from datetime import datetime
from tkinter import filedialog
from lynkauto import core

from lynkauto.ui import theme
from lynkauto.ui.theme import F, MAC


class SetupMixin:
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
        top.configure(bg=theme.CARD)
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

        wrap = tk.Frame(top, bg=theme.CARD)
        wrap.pack(fill="both", expand=True, padx=32, pady=26)

        badge = tk.Label(wrap, image=self.logo, bg=theme.CARD)
        badge.pack(anchor="w")
        tk.Label(wrap, text="切换领克账号" if is_switch else "连接你的领克账号", font=F(18, "bold"), bg=theme.CARD, fg=theme.TEXT,
                 anchor="w").pack(fill="x", pady=(14, 6))
        if MAC:
            desc = ("在 Mac 微信里切换到新的领克小程序账号并登录，然后一键读取即可。定时任务与推送设置会保留。"
                    if is_switch else
                    "无需抓包、无需输入密码。只需在 Mac 微信里打开领克小程序，本工具会只读读取本机微信保存的登录态并自动完成全部配置。")
        else:
            desc = ("在微信 PC 里切换到新的领克小程序账号并登录，然后一键读取即可。定时任务与推送设置会保留。"
                    if is_switch else
                    "无需抓包、无需输入密码。只需在电脑微信里打开领克小程序，本工具会只读读取本机登录态并自动完成全部配置。")
        tk.Label(wrap, text=desc, font=F(10), bg=theme.CARD, fg=theme.MUTED, wraplength=450, justify="left", anchor="w").pack(fill="x")

        steps_box = tk.Frame(wrap, bg=theme.STEPS, highlightthickness=1, highlightbackground=theme.BORDER)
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
            row = tk.Frame(steps_box, bg=theme.STEPS)
            row.pack(fill="x", padx=14, pady=7)
            tk.Label(row, text=str(i), font=F(9, "bold"), bg=theme.ACCENT, fg=theme.ACCENT_DARK, width=2).pack(side="left")
            tk.Label(row, text=s, font=F(10), bg=theme.STEPS, fg=theme.TEXT, anchor="w", justify="left",
                     wraplength=390).pack(side="left", padx=(10, 0))

        self.setup_status_var = tk.StringVar(value="准备就绪，点击下方按钮开始")
        self.setup_status = tk.Label(wrap, textvariable=self.setup_status_var, font=F(10), bg=theme.CARD, fg=theme.MUTED,
                                     anchor="w", justify="left", wraplength=450)
        self.setup_status.pack(fill="x", pady=(14, 0))

        self.btn_setup_go = self.make_button(wrap, "一键读取凭据", lambda: self.start_setup_flow(top), kind="primary")
        self.btn_setup_go.pack(fill="x", pady=(14, 0), ipady=6)
        self.btn_fda = self.make_button(wrap, "打开系统设置授权", self.open_fda_settings, kind="ghost", small=True)

        foot = tk.Frame(wrap, bg=theme.CARD)
        foot.pack(fill="x", pady=(10, 0))
        tk.Label(foot, text="请妥善保管会话文件，不要分享给他人", font=F(8), bg=theme.CARD, fg=theme.FAINT).pack(side="left")
        skip = tk.Label(foot, text="稍后再说", font=F(9), bg=theme.CARD, fg=theme.MUTED, cursor="hand2")
        skip.pack(side="right")
        skip.bind("<Button-1>", lambda e: self.close_setup_modal())
        if MAC:
            manual = tk.Label(foot, text="手动导入会话文件", font=F(9), bg=theme.CARD, fg=theme.MUTED, cursor="hand2")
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
        self.setup_status.configure(fg=theme.MUTED)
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
        self.setup_status.configure(fg=theme.MUTED)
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
            self.setup_status.configure(fg=theme.MUTED)
        else:
            self.setup_status_var.set("无法自动打开系统设置，请手动前往：系统设置 → 隐私与安全性 → 完全磁盘访问权限。")
            self.setup_status.configure(fg=theme.AMBER)

    def on_setup_failed(self, top, msg):
        if self.setup_modal is not top:
            return
        text = str(msg)
        if "完全磁盘访问权限" in text:
            self.set_button_enabled(self.btn_setup_go, True, "我已授权，重新读取")
            self.setup_status_var.set("✖ " + text)
            self.setup_status.configure(fg=theme.AMBER)
            if not self.btn_fda.winfo_ismapped():
                self.btn_fda.pack(fill="x", pady=(8, 0), after=self.btn_setup_go, ipady=2)
        else:
            self.set_button_enabled(self.btn_setup_go, True, "重新读取")
            self.setup_status_var.set("✖ " + text)
            self.setup_status.configure(fg=theme.RED)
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
