import copy
import unittest
from collections import Counter, defaultdict
from unittest.mock import patch

import bridge
from engine import DATA, WAREHOUSE, fefo, load_tables, suppliers, totals
from planning import plan, rank_calls


def sample():
    return dict(
        suppliers=[dict(ID="S", Name="Bakery")],
        purchaseOrders=[
            dict(
                ID="P",
                SupplierId="S",
                PlacedDate="2026-12-01",
                Status="Open",
                RequestedDeliveryDate="2026-12-11",
            )
        ],
        purchaseOrderLines=[
            dict(ID="L", OrderId="P", ProductId="A", UoM="Each", Quantity="10", Status="Active")
        ],
        supplyShipments=[
            dict(
                ID=k,
                Status="Delivered",
                SupplierId="S",
                CommittedDeliveryDate="2026-12-10",
                DeliveryDate=d,
            )
            for k, d in [("X", "2026-12-09"), ("Y", "2026-12-11")]
        ],
        supplyShipmentLines=[
            dict(
                ID=k,
                OrderLineId="L",
                OrderId="P",
                ProductId="A",
                Quantity=str(q),
                UoM="Each",
                ShipmentId=k,
            )
            for k, q in [("X", 4), ("Y", 6)]
        ],
    )


class SupplierTest(unittest.TestCase):
    def setUp(self):
        self.t = sample()

    def score(self, status, basis="committed"):
        (s,) = suppliers(self.t, basis=basis)
        self.assertEqual(s["orders"][0]["status"], status)
        self.assertEqual(s["total"], int(status in {"on_time", "late", "partial", "missing"}))
        self.assertEqual(s["rate"], (100 if status == "on_time" else 0) if s["total"] else None)

    def test_split_receipt(self):
        self.score("late")
        self.score("on_time", "requested")
        self.t["supplyShipments"][1]["DeliveryDate"] = "2026-12-10"
        self.score("on_time")

    def test_ignore_future_and_in_transit(self):
        self.t["supplyShipments"][1]["DeliveryDate"] = "2026-12-12"
        self.score("partial")
        self.t["supplyShipments"][0]["Status"] = "Shipped"
        self.score("missing")

    def test_excess_cannot_cover_other_line(self):
        self.t["purchaseOrderLines"].append(dict(self.t["purchaseOrderLines"][0], ID="B"))
        self.t["supplyShipmentLines"][0]["Quantity"] = "20"
        self.score("partial")

    def test_dates_conflict_missing_future(self):
        self.t["supplyShipments"][0]["CommittedDeliveryDate"] = ""
        self.score("undated")
        self.t["supplyShipments"] = []
        self.t["supplyShipmentLines"] = []
        self.score("undated")
        self.score("missing", "requested")
        self.t["purchaseOrders"][0]["RequestedDeliveryDate"] = "2026-12-12"
        self.score("pending", "requested")

    def test_invalid_link_and_duplicate(self):
        self.t["supplyShipmentLines"][0]["OrderId"] = "elsewhere"
        self.score("unknown")
        self.t["supplyShipmentLines"] *= 2
        with self.assertRaises(ValueError):
            suppliers(self.t)


class LotTest(unittest.TestCase):
    def test_atelier_protocol_and_timeout(self):
        with patch.object(bridge, "HTTPConnection") as open_connection:
            client = open_connection.return_value
            resp = client.getresponse.return_value
            resp.status = 200
            resp.read.side_effect = [b'{"result":{"content":[{"UID":"id"}]}}', b'{"status":{}}']
            self.assertEqual(bridge.sql("SELECT uid FROM SC_Data.Product"), [{"uid": "id"}])
            client.request.assert_called_once()
            self.assertEqual(
                client.request.call_args.args[:2], ("POST", "/api/atelier/v1/SC/action/query")
            )
            self.assertEqual(bridge.sql("LOAD DATA FROM FILE 'test'"), [])
            open_connection.assert_called_with("127.0.0.1", 53843, timeout=630)
            self.assertEqual(client.close.call_count, 2)

    def setUp(self):
        self.t = {
            "products": [{"ID": "A"}, {"ID": "B"}],
            "productInventory": [
                dict(
                    id=k,
                    LocationId=WAREHOUSE,
                    ProductId="A",
                    Quantity=q,
                    UoM="Each",
                    ExpirationDate=d,
                )
                for k, q, d in [
                    ("Z", "1", "2027-01-02"),
                    ("A", "2", "2027-01-02"),
                    ("0", "1", "2027-01-01"),
                    ("3", "0", "2027-01-04"),
                    ("4", "2", "2026-12-11"),
                    ("5", "1", "bad"),
                ]
            ],
        }

    def test_policy_boundary_tie_and_nonpositive(self):
        r = fefo(self.t, "A")
        self.assertEqual((r["lot"]["id"], r["available"]), ("A", 3))
        self.assertEqual(
            {lot["id"]: lot["reason"] for lot in r["lots"]},
            {
                "A": "eligible",
                "Z": "eligible",
                "0": "too soon",
                "3": "empty",
                "4": "expired",
                "5": "unknown",
            },
        )
        self.assertIsNone(fefo(self.t, "A", "2026-12-12")["lot"])
        self.assertIsNone(fefo(self.t, "B")["lot"])

    def test_bad_input(self):
        for args in [
            ("",),
            ("unknown",),
            ("A", "2026-02-29"),
            ("A", "2026-12-10"),
            ("A", "2027-02-01"),
        ]:
            with self.assertRaises(ValueError):
                fefo(self.t, *args)


