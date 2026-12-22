import json
import os
import tempfile
import unittest
from unittest.mock import patch

from android.src.main.python import mobile
from lynkauto.services import queries, storage


class MobileTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        env = patch.dict(os.environ, LYNK_DATA_DIR=self.folder)
        env.start()
        self.addCleanup(env.stop)
        log = patch.object(storage, "log")
        log.start()
        self.addCleanup(log.stop)
        mobile.core.clear_overview_cache()
        self.addCleanup(mobile.core.clear_overview_cache)

    def call(self, action, obj=None):
        return json.loads(mobile.dispatch(self.folder, action, json.dumps(obj)))

    def test_first_start(self):
        self.assertFalse(self.call("local")["bound"])
        self.assertIn("通过", self.call("test")["message"])
        self.assertFalse(self.call("keys", {"CA_SECRET": "missing"})["keys"])
        self.assertFalse(self.call("session", {})["bound"])

    def test_recent_days_include_previous_year(self):
        c = mobile.core
        c.save_state({
            "date": "2027-01-02",
            "sign": {"status": "success", "time": "09:08:07"},
            "calendar_cache": {
                "2026-12": {"signed": ["2026-12-31"]},
                "2027-01": {"signed": ["2027-01-02"]},
            },
        })
        with patch.object(storage, "today_str", return_value="2027-01-02"):
            result = self.call("local")
        self.assertEqual(result["signed"], ["2027-01-02"])
        self.assertEqual(set(result["recent"]), {"2026-12-31", "2027-01-02"})
        self.assertEqual(result["sign_time"], "09:08")
        self.assertTrue(result["calendar_known"])

    def test_mobile_flow(self):
        c = mobile.core
        self.assertTrue(self.call("keys", {"CA_SECRET": "dummyA", "NATIVE_SECRET": "dummyB"})["keys"])
        with patch.object(queries, "get_sign_day_info", return_value=({"signed": True, "user_id": "123"}, None)), \
             patch.object(queries, "get_energy_tasks", return_value=({"10": {"status": 1}}, None)), \
             patch.object(queries, "get_sign_card", return_value={"streak": 4}), \
             patch.object(queries, "get_user_counts", return_value={"point_balance": 12}), \
             patch.object(queries, "get_user_info", return_value={"name": "车主"}), \
             patch.object(queries, "get_calendar", return_value=([c.today_str()], None)):
            data = self.call("session", {"token": "privateToken"})
            self.assertTrue(data["bound"])
            self.assertEqual(data["account"]["streak"], 4)
            self.assertEqual(data["signed"], [c.today_str()])
            self.assertTrue(self.call("session", {})["bound"])
            for kind in ("sign", "share", "all"):
                result = self.call(kind)
                self.assertIn("已完成", result["message"])
                self.assertNotIn("privateToken", str(result))
                self.assertNotIn("dummyA", str(result))
                self.assertEqual(result["share"], "success")
                self.assertEqual(result["sign"], "success")
            cleared = self.call("clear")
            self.assertFalse(cleared["keys"])
            self.assertFalse(cleared["bound"])
            self.assertEqual(cleared["signed"], [])
            self.assertEqual(cleared["last"], "")
