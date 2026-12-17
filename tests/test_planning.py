"""Synthetic order flow tests. Run from the directory containing planning.py."""

import copy
import unittest
from collections import Counter, defaultdict
from datetime import date, timedelta
from random import Random

from engine import DATA, load_tables
from planning import plan, SNAPSHOT, WAREHOUSE


def _lot(key, item="C", qty=1, expiry="2027-01-31"):
    return {
        "id": key,
        "LocationId": WAREHOUSE,
        "ProductId": item,
        "ExpirationDate": expiry,
        "Quantity": str(qty),
        "UoM": "Each",
    }


def _fixture(*products):
    data = {
        "BOM": [
            {"ProductId": product, "ItemId": item, "Quantity": str(qty), "Unit of Measure": "EACH"}
            for product, recipe in [("Box", {"C": 1, "P": 1}), ("Tray", {"C": 2})]
            for item, qty in recipe.items()
        ],
        "salesOrders": [],
        "salesOrderLines": [],
        "salesShipments": [],
        "salesShipmentLines": [],
        "customers": [{"ID": "S", "Name": "Store"}],
        "productInventory": [_lot("Cookies"), _lot("Paper", "P")],
    }
    for n, product in enumerate(products):
        key = chr(ord("A") + n)
        data["salesOrders"].append(
            {
                "ID": key,
                "CustomerId": "S",
                "PlacedDate": "2026-12-07",
                "CommittedShipDate": SNAPSHOT,
                "RequestShipDate": "2026-12-09",
                "Status": "Open",
            }
        )
        data["salesOrderLines"].append(
            {
                "ID": key + "-10",
                "OrderId": key,
                "ProductId": product,
                "Status": "Active",
                "Quantity": "1",
                "UoM": "Each",
            }
        )
    return data


def _ship(data, key, qty, day=SNAPSHOT, status="Shipped"):
    data["salesOrders"][0]["Status"] = "PartialShip"
    data["salesShipments"].append({"ID": key, "ShipDate": day, "Status": status})
    data["salesShipmentLines"].append(
        {
            "ID": key + "-10",
            "ShipmentId": key,
            "OrderId": "A",
            "OrderLineId": "A-10",
            "Quantity": str(qty),
            "ProductId": "Box",
            "UoM": "Each",
        }
    )


