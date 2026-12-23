import base64
import json
import unittest
import tempfile
import os
from unittest.mock import patch

from lynkauto.services import vehicle as v
from android.src.main.python import mobile


class VehicleTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ, LYNK_DATA_DIR=folder.name)
        env.start()
        self.addCleanup(env.stop)
        self.car = dict(vin="L0000000000000001", modelName="10 EM-P", tspHost=v.TSP)
        self.addCleanup(mobile.vehicle_query, "vehicle_disconnect", "")

    def test_end_to_end_with_fake_transport(self):
        data = {"updateTime": 1766000000000, "runningStatus":{"fuelLevel":0},
                "additionalMaintenanceStatus":{"tyreStatusDriver":245, "tyreStatusPassenger":239},
                "drivingSafetyStatus":{"doorLockStatusDriver":"LOCKED","doorLockStatusPassenger":"UNLOCKED"}}
        replies = [{"accessCode":"test"}, {"accessToken":"mock-token"}, [self.car], data, {"soc":80}]
        def serve(url, headers, body=None):
            if url.endswith(v.MESSAGES):
                return {"alarmsUnreadTotal":0,"remindUnreadTotal":2,"unreadTotal":2}
            return replies.pop(0)
        with patch.object(mobile, "settings", return_value={"CA_SECRET":"a","NATIVE_SECRET":"b"}), \
             patch.object(v.storage, "load_session", return_value={"uaa_token":"testing"}), \
             patch.object(v.storage, "_signing_secret", return_value="fake"), \
             patch.object(v, "_send", side_effect=serve) as send, \
             patch.object(v, "_identifier", return_value="dummy"):
            listing = mobile.vehicle_query("vehicle_connect", "")
            handle = listing["cars"][0]["id"]
            self.assertNotIn(self.car["vin"], json.dumps(listing))
            self.assertIn("error", mobile.vehicle_query("vehicle_status", "arbitrary"))
            result = mobile.vehicle_query("vehicle_status", handle)
            self.assertEqual(result["values"], [0,80,None,None,2.45,2.39,None,None])
            self.assertEqual(result["locks"], ["已锁","未锁","未知","未知"])
            self.assertEqual(send.call_count,6)
            self.assertEqual((result["alarms"],result["reminders"],result["unread"]),(0,2,2))
            self.assertNotIn("mock-token", json.dumps(result))
            self.assertIn(v.TSP+v.STATUS, [c.args[0] for c in send.call_args_list])
            mobile.vehicle_query("vehicle_disconnect", "")
            self.assertIn("error", mobile.vehicle_query("vehicle_status",handle))

    def test_unknowns(self):
        result = v.normalize({"runningStatus":{"fuelLevel":-1},
                              "additionalMaintenanceStatus":{"voltage":12.6,"tyreStatusDriver":9999},
                              "electricStatus":{"soc":"nan"},
                              "drivingSafetyStatus":{"doorLockStatusDriver":99}})
        self.assertEqual(result["values"], [None]*8)
        self.assertEqual(result["locks"], ["未知"]*4)

    def test_route_and_credentials(self):
        client=v.Client()
        client.cars["h"]=dict(self.car,tspHost="https://example.invalid")
        with patch.object(v,"_send") as send, self.assertRaises(v.VehicleError):
            client.status("h")
        send.assert_not_called()

    def test_optional_soc_failure(self):
        client=v.Client()
        client.cars["h"]=self.car
        with patch.object(client,"_request",side_effect=[{"runningStatus":{"fuelLevel":55}}, v.VehicleError()]):
            self.assertEqual(client.status("h")["values"][:2], [55,None])

    def test_check_refreshes_rejected_session_once_and_hides_code(self):
        session=dict(uaa_token="old", uaa_refresh_token="r", uaa_expire_at=4102444800000)
        def refresh(current):
            current["uaa_token"]="new"
            return True, None
        with patch.object(mobile, "settings", return_value={"CA_SECRET":"a","NATIVE_SECRET":"b"}), \
             patch.object(v.storage,"load_session",return_value=session), \
             patch.object(v.storage,"_signing_secret",return_value="fake"), \
             patch.object(v.sessions,"refresh_session",side_effect=refresh) as renew, \
             patch.object(v,"_send",side_effect=[v.AuthorizationExpired(),{"accessCode":"private"}]) as send:
            self.assertEqual(mobile.vehicle_query("vehicle_check",""),{"accountReady":True})
            self.assertEqual([c.args[1]["token"] for c in send.call_args_list],["bearerold","bearernew"])
            renew.assert_called_once()

    def test_no_refresh_on_network_failure(self):
        with patch.object(v.storage, "load_session", return_value={"uaa_token":"token"}), \
             patch.object(v.storage, "_signing_secret", return_value="fake"), \
             patch.object(v,"_send",side_effect=v.VehicleError("network")), \
             patch.object(v.sessions,"refresh_session") as renew:
            with self.assertRaises(v.VehicleError):
                v.access_code()
            renew.assert_not_called()

    def test_device_persistence_and_clear(self):
        first = v.Client()
        self.assertEqual(first.device, v.Client().device)
        payload = base64.urlsafe_b64encode(b'{"deviceId":"assigned","exp":4102444800}').decode().rstrip("=")
        first._apply_session({"accessToken": "x." + payload + ".y"})
        self.assertEqual(first.expires, 4102444800000)
        self.assertEqual(v.Client().device, "assigned")
        mobile.execute("clear", "")
        self.assertNotEqual(v.Client().device, "assigned")

    def test_reconnect_keeps_full_vehicle_identity(self):
        other = dict(self.car, vin="M0000000000000001")
        client = v.Client()
        client.cars = {"first":self.car,"other":other}
        client.token = "old"
        replies = [v.AuthorizationExpired(),{"accessToken":"fresh"},[other,self.car],
                   {"vin":self.car["vin"],"electricStatus":{"soc":0}}]
        with patch.object(v, "access_code", return_value="once"), \
             patch.object(v, "_send", side_effect=replies) as send, \
             patch.object(v, "_identifier", return_value="dummy") as encode:
            result = client.status("first")
            self.assertEqual(result["values"][1],0)
            self.assertEqual(result["id"],"first")
            self.assertNotIn("authorization", send.call_args_list[1].args[1])
            self.assertEqual(send.call_args.args[1]["authorization"],"fresh")
            self.assertEqual(encode.call_args.args[0],self.car["vin"])

    def test_no_retry_if_vehicle_replaced(self):
        client = v.Client()
        client.cars = {"first":self.car}
        replies = [v.AuthorizationExpired(),{"accessToken":"fresh"},
                   [dict(self.car,vin="M0000000000000001")]]
        with patch.object(v, "access_code", return_value="once"), \
             patch.object(v, "_send", side_effect=replies) as send, \
             patch.object(v, "_identifier", return_value="dummy"):
            with self.assertRaisesRegex(v.VehicleError,"已变化"):
                client.status("first")
            self.assertEqual(send.call_count,3)

    def test_renew_before_read_and_rotate(self):
        client = v.Client()
        client.cars["x"] = dict(self.car, engineType="ICE")
        client._apply_session(dict(accessToken="before", refreshToken="one",
                                   accessExpiresTimestamp=v.time.time()+90))
        with patch.object(client, "_request", side_effect=[
                dict(accessToken="after",refreshToken="two",accessExpiresTimestamp=v.time.time()+600),
                {"runningStatus":{"fuelLevel":0}}]) as send:
            self.assertEqual(client.status("x")["values"][0],0)
            self.assertEqual(send.call_args_list[0].args[0], v.REFRESH)
            self.assertEqual(send.call_args_list[0].kwargs["payload"], {"refreshToken":"one"})
            self.assertEqual((client.token,client.refresh_token),("after","two"))
            self.assertEqual(send.call_count,2)

    def test_refresh_rejected_rebind_once(self):
        client = v.Client()
        client.cars["x"] = self.car
        client._apply_session(dict(accessToken="before",refreshToken="one"))
        with patch.object(v, "access_code", return_value="once") as grant, \
             patch.object(v, "_identifier", return_value="dummy"), \
             patch.object(v, "_send", side_effect=[
                 v.AuthorizationExpired(), v.AuthorizationExpired(), {"accessToken":"new"},
                 [self.car], v.AuthorizationExpired()]) as send:
            with self.assertRaises(v.AuthorizationExpired):
                client.status("x")
            self.assertEqual(send.call_count,5)
            grant.assert_called_once()

    def test_parallel_fallback_and_metrics(self):
        from threading import Barrier
        client = v.Client()
        client.cars["x"] = dict(self.car,engineType="PHEV")
        barrier = Barrier(2,timeout=3)
        def read(path, car):
            barrier.wait()
            if path==v.SOC:
                raise v.VehicleError("unavailable")
            return {"electricStatus":{"soc":0},"climateStatus":{"interiorTemp":-4},
                    "additionalMaintenanceStatus":{"voltage":12.6,"daysToService":0},
                    "drivingSafetyStatus":{"doorLockStatusDriver":1,"doorLockStatusPassenger":"0"}}
        with patch.object(client,"_request",side_effect=read):
            status=client.status("x")
        self.assertEqual(status["values"][1],0)
        self.assertEqual((status["cabinTemp"],status["serviceDays"],status["voltage"]),(-4,0,12.6))
        self.assertTrue(status["numericLocks"])
        self.assertIn("待核实",status["locks"][0])
        self.assertFalse(status["socSeparate"])

    def test_soc_timestamp_follows_source(self):
        other={"soc":91,"updateTime":1700000000000}
        main=v.normalize({"electricStatus":{"soc":71}},other)
        self.assertEqual(main["values"][1],71)
        self.assertIsNone(main["socReported"])
        self.assertEqual(v.normalize({},other)["socReported"],other["updateTime"])

    def test_message_failure_does_not_imply_zero(self):
        client = v.Client()
        client.cars["x"] = dict(self.car, engineType="ICE")
        def read(path, car):
            if path == v.MESSAGES:
                raise v.VehicleError("offline")
            return {"runningStatus":{"aveFuelConsumption":"5.8"},
                    "basic":{"engineStatus":"OFF"},
                    "drivingSafetyStatus":{"electricParkBrakeStatus":"1"}}
        with patch.object(client, "_request",side_effect=read):
            result=client.status("x", include_messages=True)
        self.assertIsNone(result["alarms"])
        self.assertEqual(result["engine"],"已关闭")
        self.assertEqual(result["fuelAverage"],5.8)
        self.assertIn("待核实",result["parkingBrake"])
        self.assertIsNone(v.normalize({},messages={"unreadTotal":-1})["unread"])

    def test_desktop_partial_failure_and_privacy(self):
        cars = [dict(self.car, engineType="ICE"), dict(self.car, vin="L0000000000000002", engineType="ICE")]
        def serve(url, headers, body=None):
            if url.endswith(v.EXCHANGE):
                return {"accessToken": "private-token"}
            if url.endswith(v.LIST):
                return cars
            if url.endswith(v.MESSAGES):
                return {}
            if headers["x-vehicle-identifier"] == cars[0]["vin"]:
                raise v.VehicleError("暂未收到车辆上报")
            return {"runningStatus": {"fuelLevel": 0}, "basic": {"distanceToEmpty": 12}}
        with patch.object(v, "access_code", return_value="code"), \
             patch.object(v, "_identifier", side_effect=lambda vin, *_: vin), \
             patch.object(v, "_send", side_effect=serve):
            reports = v.latest_reports()
        self.assertIn("error", reports[0])
        self.assertEqual(reports[1]["fuelPercent"], 0)
        self.assertEqual(reports[1]["rangeKm"], 12)
        self.assertNotIn("id", reports[1])
        for private in ("private-token", cars[0]["vin"], cars[1]["vin"]):
            self.assertNotIn(private, json.dumps(reports))

    def test_g_gateway_and_untrusted_hosts(self):
        host = "https://gric-g-api.geely.com"
        self.assertEqual(v.vehicle_host(host.upper() + ":443/"), host)
        self.assertEqual(v.vehicle_host(None), v.TSP)
        for invalid in (host + ".invalid", host + "@example.org", host + ":8080",
                        host + "/other", host.replace("https:", "http:")):
            with self.assertRaises(v.VehicleError):
                v.vehicle_host(invalid)
        client = v.Client()
        client.cars["g"] = dict(self.car, tspHost=host, engineType="ICE")
        with patch.object(v, "_identifier", return_value="test"), patch.object(
                v, "_send", return_value={"runningStatus":{"fuelLevel":45}}) as send:
            self.assertEqual(client.status("g")["values"][0], 45)
            self.assertEqual(send.call_args.args[0], host + v.STATUS)

    def test_emp_energy(self):
        data = {"runningStatus":{"fuelLevelPct":"16","fuelLevel":"13.6"},
                "bigdataVehicleStatus":{"meterDisplaySoc":27},
                "electricVehicleStatus":{"chargeLevel":27}}
        result = v.normalize(data, {"soc":1000})
        self.assertEqual(result["values"][:2], [16,27])
        self.assertEqual(result["fuelLiters"], 13.6)
        self.assertFalse(result["socSeparate"])
        data["bigdataVehicleStatus"]["meterDisplaySoc"] = 0
        self.assertEqual(v.normalize(data)["values"][1], 0)
        del data["bigdataVehicleStatus"]
        self.assertEqual(v.normalize(data)["values"][1], 27)
        self.assertIsNone(v.normalize({}, {"soc":1000})["values"][1])

    def test_battery_range(self):
        data = {"basic":{"distanceToEmpty":197}, "bigdataVehicleStatus":{"meterDisplaySoc":27}}
        self.assertIsNone(v.normalize(data)["batteryRangeKm"])
        data["electricVehicleStatus"] = {"distanceToEmptyOnBatteryOnly":"18"}
        self.assertEqual(v.normalize(data)["batteryRangeKm"], 18)
        data["bigdataVehicleStatus"]["distanceToEmptyOnBatteryOnly"] = 0
        self.assertEqual(v.normalize(data)["batteryRangeKm"], 0)