@unittest.skipUnless(
    (DATA / "suppliers.csv").exists(), "Run python setup.py data for snapshot checks"
)
class ReferenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = load_tables()

    def test_po_by_independent_deadline_ledger(self):
        # Count units received on or before each deadline, without using completion dates.
        header = {r["ID"]: r for r in self.t["supplyShipments"]}
        due = defaultdict(set)
        received = Counter()
        for row in self.t["supplyShipmentLines"]:
            shipment = header[row["ShipmentId"]]
            limit = shipment["CommittedDeliveryDate"][:10]
            due[row["OrderId"]].add(limit)
            if shipment["Status"] == "Delivered" and shipment["DeliveryDate"][:10] <= limit:
                received[row["OrderLineId"]] += int(row["Quantity"])
        incomplete = {
            row["OrderId"]
            for row in self.t["purchaseOrderLines"]
            if received[row["ID"]] < int(row["Quantity"])
        }
        cohort = {
            po
            for po, promises in due.items()
            if len(promises) == 1 and max(promises) <= "2026-12-11"
        }
        actual = suppliers(self.t)
        self.assertEqual(
            {p["id"] for s in actual for p in s["orders"] if p["status"] == "on_time"},
            cohort - incomplete,
        )
        self.assertEqual(totals(actual), dict(onTime=672, total=1277, rate=52.6))
        self.assertEqual(
            totals(suppliers(self.t, basis="requested")), dict(onTime=1006, total=1267, rate=79.4)
        )

    def test_ranking_vs_added_inventory(self):
        ranked = rank_calls(self.t)
        self.assertEqual(len(ranked), 56)
        self.assertEqual([t["net"] for t in ranked[:3]], [95, 95, 88])
        first = ranked[0]
        self.assertEqual(first["cargo"], {"PART001": 280, "PART003": 270})
        self.assertTrue(first["id"].startswith("5b2b1e26"))
        test = plan(self.t, arrival=first["id"])
        actual = copy.copy(self.t)
        actual["productInventory"] = self.t["productInventory"] + [
            dict(
                id=k,
                ProductId=k,
                LocationId=WAREHOUSE,
                UoM="Each",
                Quantity=q,
                ExpirationDate="2029-01-01",
            )
            for k, q in first["cargo"].items()
        ]
        self.assertEqual((test["ready"], len(test["gained"]), len(test["lost"])), (268, 104, 9))
        self.assertEqual(
            [r["short"] for r in test["orders"]], [r["short"] for r in plan(actual)["orders"]]
        )
        with self.assertRaises(ValueError):
            plan(self.t, arrival="not-in-transit")
        self.assertEqual(plan(self.t)["ready"], 173)

    def test_mapping_contract(self):
        # Check both location and item order, and reverse mapping across the pinned headers.
        meta = [
            {"table_name": n, "column_name": c}
            for n, cols in bridge.MODEL.values()
            for c in cols.split()
            if c != "-"
        ]
        with patch.object(bridge, "sql", return_value=meta):
            fields = {k: cols for k, n, cols in bridge.schema(self.t)}
        self.assertEqual(set(fields), set(self.t))
        self.assertEqual(sum(map(len, self.t.values())), 30938)
        self.assertEqual(fields["productInventory"]["LocationId"], "siteLocationId")
        self.assertEqual(fields["supplyShipmentLines"]["OrderLineId"], "purchaseOrderLineId")
        self.assertEqual(fields["supplyShipments"]["DeliveryDate"], "actualTimeOfArrival")
        self.assertEqual(bridge.staged(self.t["BOM"][0], fields["BOM"])[6], 0)
        self.assertEqual(fefo(self.t, "PART004")["lot"]["qty"], 93)
        with patch.object(
            bridge,
            "sql",
            return_value=meta
            + [{"table_name": "SupplyShipment", "column_name": "deliveredDateTime"}],
        ):
            self.assertEqual(
                dict((k, f) for k, _, f in bridge.schema(self.t))["supplyShipments"][
                    "DeliveryDate"
                ],
                "deliveredDateTime",
            )
