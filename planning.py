"""Dry-run allocation of the remaining CrunchCo sales lines against snapshot stock."""

from collections import Counter, defaultdict
from datetime import date, timedelta

from engine import SNAPSHOT, WAREHOUSE, day as _day, units


def _each(row):
    unit = row.get("UoM") or row.get("Unit of Measure") or ""
    return units(row.get("Quantity")) if unit.upper() == "EACH" else None


def _recipes(rows):
    recipes = defaultdict(Counter)
    invalid = set()
    for row in rows:
        product = row["ProductId"]
        if (row.get("Is Alternate") or "").upper() == "YES":
            continue
        quantity = _each(row)
        if not quantity or row.get("Parent Item Id") or not row["ItemId"]:
            invalid.add(product)
        else:
            recipes[product][row["ItemId"]] += quantity
    return {key: recipe for key, recipe in recipes.items() if key not in invalid}


def _dispatches(tables, cutoff, relevant):
    headers = {r["ID"]: r for r in tables["salesShipments"]}
    shipments = defaultdict(list)
    errors = {}
    seen = set()
    for row in tables["salesShipmentLines"]:
        order = row["OrderId"]
        if order not in relevant:
            continue
        shipment = row["ShipmentId"]
        header = headers.get(shipment)
        if not header:
            errors[order] = "Missing shipment header"
            continue
        if header["Status"] not in ("Delivered", "Shipped"):
            continue
        shipped = _day(header["ShipDate"])
        if shipped > cutoff:
            continue
        q = _each(row)
        if row["ID"] in seen:
            errors[order] = "Duplicate shipment line"
            continue
        if not shipped or q is None:
            errors[order] = "Unclear dispatch date or quantity"
            continue
        seen.add(row["ID"])
        shipments[order, row["OrderLineId"]].append(
            {
                "id": shipment,
                "date": shipped,
                "qty": q,
                "line": row["ID"],
                "item": row["ProductId"],
            }
        )
    return shipments, errors


def _demand(tables, as_of):
    cutoff = min(SNAPSHOT, as_of)
    headers = {
        row["ID"]: row
        for row in tables["salesOrders"]
        if row["Status"] in ("Open", "PartialShip") and _day(row["PlacedDate"]) <= cutoff
    }
    recipes = _recipes(tables["BOM"])
    names = {row["ID"]: row["Name"] for row in tables["customers"]}
    dispatches, errors = _dispatches(tables, cutoff, headers)
    by_order = defaultdict(list)
    active = set()
    for line in tables["salesOrderLines"]:
        if line["OrderId"] in headers and line["Status"] == "Active":
            by_order[line["OrderId"]].append(line)
            active.add((line["OrderId"], line["ID"]))
    for source in dispatches.keys() - active:
        errors[source[0]] = "Shipment does not match an active sales line"

    pending = []
    for key, order in headers.items():
        due = _day(order["CommittedShipDate"]) or _day(order["RequestShipDate"])
        reason = errors.get(key, "")
        lines = []
        needs = Counter()
        baskets = 0
        seen = set()
        for row in by_order[key]:
            product = row["ProductId"]
            line_id = row["ID"]
            history = dispatches.get((key, line_id), [])
            shipped = sum(part["qty"] for part in history)
            ordered = _each(row)
            if (
                ordered is None
                or ordered < shipped
                or line_id in seen
                or any(part["item"] != product for part in history)
            ):
                reason = "Inconsistent sales or shipment line"
                remaining = None
            else:
                remaining = ordered - shipped
            seen.add(line_id)
            lines.append(
                {
                    "id": line_id,
                    "item": product,
                    "ordered": ordered,
                    "shipped": shipped,
                    "remaining": remaining,
                    "shipments": history,
                }
            )
            if remaining:
                baskets += remaining
                if product not in recipes:
                    reason = f"Missing or unsupported recipe for {product}"
                for item, q in recipes.get(product, {}).items():
                    needs[item] += q * remaining

        if not lines:
            reason = "No active sales lines"
        if not baskets and not reason:
            continue  # Header may still say PartialShip after the final dispatch.
        if not due or not _day(order["PlacedDate"]):
            reason = "Missing placement or ship date"

        customer_id = order["CustomerId"]
        row = {
            "id": key,
            "customer": names.get(customer_id, customer_id),
            "customerId": customer_id,
            "status": order["Status"],
            "due": due,
            "ship": max(as_of, due) if due else "",
            "late": bool(due and due < as_of),
            "baskets": baskets,
        }
        pending.append((row, lines, dict(needs), reason))
    pending.sort(key=lambda p: (not p[0]["due"], p[0]["due"], p[0]["id"]))
    return pending