class Allocation(unittest.TestCase):
    def test_dispatch_cutoff_and_completed_partial(self):
        data = _fixture("Box", "Box")
        data["salesOrderLines"][0]["Quantity"] = "3"
        _ship(data, "X", 1, status="Delivered")
        _ship(data, "Y", 1)
        _ship(data, "Z", 0)
        _ship(data, "Future", 1, "2026-12-12")
        _ship(data, "Plan", 1, status="Planned")
        result = plan(data, "2026-12-14", detail="A")
        self.assertEqual(result["baskets"], 2)
        line = result["detail"]["lines"][0]
        self.assertEqual((line["ordered"], line["shipped"], line["remaining"]), (3, 2, 1))
        self.assertEqual([s["id"] for s in line["shipments"]], ["X", "Y", "Z"])
        _ship(data, "Final", 1)
        self.assertEqual([o["id"] for o in plan(data)["orders"]], ["B"])

    def test_strict_window_priority_and_rollback(self):
        data = _fixture("Box", "Tray")
        data["salesOrders"][1]["CommittedShipDate"] = ""
        data["productInventory"].append(_lot("Exactly21", expiry="2027-01-01 23:59:59"))
        result = plan(data, detail="B")
        self.assertEqual(result["late"], 1)
        first, second = result["orders"]
        self.assertEqual((first["id"], first["ship"], first["short"]), ("B", SNAPSHOT, {"C": 1}))
        self.assertEqual(result["detail"]["picks"], [])
        self.assertEqual(second["state"], "ready")
        data["productInventory"][-1]["ExpirationDate"] = "2027-01-02"
        result = plan(data, detail="B")
        self.assertEqual([p["lot"] for p in result["detail"]["picks"]], ["Exactly21", "Cookies"])
        self.assertEqual(result["orders"][1]["short"], {"C": 1})

    def test_ship_date_ties_and_unusable_lots(self):
        data = _fixture("Tray", "Box")
        data["salesOrders"][1]["CommittedShipDate"] = "2026-12-12"
        data["productInventory"] = [
            _lot("y", expiry="2027-01-02"),
            _lot("x", expiry="2027-01-02"),
            _lot("a", expiry="2027-01-02"),
            _lot("b", qty="0"),
            _lot("c", qty="-1"),
            _lot("d", qty="0.5"),
            _lot("e", expiry=""),
            _lot("f", expiry="2026-12-01"),
            dict(_lot("g"), LocationId="OTHER"),
            _lot("P", "P", "23.0"),
        ]
        result = plan(data, detail="A")
        self.assertEqual(result["detail"]["available"], {"C": 3})
        self.assertEqual([p["lot"] for p in result["detail"]["picks"]], ["a", "x"])
        self.assertEqual(
            result["bottlenecks"],
            [
                {"item": "C", "first": "2026-12-12", "orders": 1, "units": 1},
            ],
        )

    def test_rescue_can_displace_later_order(self):
        data = _fixture("Tray", "Box")
        original = copy.deepcopy(data)
        result = plan(data, rescue="A", detail="A")
        self.assertEqual(result["lost"], ["B"])
        self.assertEqual(result["gained"], ["A"])
        self.assertEqual(result["supplement"], {"C": 1})
        self.assertEqual(result["detail"]["picks"][-1]["lot"], "EXPEDITE")
        self.assertEqual(data, original)
        self.assertEqual(plan(data, hold="Cookies")["lost"], ["B"])
        both = plan(data, hold="Cookies", rescue="A")
        self.assertEqual((both["supplement"], both["gained"], both["lost"]), ({"C": 2}, ["A"], []))

    def test_drop_and_reallocate(self):
        data = _fixture("Box", "Tray")
        data["productInventory"][0]["Quantity"] = "2"
        result = plan(data, hold="Paper")
        self.assertEqual((result["ready"], result["lost"], result["gained"]), (1, ["A"], ["B"]))
        data["productInventory"] = []
        self.assertEqual(plan(data, rescue="A")["supplement"], {"C": 1, "P": 1})

    def test_unknown_data_never_reserves_stock(self):
        for mutation in ["recipe", "header", "over", "duplicate", "orphan", "date", "unit"]:
            with self.subTest(mutation=mutation):
                data = _fixture("Box", "Box")
                if mutation == "recipe":
                    data["salesOrderLines"][0]["ProductId"] = "Mystery"
                elif mutation == "header":
                    _ship(data, "X", 1)
                    data["salesShipments"].clear()
                elif mutation == "over":
                    _ship(data, "X", 2)
                elif mutation == "duplicate":
                    _ship(data, "X", 0)
                    _ship(data, "X", 0)
                elif mutation == "orphan":
                    _ship(data, "X", 1)
                    data["salesShipmentLines"][0]["OrderLineId"] = "Oops"
                elif mutation == "date":
                    data["salesOrders"][0].update(CommittedShipDate="", RequestShipDate="invalid")
                elif mutation == "unit":
                    data["salesOrderLines"][0]["UoM"] = "Pallet"
                result = plan(data, detail="A")
                self.assertEqual((result["ready"], result["unknown"]), (1, 1))
                self.assertTrue(result["detail"]["reason"])
                self.assertEqual(result["detail"]["picks"], [])

    def test_reject_invalid_scenarios(self):
        data = _fixture("Box")
        for kwargs in (
            {"hold": "X"},
            {"detail": "X"},
            {"rescue": "X"},
            {"rescue": "A"},
            {"as_of": "2026-02-29"},
            {"as_of": "2026-12-10"},
            {"as_of": "2027-02-01"},
        ):
            with self.assertRaises(ValueError):
                plan(data, **kwargs)

    def test_order_independence_and_inventory_conservation(self):
        rng = Random(17)
        data = _fixture(*rng.choices(["Box", "Tray"], k=18))
        data["productInventory"] = [
            _lot(str(i), "C" if i % 3 else "P", rng.randint(0, 4)) for i in range(10)
        ]
        result = plan(data)
        for table in data.values():
            rng.shuffle(table)
        self.assertEqual(plan(data), result)
        allocated = Counter()
        for order in result["orders"]:
            d = plan(data, detail=order["id"])["detail"]
            material = Counter()
            for pick in d["picks"]:
                allocated[pick["lot"]] += pick["qty"]
                material[pick["item"]] += pick["qty"]
            self.assertEqual(material, d["needs"] if order["state"] == "ready" else {})
        for lot in data["productInventory"]:
            self.assertLessEqual(allocated[lot["id"]], int(lot["Quantity"]))


