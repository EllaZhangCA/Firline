"""Adapter for one fresh local SCO namespace. No shell, remote URL or user SQL input."""

import base64
import csv
import json
import os
import subprocess
from http.client import HTTPConnection, HTTPException
import time
from urllib.parse import urlencode, quote

from engine import ROOT, load_tables, suppliers, totals, fefo
from firline_lots import lot_tables as lot_tables  # Also used by the 1.0 REST class.

# Ordered by dependency. Names correspond to the contest files, not row IDs.
MODEL = {
    "locations": (
        "Location",
        "uid name type status street city stateProvince country postalCode coordinates",
    ),
    "carriers": ("Carrier", "uid name type status"),
    "customers": ("Customer", "uid name type status primaryLocationId"),
    "suppliers": ("Supplier", "uid name type status primaryLocationId"),
    "products": ("Product", "uid name type productBrand productCategory productFamily -"),
    "BOM": (
        "BOM",
        "uid productId itemId parentItemId quantity unitOfMeasure isAlternate substituteFor",
    ),
    "inventoryThresholds": (
        "InventoryThreshold",
        "uid siteLocationId productId quantityUpperThreshold quantityLowerThreshold",
    ),
    "productInventory": (
        "ProductInventory",
        "uid siteLocationId productId quantity quantityUom expirationDate",
    ),
    "demandPlan": (
        "DemandPlan",
        "uid productId locationId startDate timeFrameDays quantity quantityUom",
    ),
}
for order, shipment, owner in [
    ("purchase", "supply", "supplierId"),
    ("sales", "sales", "customerId"),
]:
    o, s = order + "Order", shipment + "Shipment"
    MODEL[o + "s"] = (
        o[0].upper() + o[1:],
        f"uid {owner} orderStatus "
        + ("- " if order == "sales" else "")
        + "orderPlacedDate shipToLocationId orderValue orderCurrency requestedShipDate requestedDeliveryDate"
        + (" committedShipDate committedDeliveryDate" if order == "sales" else ""),
    )
    MODEL[o + "Lines"] = (
        MODEL[o + "s"][0] + "Line",
        f"uid {o}Id lineNumber productId quantity unitOfMeasure status value valueCurrency",
    )
    MODEL[s + "s"] = (
        s[0].upper() + s[1:],
        f"uid {owner} status carrierId originLocationId destinationLocationId "
        "actualShipDate estimatedTimeOfArrival actualTimeOfArrival requestedTimeOfArrival committedTimeOfArrival - -",
    )
    MODEL[s + "Lines"] = (
        MODEL[s + "s"][0] + "Line",
        f"uid {s}Id lineNumber {o}LineId {o}Id {o}LineNumber productId quantityShipped unitOfMeasure",
    )


