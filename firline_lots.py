"""CrunchCo stock selection shared by the SCO REST endpoint and CSV preview."""

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

SNAPSHOT = "2026-12-11"
WAREHOUSE = "LOC-WARE-001"


def day(value):
    try:
        return date.fromisoformat((value or "")[:10]).isoformat()
    except (ValueError, TypeError):
        return ""


def units(value):
    try:
        q = Decimal(str(value))
        if q.is_finite() and q >= 0 and q == int(q):
            return int(q)
    except (ValueError, InvalidOperation):
        pass
    return None


def lot_tables(db):
    """IRIS Embedded Python queries only inventory and the item catalog."""
    items = [{"ID": str(row[0])} for row in db.exec("SELECT uid FROM SC_Data.Product")]
    rows = db.exec(
        "SELECT uid,siteLocationId,productId,quantity,quantityUom,"
        "TO_CHAR(expirationDate,'YYYY-MM-DD') FROM SC_Data.ProductInventory"
    )
    keys = ("id", "LocationId", "ProductId", "Quantity", "UoM", "ExpirationDate")
    return {
        "products": items,
        "productInventory": [
            dict(zip(keys, (str(v) if v is not None else "" for v in row))) for row in rows
        ],
    }


def fefo(tables, item, as_of=SNAPSHOT):
    if not isinstance(item, str) or not item or item not in {r["ID"] for r in tables["products"]}:
        raise ValueError("Supply an exact CrunchCo item ID, e.g. PART004")
    if day(as_of) != as_of or not SNAPSHOT <= as_of <= "2027-01-31":
        raise ValueError("Choose a date from 2026-12-11 through 2027-01-31")
    threshold = (date.fromisoformat(as_of) + timedelta(days=21)).isoformat()
    rows = []
    for row in tables["productInventory"]:
        if row["ProductId"] != item or row["LocationId"] != WAREHOUSE:
            continue
        expiry = day(row["ExpirationDate"])
        qty = units(row["Quantity"])
        if not expiry or not row["id"] or qty is None or row["UoM"].lower() != "each":
            reason = "unknown"
        elif not qty:
            reason = "empty"
        elif expiry <= as_of:
            reason = "expired"
        elif expiry <= threshold:
            reason = "too soon"
        else:
            reason = "eligible"
        rows.append(dict(id=row["id"], item=item, qty=qty, expiry=expiry, reason=reason))
    rows.sort(key=lambda r: (r["expiry"] or "9999", r["id"]))
    eligible = [r for r in rows if r["reason"] == "eligible"]
    return dict(
        item=item,
        asOf=as_of,
        after=threshold,
        lot=eligible[0] if eligible else None,
        available=sum(r["qty"] for r in eligible),
        lots=rows,
    )
