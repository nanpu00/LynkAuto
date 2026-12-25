"""桌面应用入口与主线程调度。"""

import os
import queue
import tkinter as tk
from datetime import datetime
from lynkauto import core

from lynkauto.ui.layout import LayoutMixin
from lynkauto.ui.dashboard import DashboardMixin
from lynkauto.ui.calendar_view import CalendarMixin
from lynkauto.ui.settings import SettingsMixin
from lynkauto.ui.actions import ActionsMixin
from lynkauto.ui.setup import SetupMixin
from lynkauto.ui import theme


def __getattr__(name):
    if name in ("ACCENT", "BG"):
        return getattr(theme, name)
    raise AttributeError(name)


class App(
    LayoutMixin,
    DashboardMixin,
    CalendarMixin,
    SettingsMixin,
    ActionsMixin,
    SetupMixin,
):
    def __init__(self, root):
        theme.load()
        self.root = root
        root.title("领克自动助手")
        root.minsize(1060, 650)
        root.configure(bg=theme.BG)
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