def http(path, body=None):
    auth = os.getenv("SCO_USER", "SuperUser") + ":" + os.getenv("SCO_PASSWORD", "SYS")
    loading = body and body.get("query", "").startswith("LOAD DATA")
    client = HTTPConnection("127.0.0.1", int(os.getenv("FIRLINE_GATEWAY_PORT", "53843")), timeout=630 if loading else 35)
    try:
        client.request(
            "POST" if body else "GET",
            path,
            json.dumps(body).encode() if body else None,
            {
                "Authorization": "Basic " + base64.b64encode(auth.encode()).decode(),
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        response = client.getresponse()
        if response.status != 200:
            raise RuntimeError(
                f"Local SCO {path} returned {response.status}: {response.read(250)!r}"
            )
        return json.load(response)
    finally:
        client.close()


def sql(statement):
    result = http("/api/atelier/v1/SC/action/query", {"query": statement, "parameters": []})
    if result.get("status", {}).get("errors"):
        raise RuntimeError(result["status"]["errors"])
    rows = (result.get("result") or {}).get("content") or []
    return [{k.lower(): v for k, v in r.items()} for r in rows]


def schema(tables):
    meta = sql(
        "SELECT TABLE_NAME, COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE UPPER(TABLE_SCHEMA)='SC_DATA'"
    )
    installed = {
        (r["table_name"].strip().lower(), r["column_name"].strip().lower()): r[
            "column_name"
        ].strip()
        for r in meta
    }
    for key, (table, names) in MODEL.items():
        fields = dict(zip(tables[key][0], names.split(), strict=True))
        if "DeliveryDate" in fields and (table.lower(), "delivereddatetime") in installed:
            fields["DeliveryDate"] = "deliveredDateTime"
        if key == "demandPlan" and ("demandplan", "quantityuom") not in installed:
            fields["QuantityUOM"] = "-"
        yield (
            key,
            table,
            {f: installed[table.lower(), c.lower()] for f, c in fields.items() if c != "-"},
        )


def staged(row, fields):
    return [
        int(row[f].upper() in {"YES", "TRUE", "1"}) if f == "Is Alternate" else row[f]
        for f in fields
    ]


def load():
    tables = load_tables()
    folder = ROOT / ".local" / "mapped"
    folder.mkdir(exist_ok=True)
    for key, table, fields in list(schema(tables)):
        target = f'SC_Data."{table}"'
        query = f'SELECT "uid" AS sourceKey FROM {target}'
        existing = {r["sourcekey"] for r in sql(query)}
        ids = {next(iter(row.values())) for row in tables[key]}
        if existing - ids:
            raise RuntimeError(f"Unexpected rows in {target}. Use a fresh Firline Compose project.")
        if ids != existing:
            path = folder / (key + ".csv")
            with path.open("w", newline="", encoding="utf-8") as f:
                out = csv.writer(f, lineterminator="\n")
                out.writerow(fields.values())
                out.writerows(
                    staged(row, fields)
                    for row in tables[key]
                    if next(iter(row.values())) not in existing
                )
            cols = ",".join(f'"{c}"' for c in fields.values())
            sql(
                f"LOAD DATA FROM FILE '/app/.local/mapped/{key}.csv' INTO {target}({cols}) "
                f"VALUES ({cols}) " + 'USING {"from":{"file":{"header":"1"}}}'
            )
            if ids != {r["sourcekey"] for r in sql(query)}:
                detail = sql("SELECT TOP 1 ID AS diag FROM %SQL_Diag.Result ORDER BY ID DESC")
                if detail:
                    print(
                        sql(
                            "SELECT TOP 5 message AS reason FROM %SQL_Diag.Message WHERE diagResult="
                            + str(int(detail[0]["diag"]))
                            + " ORDER BY %ID"
                        )
                    )
                raise RuntimeError(f"Load incomplete: {table}. Inspect %SQL_Diag.Message in SC.")
        print(f"Checked {len(ids):5} IDs in {target}", flush=True)


def export():
    """Use CSV headers solely as a crosswalk. Every returned record comes from SC_Data."""
    result = {}
    for key, table, fields in schema(load_tables()):
        cols = []
        for i, (field, col) in enumerate(fields.items()):
            expr = f'"{col}"'
            if "Date" in field or field == "ETA":
                expr = f"TO_CHAR({expr},'YYYY-MM-DD')"
            cols.append(f"{expr} AS c{i}")
        rows = sql(f'SELECT {",".join(cols)} FROM SC_Data."{table}" ORDER BY "uid"')
        result[key] = [
            {f: "" if row[f"c{i}"] is None else str(row[f"c{i}"]) for i, f in enumerate(fields)}
            for row in rows
        ]
        if not rows:
            raise RuntimeError(f"No records from {table}")
    return result


def lot_api(item, day):
    return http("/firline/lots/" + quote(item, safe="") + "?" + urlencode({"asOf": day}))


def session(namespace, lines, marker):
    cmd = ["docker", "compose", "exec", "-T", "sco", "iris", "session", "IRIS", "-U", namespace]
    p = subprocess.run(
        cmd, cwd=ROOT, input=(lines + "\nhalt\n").encode(), capture_output=True, timeout=180
    )
    if p.returncode or marker.encode() not in p.stdout:
        raise RuntimeError((p.stdout + p.stderr).decode("utf-8", "replace")[-2400:])


def install():
    from native.install import install as install_native

    subprocess.run(["docker", "compose", "up", "-d"], cwd=ROOT, check=True)
    for attempt in range(60):
        try:
            session("SC", 'write "FIRLINE","-STARTED",!', "FIRLINE-STARTED")
            break
        except RuntimeError:
            if attempt == 59:
                raise
            time.sleep(3)
    # Clear first-login password expiry only for these isolated CE demo accounts.
    session(
        "%SYS",
        """set sc=##class(Security.Users).UnExpireUserPasswords("SuperUser,CSPSystem",.count)
if sc write "FIRLINE","-ACCOUNT",!""",
        "FIRLINE-ACCOUNT",
    )
    for attempt in range(30):
        try:
            sql("SELECT TOP 1 uid FROM SC_Data.ProductInventory")
            break
        except (OSError, ValueError, RuntimeError, HTTPException):
            if attempt == 29:
                raise
            time.sleep(2)
    load()
    print(
        "First SCO business result",
        sql(
            "SELECT uid, quantity, expirationDate FROM SC_Data.ProductInventory "
            "WHERE productId='PART004' ORDER BY expirationDate"
        ),
    )
    session(
        "SC",
        """set sc=$SYSTEM.OBJ.Load("/app/iris/Firline/LotAPI.cls","ck")
if sc write "FIRLINE","-COMPILED",!""",
        "FIRLINE-COMPILED",
    )
    session(
        "%SYS",
        """set name="/firline",p("NameSpace")="SC",p("DispatchClass")="Firline.LotAPI",p("AutheEnabled")=32,p("Enabled")=1
set sc=$select(##class(Security.Applications).Exists(name):##class(Security.Applications).Modify(name,.p),1:##class(Security.Applications).Create(name,.p))
if sc write "FIRLINE","-REST",!""",
        "FIRLINE-REST",
    )
    install_native()


def verify():
    from native.install import verify as verify_native
    from planning import plan

    source, loaded = load_tables(), export()
    for key in MODEL:
        if len(source[key]) != len(loaded[key]):
            raise RuntimeError("Row count mismatch: " + key)
    if totals(suppliers(loaded)) != totals(suppliers(source)):
        raise RuntimeError("SCO supplier totals differ")
    for item in ("PART004", "PART001", "PROD001"):
        expected = fefo(source, item)
        if lot_api(item, "2026-12-11") != expected:
            raise RuntimeError("IRIS REST FEFO mismatch: " + item)
    if plan(loaded)["orders"] != plan(source)["orders"]:
        raise RuntimeError("Allocation differs from snapshot")
    from planning import rank_calls

    truck = rank_calls(loaded)[0]["id"]
    full = plan(loaded, arrival=truck)
    for qty, count in [(228, 267), (229, 268)]:
        opts = dict(arrival=truck, quantities=f"PART001:{qty},PART003:0")
        test = plan(loaded, **opts)
        if test["ready"] != count or test["orders"] != plan(source, **opts)["orders"]:
            raise RuntimeError("Partial receipt mismatch")
    if test["gained"] != full["gained"] or test["lost"] != full["lost"]:
        raise RuntimeError("Smallest shipment changed the covered orders")
    print("Verified 228 / 229 packs, 267 / 268 ready and the same nine displaced at 229.")
    verify_native()
    print("Verified SCO rows, supplier totals, allocations, IRIS REST lots and native analytics.")
