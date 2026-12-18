"""Reproducible CrunchCo metrics. All input dates are warehouse-local."""

import csv
import json
from collections import defaultdict
from pathlib import Path

from firline_lots import SNAPSHOT, WAREHOUSE, day, fefo as fefo, units

ROOT = Path(__file__).resolve().parent
DATA = ROOT / ".local" / "dataset"


def load_tables(folder=DATA):
    tables = {}
    for path in sorted(Path(folder).glob("*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as f:
            tables[path.stem] = list(csv.DictReader(f))
    if "productInventory" not in tables:
        raise RuntimeError("Missing snapshot. Run python setup.py data first.")
    return tables


def load_sco():
    from bridge import export

    return export()


def suppliers(tables, as_of=SNAPSHOT, basis="committed"):
    """One vote per mature PO. Never cover a short line with a different line's excess."""
    if basis not in {"committed", "requested"}:
        raise ValueError("Unknown date basis")
    cutoff = min(as_of, SNAPSHOT)
    headers = {h["ID"]: h for h in tables["supplyShipments"]}
    groups = defaultdict(list)
    receipts = defaultdict(list)
    for row in tables["purchaseOrderLines"]:
        if row["Status"] == "Active":
            groups[row["OrderId"]].append(row)
    seen = set()
    for link in tables["supplyShipmentLines"]:
        if link["ID"] in seen:
            raise ValueError("Duplicate receipt line")
        seen.add(link["ID"])
        receipts[link["OrderLineId"]].append(link)
    results = {s["ID"]: dict(id=s["ID"], name=s["Name"], orders=[]) for s in tables["suppliers"]}
    for po in tables["purchaseOrders"]:
        if po["PlacedDate"][:10] > cutoff or po["Status"] in ("Canceled", "Cancelled"):
            continue
        key = po["ID"]
        lines, promises, completions = [], set(), []
        invalid = not groups[key]
        for line in groups[key]:
            wanted = units(line["Quantity"])
            if not wanted or line["UoM"].lower() != "each":
                invalid = True
            moves = []
            for link in receipts[line["ID"]]:
                ship = headers.get(link["ShipmentId"])
                qty = units(link["Quantity"])
                if (
                    not ship
                    or link["OrderId"] != key
                    or ship["SupplierId"] != po["SupplierId"]
                    or link["ProductId"] != line["ProductId"]
                    or qty is None
                    or link["UoM"].lower() != "each"
                ):
                    invalid = True
                    continue
                promised = day(ship["CommittedDeliveryDate"])
                promises.add(promised)
                actual = day(ship["DeliveryDate"])
                arrived = bool(actual and actual <= cutoff and ship["Status"] == "Delivered")
                moves.append(
                    dict(
                        id=ship["ID"],
                        line=link["ID"],
                        qty=qty,
                        promised=promised,
                        actual=actual if arrived else "",
                        status=ship["Status"],
                    )
                )
            got, completion = 0, ""
            for event in sorted(moves, key=lambda m: m["actual"]):
                if event["actual"]:
                    got += event["qty"]
                    if wanted and got >= wanted and not completion:
                        completion = event["actual"]
            completions.append(completion)
            lines.append(
                dict(
                    id=line["ID"],
                    item=line["ProductId"],
                    ordered=wanted,
                    received=got,
                    completed=completion,
                    receipts=moves,
                )
            )
        promise = next(iter(promises)) if len(promises) == 1 else ""
        requested = day(po["RequestedDeliveryDate"])
        due = promise if basis == "committed" else requested
        completed = max(completions) if completions and all(completions) else ""
        received = sum(m["received"] for m in lines)
        if invalid:
            status = "unknown"
        elif not due:
            status = "undated"
        elif due > cutoff:
            status = "pending"
        elif completed:
            status = "on_time" if completed <= due else "late"
        else:
            status = "partial" if received else "missing"
        results[po["SupplierId"]]["orders"].append(
            dict(
                id=key,
                due=due,
                completed=completed,
                status=status,
                requested=requested,
                promised=promise,
                ordered=sum(m["ordered"] or 0 for m in lines),
                received=received,
                lines=lines,
                sourceStatus=po["Status"],
            )
        )
    for result in results.values():
        orders = result["orders"]
        counts = {
            s: sum(m["status"] == s for m in orders)
            for s in ("on_time", "late", "missing", "partial", "pending", "undated", "unknown")
        }
        total = sum(counts[k] for k in ("on_time", "late", "missing", "partial"))
        result.update(
            counts=counts,
            total=total,
            onTime=counts["on_time"],
            rate=round(100 * counts["on_time"] / total, 1) if total else None,
        )
        orders.sort(
            key=lambda m: (
                m["status"] not in ("late", "missing", "partial"),
                m["due"] or "9999",
                m["id"],
            )
        )
    return sorted(results.values(), key=lambda s: (s["rate"] is None, s["rate"] or 0, s["id"]))


def totals(rows):
    count = sum(s["total"] for s in rows)
    on_time = sum(s["onTime"] for s in rows)
    return dict(
        total=count, onTime=on_time, rate=round(100 * on_time / count, 1) if count else None
    )


if __name__ == "__main__":
    data = load_tables()
    for basis in ("committed", "requested"):
        summary = suppliers(data, basis=basis)
        print(basis, totals(summary))
        for s in summary:
            print(s["name"], s["rate"], s["counts"])
    print(json.dumps(fefo(data, "PART004")["lot"]))