def _stock(rows):
    lots = defaultdict(list)
    seen = set()
    for lot in rows:
        if lot["LocationId"] != WAREHOUSE or not lot["id"]:
            continue
        key = lot["id"]
        if key in seen:
            raise ValueError("Duplicate inventory lot ID")
        seen.add(key)
        expiry = _day(lot["ExpirationDate"])
        qty = _each(lot)
        if expiry and qty:
            lots[lot["ProductId"]].append((expiry, key, qty))
    for group in lots.values():
        group.sort()
    return lots


def _allocate(pending, lots, hold="", rescue="", detail="", *, receipt=None):
    # Never mutate the supplied snapshot. An unfillable order reserves nothing.
    remaining = {key: q for group in lots.values() for _, key, q in group}
    orders = []
    selected = None
    supplement = {}
    for order, lines, needs, reason in pending:
        key = order["id"]
        available = {}
        short = {}
        picks = []
        state = "unknown"
        if not reason:
            cutoff = (date.fromisoformat(order["ship"]) + timedelta(days=21)).isoformat()
            for item, required in sorted(needs.items()):
                eligible = [
                    (expiry, lot)
                    for expiry, lot, _ in lots.get(item, ())
                    if expiry > cutoff and lot != hold and remaining[lot]
                ]
                available[item] = sum(remaining[lot] for _, lot in eligible)
                if available[item] < required:
                    short[item] = required - available[item]
                for expiry, lot in eligible:
                    take = min(required, remaining[lot])
                    picks.append({"item": item, "lot": lot, "qty": take, "expiry": expiry})
                    required -= take
                    if not required:
                        break
            if key == rescue:
                supplement, short = short, {}
            if short:
                state = "blocked"
                picks = []
            else:
                state = "ready"
                for pick in picks:
                    remaining[pick["lot"]] -= pick["qty"]
                    if receipt is not None and isinstance(pick["lot"], tuple):
                        # Count only committed picks. The last order using this
                        # item is the first one to fail if one less unit arrives.
                        receipt["minimum"][pick["item"]] += pick["qty"]
                        receipt["boundary"][pick["item"]] = key
                if key == rescue:
                    for item, qty in supplement.items():
                        picks.append({"item": item, "lot": "EXPEDITE", "qty": qty, "expiry": ""})
        orders.append({**order, "state": state, "short": short, "change": ""})
        if key == detail:
            selected = {
                "id": key,
                "lines": lines,
                "needs": needs,
                "available": available,
                "picks": picks,
                "reason": reason,
            }
    return orders, selected, supplement


def candidates(tables, as_of):
    """Only in-transit shipments whose ETA has arrived, never a forecast or a receipt."""
    names = {s["ID"]: s["Name"] for s in tables["suppliers"]}
    result = {}
    for h in tables["supplyShipments"]:
        eta = _day(h["ETA"])
        if (
            h["Status"] == "Shipped"
            and not h["DeliveryDate"]
            and h["DestinationId"] == WAREHOUSE
            and eta
            and eta <= as_of
            and _day(h["ShipDate"])
            and _day(h["ShipDate"]) <= SNAPSHOT
        ):
            result[h["ID"]] = dict(
                id=h["ID"],
                supplier=h["SupplierId"],
                name=names[h["SupplierId"]],
                eta=eta,
                cargo=Counter(),
                po=[],
            )
    bad = set()
    for line in tables["supplyShipmentLines"]:
        key = line["ShipmentId"]
        if key not in result:
            continue
        qty = _each(line)
        if qty is None or not line["ProductId"]:
            bad.add(key)
            continue
        trip = result[key]
        trip["cargo"][line["ProductId"]] += qty
        if line["OrderId"] not in trip["po"]:
            trip["po"].append(line["OrderId"])
    return {k: v for k, v in result.items() if k not in bad and sum(v["cargo"].values())}


def _with_delivery(lots, shipment, quantities=None):
    expanded = defaultdict(list, lots)
    for item, qty in (shipment["cargo"] if quantities is None else quantities).items():
        # Pick each test receipt last. A tuple key cannot clash with an actual lot ID.
        expanded[item] = [*lots.get(item, ()), ("9999-12-31", (item,), qty)]
    return expanded


def _quantities(cargo, text):
    """An explicit test receipt must cover the entire manifest, including zeros."""
    if text is None:
        return dict(cargo)
    result = {}
    for entry in text.split(","):
        item, _, count = entry.partition(":")
        if item not in cargo or item in result or not count.isascii() or not count.isdigit():
            raise ValueError("Provide one whole quantity per item in the shipment")
        if len(count) > len(str(cargo[item])) or int(count) > cargo[item]:
            raise ValueError("Quantity exceeds shipment amount")
        result[item] = int(count)
    if result.keys() != cargo.keys():
        raise ValueError("Include every item in the shipment")
    return result


