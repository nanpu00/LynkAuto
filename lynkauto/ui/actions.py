"""操作反馈、签到、分享与导出"""

import os
import threading
from datetime import datetime
from tkinter import filedialog
from lynkauto import core

from lynkauto.ui.theme import (
    AMBER, AMBER_BG, BORDER, CARD_2, GREEN, GREEN_BG, RED, RED_BG, TEXT,
)


class ActionsMixin:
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