@unittest.skipUnless(
    (DATA / "salesOrders.csv").exists(), "Run python setup.py data to check CrunchCo"
)
class SnapshotReconciliation(unittest.TestCase):
    def test_first_shortfall(self):
        data = load_tables()
        result = plan(data)
        self.assertEqual((result["late"], result["unknown"], result["blocked"]), (82, 0, 331))
        self.assertTrue(all(row["state"] == "ready" for row in result["orders"] if row["late"]))
        first = next(row for row in result["orders"] if row["state"] == "blocked")
        self.assertEqual(first["id"], "de9a5575-66ce-4c5f-ba9e-02d317e45ac9")
        self.assertEqual(first["short"], {"PART001": 2})
        rescue = plan(data, rescue=first["id"], detail=first["id"])
        self.assertEqual(
            (rescue["ready"], rescue["lost"], rescue["gained"]), (174, [], [first["id"]])
        )
        self.assertEqual(rescue["supplement"], first["short"])
        self.assertEqual(sum(line["shipped"] for line in rescue["detail"]["lines"]), 2)

    def test_all_gaps_against_unit_ledger(self):
        """Independent calculation specific to the pinned snapshot, including two lot holds."""
        data = load_tables()
        # Start with every line, ignoring header status. All recorded shipments
        # in this snapshot already left the warehouse, even those still in transit.
        self.assertTrue(all(sh["ShipDate"][:10] <= SNAPSHOT for sh in data["salesShipments"]))
        lines = {r["ID"]: r for r in data["salesOrderLines"]}
        outstanding = {k: int(r["Quantity"]) for k, r in lines.items()}
        for move in data["salesShipmentLines"]:
            outstanding[move["OrderLineId"]] -= int(move["Quantity"])
        self.assertGreaterEqual(min(outstanding.values()), 0)
        self.assertEqual(sum(outstanding.values()), 916)
        demand = defaultdict(Counter)
        for key, qty in outstanding.items():
            if qty:
                line = lines[key]
                for comp in data["BOM"]:
                    if comp["ProductId"] == line["ProductId"]:
                        demand[line["OrderId"]][comp["ItemId"]] += qty * int(comp["Quantity"])
        schedule = sorted(
            (r["CommittedShipDate"], r["ID"]) for r in data["salesOrders"] if r["ID"] in demand
        )
        self.assertEqual(len(schedule), 504)
        for hold, ready, lost, gained in [
            ("", 173, 0, 0),
            ("179458b8-4e8d-4c9a-9d5d-e45fe68c8012", 170, 4, 1),
            ("7c6c1fec-05e8-4c04-864c-c1be8d6d942e", 162, 11, 0),
        ]:
            with self.subTest(hold=hold):
                # One stack entry per unit, including expired units. Discard the
                # short-dated ones as each simulated ship day arrives.
                stock = defaultdict(list)
                for lot in data["productInventory"]:
                    if lot["id"] != hold:
                        amount = int(float(lot["Quantity"]))
                        stock[lot["ProductId"]].extend([lot["ExpirationDate"][:10]] * amount)
                for stack in stock.values():
                    stack.sort(reverse=True)
                gaps = {}
                for due, key in schedule:
                    start = date.fromisoformat(max(due, SNAPSHOT))
                    limit = (start + timedelta(weeks=3)).isoformat()
                    gaps[key] = {}
                    for item, qty in demand[key].items():
                        stack = stock[item]
                        while stack and stack[-1] <= limit:
                            stack.pop()
                        if qty > len(stack):
                            gaps[key][item] = qty - len(stack)
                    if not gaps[key]:
                        for item, qty in demand[key].items():
                            del stock[item][-qty:]
                result = plan(data, hold=hold)
                self.assertEqual(gaps, {r["id"]: r["short"] for r in result["orders"]})
                self.assertEqual(
                    (result["ready"], len(result["lost"]), len(result["gained"])),
                    (ready, lost, gained),
                )


if __name__ == "__main__":
    unittest.main()