def rank_calls(tables, as_of=SNAPSHOT):
    """One trip per run. Count both newly covered orders and downstream displacement."""
    pending, stock = _demand(tables, as_of), _stock(tables["productInventory"])
    base, _, _ = _allocate(pending, stock)
    ready = {o["id"] for o in base if o["state"] == "ready"}
    ranked = []
    for trip in candidates(tables, as_of).values():
        new, _, _ = _allocate(pending, _with_delivery(stock, trip))
        after = {o["id"] for o in new if o["state"] == "ready"}
        ranked.append(
            dict(
                trip,
                gained=len(after - ready),
                lost=len(ready - after),
                net=len(after) - len(ready),
            )
        )
    return sorted(ranked, key=lambda r: (-r["net"], r["lost"], r["eta"], r["id"]))


def plan(tables, as_of=SNAPSHOT, hold="", rescue="", detail="", arrival="", quantities=None):
    """Simulate a hold, targeted expedite or full/partial truck and drill down.

    The comparison for a rescue includes the same held lot on both sides.
    Without a rescue the comparison is against the unmodified snapshot plan.
    """
    if _day(as_of) != as_of or not SNAPSHOT <= as_of <= "2027-01-31":
        raise ValueError("Choose a date from 2026-12-11 through 2027-01-31")
    pending = _demand(tables, as_of)
    lots = _stock(tables["productInventory"])
    if hold and not any(
        row["id"] == hold and row["LocationId"] == WAREHOUSE for row in tables["productInventory"]
    ):
        raise ValueError("Unknown inventory lot")
    ids = {row["id"] for row, *_ in pending}
    if (detail and detail not in ids) or (rescue and rescue not in ids):
        raise ValueError("Unknown outstanding order")

    delivery = None
    if quantities is not None and not arrival:
        raise ValueError("Choose a shipment before setting quantities")
    if arrival:
        delivery = candidates(tables, as_of).get(arrival)
        if not delivery or hold or rescue:
            raise ValueError("Choose one eligible inbound shipment as a standalone scenario")
        cargo = delivery["cargo"]
        received = _quantities(cargo, quantities)
        # Full-load consumption is the minimum to preserve the same ready IDs.
        # Removing unused units changes no successful pick and cannot unblock a
        # skipped order. Removing a used unit breaks that item's last pick.
        delivery.update(quantities=received, minimum=dict.fromkeys(cargo, 0), boundary={})
        orders, selected, supplement = _allocate(
            pending, _with_delivery(lots, delivery), detail=detail, receipt=delivery
        )
        delivery["fullReady"] = sum(o["state"] == "ready" for o in orders)
        if received != dict(cargo):
            orders, selected, supplement = _allocate(
                pending, _with_delivery(lots, delivery, received), detail=detail
            )
        if selected:
            for pick in selected["picks"]:
                if isinstance(pick["lot"], tuple):
                    pick.update(lot="INBOUND " + arrival, expiry="")
    else:
        orders, selected, supplement = _allocate(pending, lots, hold, rescue, detail)
    if rescue and not supplement:
        raise ValueError("Expedite requires a blocked order")
    if hold or rescue or arrival:
        before, _, _ = _allocate(pending, lots, hold if rescue else "")
        for old, new in zip(before, orders):
            if old["state"] != new["state"]:
                new["change"] = "gained" if new["state"] == "ready" else "lost"

    bottlenecks = {}
    for order in orders:
        for item, qty in order["short"].items():
            entry = bottlenecks.setdefault(
                item,
                {
                    "item": item,
                    "first": order["due"],
                    "orders": 0,
                    "units": 0,
                },
            )
            entry["orders"] += 1
            entry["units"] += qty
    counts = Counter(row["state"] for row in orders)
    return {
        "open": len(orders),
        "ready": counts["ready"],
        "blocked": counts["blocked"],
        "unknown": counts["unknown"],
        "late": sum(row["late"] for row in orders),
        "baskets": sum(row["baskets"] for row in orders),
        "orders": orders,
        "bottlenecks": sorted(
            bottlenecks.values(), key=lambda b: (-b["orders"], b["first"], b["item"])
        ),
        "lost": [row["id"] for row in orders if row["change"] == "lost"],
        "gained": [row["id"] for row in orders if row["change"] == "gained"],
        "supplement": supplement,
        "detail": selected,
        "arrival": delivery,
    }
