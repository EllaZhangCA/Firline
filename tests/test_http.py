from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
from threading import Thread
import unittest
from unittest.mock import Mock

from climate import Climate, apply
from engine import DATA, load_tables
from run import Desk, handler, native_delivery
from weather import reading, server


@contextmanager
def running(http):
    thread = Thread(target=http.serve_forever, args=(0.03,), daemon=True)
    thread.start()
    try:
        yield http.server_port
    finally:
        http.shutdown()
        http.server_close()
        thread.join()


class DeliveryTest(unittest.TestCase):
    def test_scbi_cohort_must_match_even_with_same_display_percentage(self):
        receipt = dict(id="S1", total=1277, onTime=672, rate=52.6, orders=["PO1"])
        metric = dict(label="S1", value=53, rate=52.6, details=dict(rawValue=672, baseValue=1277))
        measured = dict(suppliers=[metric], total=metric)
        rows, summary = native_delivery([receipt], measured)
        self.assertEqual(summary, dict(onTime=672, total=1277, rate=52.6))
        self.assertEqual(rows[0]["orders"], ["PO1"])
        metric["details"]["baseValue"] = 1278
        with self.assertRaisesRegex(RuntimeError, "disagrees"):
            native_delivery([receipt], measured)
        with self.assertRaisesRegex(RuntimeError, "supplier list"):
            native_delivery([receipt], dict(suppliers=[], total=metric))


