"""Offline smoke tests for the desktop dashboard. No production account or jobs."""
import os
import sys
import tempfile
import unittest
from datetime import date
from unittest.mock import patch

try:
    from lynkauto import gui
except ImportError:
    gui = None


@unittest.skipUnless(gui and (sys.platform in ("darwin", "win32") or os.getenv("DISPLAY")), "Needs Tk and a display")
class DashboardTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ, LYNK_DATA_DIR=folder.name)
        env.start()
        self.addCleanup(env.stop)
        self.root = gui.tk.Tk()
        self.addCleanup(self.root.destroy)
        self.errors = []
        self.root.report_callback_exception = lambda _, exc, tb: self.errors.append(exc)
        with patch.object(gui.App, "load_overview"):
            self.app = gui.App(self.root)
        self.app.overview = {
            "account": {"name": "演示车主", "streak": 12, "points": 2680, "energy": 156},
            "schedule": {"enabled": False, "sign_time": "09:00", "share_time": "09:20"},
            "calendar": {"month": self.app.cal_month, "signed": [date.today().isoformat()]},
            "status": {"sign": {"status": "success", "time": "09:00:01"}},
        }
        self.app.render_overview()
        self.root.update()

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def test_navigation_and_task_states(self):
        a = self.app
        for name in ("设置", "签到日历", "今日概览"):
            a.tabs[name].event_generate("<Button-1>")
            self.root.update()
            self.assertEqual(a.page, name)
            self.assertEqual(a.settings.winfo_ismapped(), name == "设置")
            self.assertEqual(a.meter.winfo_ismapped(), name == "今日概览")
        self.assertEqual(a.task_count.cget("text"), "1 / 2")
        self.assertFalse(a.btn_sign.winfo_ismapped())
        self.assertTrue(a.btn_share.winfo_ismapped())
        a.overview["status"]["share"] = {"status": "success", "link": "https://example.com"}
        a.render_overview()
        self.root.update()
        self.assertTrue(a.btn_copy_link.winfo_ismapped())
        self.assertFalse(a.btn_share.winfo_ismapped())
        self.assertEqual(a.task_count.cget("text"), "2 / 2")
        a.apply_card("share", "failed", "无法连接", "")
        self.root.update()
        self.assertTrue(a.btn_share.winfo_ismapped())
        self.assertFalse(a.btn_copy_link.winfo_ismapped())

    def test_schedule_switch_uses_saved_times(self):
        a = self.app
        a.sign_h.set("22")
        with patch.object(a, "save_schedule") as save:
            a.quick_toggle.canvas.event_generate("<Button-1>")
            self.root.update()
            save.assert_called_once_with(True, "09:00", "09:20")
            a.set_quick(False)
            save.assert_called_once()

    def test_two_week_progress(self):
        for days, degrees in [(0, 0), (14, 208), (15, 208 / 14), (28, 208)]:
            self.app.draw_meter({"streak": days})
            meter = self.app.meter
            arcs = [i for i in meter.find_all() if meter.type(i) == "arc" and
                    meter.itemcget(i, "outline").lower() == gui.ACCENT.lower()]
            self.assertAlmostEqual(sum(-float(meter.itemcget(i, "extent")) for i in arcs), degrees)

    def test_theme_switch_preserves_drafts_and_progress(self):
        from lynkauto.ui import theme
        a = self.app
        a.show_page("设置")
        a.sign_h.set("22")
        a.push_target_var.set("draft")
        for key in ("blue", "orange", "forest", "default"):
            self.root.update()
            a.theme_buttons[key].event_generate("<ButtonPress-1>", x=4, y=4)
            a.theme_buttons[key].event_generate("<ButtonRelease-1>", x=4, y=4)
            self.root.update()
            self.assertEqual(theme.current, key)
            self.assertEqual(a.page, "设置")
            self.assertEqual(a.sign_h.get(), "22")
            self.assertEqual(a.push_target_var.get(), "draft")
            self.assertEqual(a.task_count.cget("text"), "1 / 2")
            self.assertEqual(a.settings.cget("bg"), theme.PALETTES[key]["BG"])
            for page in ("今日概览", "签到日历", "设置"):
                a.show_page(page)
                self.root.update()
        a.change_theme("forest", "紫")
        theme.apply("default", "默认")
        theme.load()
        self.assertEqual((theme.current, theme.emphasis), ("forest", "紫"))
        a.change_theme("default")
