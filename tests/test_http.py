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
                high = client.sync()
                self.assertEqual(high["current"]["uid"], "FL-RH-W01")
                self.assertEqual(client.sync(), high)
                self.assertEqual(client.sync("outage")["current"], high["current"])
                self.assertTrue(client.error)
                self.assertEqual(client.sync(), high)
                for state in ["open", "open", "closed", "open"]:
                    self.assertEqual(client.sync("next")["current"]["status"], state)
                self.assertEqual(Climate(url, path / "log").sync(), client.view())
            self.assertTrue(client.sync()["error"])
            self.assertEqual(client.view()["current"]["uid"], "FL-RH-W05")

    def test_failed_native_sync_cannot_acknowledge(self):
        with tempfile.TemporaryDirectory(dir=DATA.parent if DATA.parent.exists() else ".") as tmp:
            path = Path(tmp)
            with running(server(("127.0.0.1", 0), path / "cursor")) as port:
                push = Mock(
                    side_effect=[RuntimeError("test"), dict(status="open", uid="FL-RH-W01")]
                )
                client = Climate(f"http://127.0.0.1:{port}", path / "log", push)
                self.assertIsNone(client.sync()["current"])
                self.assertEqual(client.sync("next")["current"]["reading"]["id"], "W01")


@unittest.skipUnless((DATA / "salesOrders.csv").exists(), "Run python setup.py data first")
class DeskHTTPTest(unittest.TestCase):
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
            request("/.local/dataset/products.csv", 404)
            request("/api/weather/next", 403, "POST")
            request("/api/board", 403, headers={"Host": "example.org"})
            self.assertEqual(request("/api/board", 200)["ready"], 173)
            self.assertEqual(request("/api/suppliers", 200)["totals"]["rate"], 52.6)
            tape = request("/data/harrisburg.json", 200)
            self.assertEqual(tape["rh"], [reading(i)["rh"] for i in range(36)])
            self.assertEqual(tape["intervalMinutes"], 30)