class ClimateTest(unittest.TestCase):
    def test_high_equal_and_low_equal(self):
        history = []
        for index, value in enumerate([74, 75, 70, 69, 79]):
            history = apply(history, dict(reading(index), rh=value))
        self.assertEqual(
            [o["status"] for o in history], ["clear", "open", "open", "closed", "open"]
        )
        self.assertEqual(len({o["uid"] for o in history if o["uid"]}), 2)
        for bad in (
            reading(0),
            dict(reading(4), rh=22),
            dict(reading(5), rh=True),
            dict(reading(5), simulated=False),
        ):
            with self.assertRaises(ValueError):
                apply(history, bad)

    def test_local_weather_service_and_restart(self):
        with tempfile.TemporaryDirectory(dir=DATA.parent if DATA.parent.exists() else ".") as tmp:
            path = Path(tmp)
            with running(server(("127.0.0.1", 0), path / "cursor")) as port:
                url = f"http://127.0.0.1:{port}"
                client = Climate(url, path / "log")
                self.assertIsNone(client.view()["health"]["failureRate"])
                high = client.sync()
                self.assertEqual(high["current"]["uid"], "FL-RH-W01")
                repeat = client.sync()
                self.assertEqual(repeat["history"], high["history"])
                self.assertEqual(repeat["health"]["attempts"], 2)
                outage = client.sync("outage")
                self.assertEqual(outage["current"], high["current"])
                self.assertEqual(outage["health"]["lastSuccess"], repeat["health"]["lastSuccess"])
                self.assertEqual(outage["health"]["failureRate"], 33.3)
                self.assertEqual(outage["health"]["categories"], {"unavailable": 1, "invalid": 0, "sync": 0})
                self.assertTrue(client.error)
                retry = client.sync()
                self.assertEqual(retry["current"], high["current"])
                self.assertEqual(retry["health"]["lastOutcome"], "ok")
                self.assertEqual(retry["health"]["lastFailure"], outage["health"]["lastFailure"])
                self.assertEqual(retry["health"]["failureRate"], 25.0)
                for state in ["open", "open", "closed", "open"]:
                    self.assertEqual(client.sync("next")["current"]["status"], state)
                restarted = Climate(url, path / "log")
                self.assertEqual(restarted.view(), client.view())
                self.assertEqual(restarted.sync()["health"]["attempts"], 9)
            self.assertTrue(client.sync()["error"])
            self.assertEqual(client.view()["current"]["uid"], "FL-RH-W05")

    def test_invalid_and_unavailable_are_separate(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory(dir=DATA.parent if DATA.parent.exists() else ".") as tmp:
            path = Path(tmp)
            with running(server(("127.0.0.1", 0), path / "cursor")) as port:
                client = Climate(f"http://127.0.0.1:{port}", path / "log")
                with patch("climate.urlopen") as request:
                    request.return_value.__enter__.return_value.read.return_value = b"bad weather"
                    self.assertIsNone(client.sync()["current"])
                client.sync("outage")
                status = client.sync()
                self.assertEqual(status["health"]["categories"], {"unavailable": 1, "invalid": 1, "sync": 0})
                self.assertEqual(status["health"]["failureRate"], 66.7)
                self.assertEqual(status["current"]["uid"], "FL-RH-W01")

    def test_check_retry_survives_restart_without_a_second_incident(self):
        from climate import health
        with tempfile.TemporaryDirectory(dir=DATA.parent if DATA.parent.exists() else ".") as tmp:
            path = Path(tmp)
            with running(server(("127.0.0.1", 0), path / "cursor")) as port:
                url = f"http://127.0.0.1:{port}"
                log = path / "log"
                sink = Mock(side_effect=RuntimeError("offline"))
                client = Climate(url, log, telemetry=sink)
                with self.assertLogs("firline", "WARNING"):
                    status = client.sync()
                self.assertTrue(status["health"]["stale"])
                item = sink.call_args.args[0][0]
                self.assertEqual(set(item), {"key", "outcome", "at"})
                self.assertTrue(item["at"].endswith("Z"))
                self.assertEqual(status["current"]["uid"], "FL-RH-W01")
                recovered = Mock(return_value=health("SCO", attempts=2, last="ok"))
                replay = Climate(url, log, telemetry=recovered)
                result = replay.sync()
                batch = recovered.call_args.args[0]
                self.assertEqual(batch[0], item)
                self.assertNotEqual(batch[1]["key"], item["key"])
                self.assertEqual(result["history"], status["history"])
                self.assertFalse(result["health"]["stale"])
                self.assertEqual(Climate(url, log, telemetry=sink).pending, [])

    def test_failed_native_sync_cannot_acknowledge(self):
        with tempfile.TemporaryDirectory(dir=DATA.parent if DATA.parent.exists() else ".") as tmp:
            path = Path(tmp)
            with running(server(("127.0.0.1", 0), path / "cursor")) as port:
                push = Mock(
                    side_effect=[RuntimeError("test"), dict(status="open", uid="FL-RH-W01")]
                )
                client = Climate(f"http://127.0.0.1:{port}", path / "log", push)
                self.assertIsNone(client.sync()["current"])
                self.assertEqual(client.view()["health"]["categories"]["sync"], 1)
                self.assertEqual(client.sync("next")["current"]["reading"]["id"], "W01")


@unittest.skipUnless((DATA / "salesOrders.csv").exists(), "Run python setup.py data first")
class DeskHTTPTest(unittest.TestCase):
    def test_bi_requires_sco_and_keeps_scenarios_separate(self):
        desk = Desk(load_tables(), Mock(view=lambda: {}))
        with self.assertRaisesRegex(ValueError, "SCO"):
            desk.read("/api/bi", {})
        desk.sco = True  # Test row mapping with the offline fixture.
        rows = desk.read("/api/bi", {})
        self.assertEqual(len(rows), 56)
        self.assertEqual(len({r["Shipment"] for r in rows}), len(rows))
        self.assertEqual(rows[0]["Shipment"], "5b2b1e26")
        self.assertTrue(all(r["Net"] == r["Gained"] - r["Displaced"] for r in rows))
        first_safe = next(r for r in rows if r["Risk"] == "No displacement")
        self.assertEqual((first_safe["Shipment"], first_safe["Net"]), ("a91f55ee", 58))

    def test_local_http_contract(self):
        desk = Desk(load_tables(), Mock(view=lambda: {}))
        with running(ThreadingHTTPServer(("127.0.0.1", 0), handler(desk))) as port:

            def request(path, status, method="GET", headers=None):
                with self.subTest(path=path, status=status):
                    c = HTTPConnection("127.0.0.1", port, timeout=4)
                    try:
                        c.request(method, path, headers=headers or {})
                        r = c.getresponse()
                        self.assertEqual(r.status, status)
                        return json.load(r)
                    finally:
                        c.close()

            self.assertEqual(request("/api/lots?item=PART004", 200)["lot"]["expiry"], "2027-01-04")
            self.assertIsNone(request("/api/lots?item=PROD001", 200)["lot"])
            for q in (
                "",
                "?item=BAD",
                "?item=PART001&item=PART002",
                "?item=PART001&asOf=2026-11-01",
            ):
                request("/api/lots" + q, 400)
            request("/api/board?hold=BAD", 400)
            trip = request("/api/calls", 200)[0]["id"]
            path = "/api/board?arrival=" + trip + "&quantities="
            for invalid in ("", "PART001:229", "PART001:281,PART003:0",
                            "PART001:1,PART001:3,PART003:0", "PART001:-1,PART003:1"):
                request(path + invalid, 400)
            request("/api/board?quantities=PART001:229,PART003:0", 400)
            full = request("/api/board?arrival=" + trip, 200)
            small = request(path + "PART001:229,PART003:0", 200)
            less = request(path + "PART001:228,PART003:0", 200)
            self.assertEqual(small["gained"], full["gained"])
            self.assertEqual(small["lost"], full["lost"])
            self.assertEqual((full["ready"], small["ready"], less["ready"]), (268, 268, 267))
            order, = set(small["gained"]) - set(less["gained"])
            self.assertTrue(order.startswith("81e74160"))
            detail = request(path + "PART001:228,PART003:0&detail=" + order, 200)
            self.assertEqual(detail["detail"]["id"], order)
            self.assertEqual(detail["ready"], 267)
            request("/.local/dataset/products.csv", 404)
            request("/api/weather/next", 403, "POST")
            request("/api/board", 403, headers={"Host": "example.org"})
            self.assertEqual(request("/api/board", 200)["ready"], 173)
            self.assertEqual(request("/api/suppliers", 200)["totals"]["rate"], 52.6)
            tape = request("/data/harrisburg.json", 200)
            self.assertEqual(tape["rh"], [reading(i)["rh"] for i in range(36)])
            self.assertEqual(tape["intervalMinutes"], 30)
