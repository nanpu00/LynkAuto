"""Offline tests for Docker daily scheduling."""

import os
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from unittest.mock import patch

if sys.version_info >= (3, 9):
    import container_main as service


@unittest.skipUnless(sys.version_info >= (3, 9) and os.name == "posix", "Linux container scheduler")
class SchedulerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ, LYNK_DATA_DIR=folder.name, TZ="UTC",
                         SIGN_TIME="09:00", SHARE_TIME="09:20")
        env.start()
        self.addCleanup(env.stop)
        self.stop = threading.Event()

    def test_settings(self):
        with patch.object(service.time, "tzset"):
            self.assertEqual(service.schedule(), {"sign": "09:00", "share": "09:20"})
            os.environ["SIGN_TIME"] = "off"
            self.assertEqual(service.schedule(), {"share": "09:20"})
            for bad in ("24:00", "09:60", "off", ""):
                os.environ["SHARE_TIME"] = bad
                with self.assertRaises(ValueError):
                    service.schedule()
            os.environ["TZ"] = "Not/AZone"
            with self.assertRaisesRegex(ValueError, "TZ"):
                service.schedule()

    def test_restart_and_next_day(self):
        jobs = {"sign": "09:00", "share": "09:00"}
        now = datetime(2026, 1, 1, 9)
        with patch.object(service.core, "run_headless", side_effect=[RuntimeError(), 0, 0, 0]) as run:
            service.run_due(jobs, None, now, {}, self.stop)
            saved = service.core.read_json(service.core.data_path("schedule-history.json"))
            service.run_due(jobs, None, now, saved, self.stop)
            self.assertEqual(run.call_count, 2)
            service.run_due(jobs, now, now.replace(day=2), saved, self.stop)
            self.assertEqual([c.args[0] for c in run.call_args_list], ["sign", "share"] * 2)

    def test_skip_downtime_but_handle_long_task(self):
        jobs = {"share": "09:20"}
        now = datetime(2026, 1, 1, 9, 21)
        with patch.object(service.core, "run_headless", return_value=0) as run:
            service.run_due(jobs, None, now, {}, self.stop)
            run.assert_not_called()
            service.run_due(jobs, now.replace(minute=19), now, {}, self.stop)
            run.assert_called_once_with("share")
