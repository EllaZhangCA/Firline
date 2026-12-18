"""Install the native dashboard and reconcile the external replay with SCO.

Run with 'python -m native.install' from the application directory after SC_Data
has been loaded. Only the local Firline Compose instance is a supported target.
"""

import base64
from datetime import datetime
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile
from threading import Lock

from climate import ERRORS, check_event, health
from engine import ROOT, SNAPSHOT, WAREHOUSE, fefo, load_sco, suppliers, totals

CONFIG = Path(__file__).with_name("kpis.json")
WRITE_LOCK = Lock()
KPI_PATH = "/scbi/v1/kpi"
ISSUES = "/scdata/v1/issues"


def facts(tables):
    """Derive a small, auditable fact stream from the SCO export."""
    for supplier in suppliers(tables, SNAPSHOT):
        for po in supplier["orders"]:
            if po["status"] in {"on_time", "late", "missing", "partial"}:
                yield dict(
                    kind="po",
                    id=po["id"],
                    supplier=supplier["id"],
                    label=supplier["name"],
                    due=po["due"],
                    completed=po["completed"],
                    outcome=po["status"],
                )
    for sku in sorted({lot["ProductId"] for lot in tables["productInventory"]}):
        for lot in fefo(tables, sku, SNAPSHOT)["lots"]:
            if lot["qty"] is None or not lot["id"]:
                raise ValueError("Cannot model lot with missing UID or quantity")
            yield dict(
                kind="lot",
                id=lot["id"],
                sku=sku,
                expires=lot["expiry"],
                units=lot["qty"],
                held=0 if lot["reason"] == "eligible" else lot["qty"],
            )


def _session(expression):
    # Only fixed class names, temporary filenames and base64 payloads enter this command.
    script = f"""set sc=0
set sc={expression}
if $System.Status.IsError(sc) do $System.Status.DisplayError(sc)
if $System.Status.IsOK(sc) write !,"FL_NATIVE_OK",!
halt
"""
    result = subprocess.run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "sco",
            "iris",
            "session",
            "IRIS",
            "-U",
            "SC",
        ],
        input=script.encode("ascii"),
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=180,
    )
    output = result.stdout.decode("utf-8", "replace").splitlines()
    if result.returncode or "FL_NATIVE_OK" not in output:
        raise RuntimeError("SC session failed.\n" + "\n".join(output[-25:]))
    return output


def _api(path, method="GET", body=None, missing_ok=False):
    # Never follow redirects or pass the local demo credentials through an HTTP proxy.
    user, password = (
        os.getenv("SCO_USER", "SuperUser"),
        os.getenv("SCO_PASSWORD", "SYS"),
    )
    auth = base64.b64encode(f"{user}:{password}".encode()).decode()
    client = http.client.HTTPConnection("127.0.0.1", int(os.getenv("FIRLINE_GATEWAY_PORT", "53843")), timeout=35)
    try:
        payload = None if body is None else json.dumps(body).encode()
        client.request(
            method,
            "/api/SC" + path,
            payload,
            {
                "Authorization": "Basic " + auth,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        response = client.getresponse()
        raw = response.read()
        if missing_ok and response.status == 404:
            return None
        if not 200 <= response.status < 300:
            raise RuntimeError(
                f"SCO {method} {path} returned {response.status}: {raw[:300]!r}"
            )
        if not raw.strip():
            return None
        value = json.loads(raw)
        if isinstance(value, dict) and (
            value.get("Status") == "Error" or value.get("errors")
        ):
            raise RuntimeError(f"SCO {path}: {str(value)[:300]}")
        return value
    finally:
        client.close()


def _definitions():
    for definition in json.loads(CONFIG.read_text(encoding="utf-8")):
        base = KPI_PATH + "/definitions"
        path = base + "/" + definition["name"]
        existing = _api(path, missing_ok=True)
        if existing:
            if (
                existing.get("deepseeKpiSpec", {}).get("cube")
                != definition["deepseeKpiSpec"]["cube"]
            ):
                raise RuntimeError("KPI name collision: " + definition["name"])
            _api(path, "PUT", definition)
        else:
            _api(base, "POST", definition)


def _values(query):
    values = _api(KPI_PATH + "/values/" + query)["values"]
    if not values:
        raise RuntimeError("Empty SCBI result for " + query)
    return values


def _scalar(name):
    result = _values(name)
    if len(result) != 1 or result[0].get("value") is None:
        raise RuntimeError("Expected a single non-null SCBI result for " + name)
    return float(result[0]["value"])


def _delivery(row):
    """SCBI displays integer percentages. Keep that display and the exact counts."""
    details = row["details"]
    hits, due = details["rawValue"], details["baseValue"]
    return dict(row, rate=round(100 * hits / due, 1) if due else None)


def kpis():
    """Read measured SCBI values. No fallback to calculated preview data."""
    return {
        "suppliers": [
            _delivery(row) for row in _values("FirlineOTD?expandDimension=supplier")
        ],
        "total": _delivery(_values("FirlineOTD")[0]),
        "humidity": _scalar("FirlineRH"),
    }


def _observation(reading):
    identifier, stamp, rh = (reading[key] for key in ("id", "at", "rh"))
    if (
        not isinstance(identifier, str)
        or not re.fullmatch(r"[a-zA-Z0-9_-]{1,32}", identifier)
        or reading["location"] != WAREHOUSE
        or reading["simulated"] is not True
        or type(rh) not in (int, float)
        or not 0 <= rh <= 100
        or not isinstance(stamp, str)
        or len(stamp) != 19
        or datetime.fromisoformat(stamp).isoformat() != stamp
    ):
        raise ValueError("Invalid simulated warehouse observation")
    data = dict(id=identifier, location=WAREHOUSE, at=stamp, rh=rh, simulated=True)
    encoded = base64.b64encode(json.dumps(data).encode()).decode()
    output = _session(f'##class(Firline.WeatherService).Ingest("{encoded}")')
    lines = [
        line.removeprefix("FL_OBS=") for line in output if line.startswith("FL_OBS=")
    ]
    if len(lines) != 1:
        raise RuntimeError("No unique weather receipt from SC production")
    return json.loads(lines[0])


def _reconcile(event, rh):
    """Confirm issue state by read-back even after HTTP 200. Never reopen an old incident."""
    uid, target = event["uid"], event["status"]
    if target == "clear" and rh < 75 and not uid:
        return
    if (
        not re.fullmatch(r"FL-RH-[a-zA-Z0-9_-]{1,32}", uid)
        or target not in ("open", "closed")
        or (target == "open" and rh < 70)
        or (target == "closed" and rh >= 70)
    ):
        raise RuntimeError("Inconsistent humidity incident")
    path = ISSUES + "/" + uid
    current = _api(path, missing_ok=True)
    if current and (
        current.get("impactedObjectId") != WAREHOUSE or current.get("uid") != uid
    ):
        raise RuntimeError("SCO issue key collision")
    if current is None and target == "open":
        _api(
            ISSUES,
            "POST",
            dict(
                uid=uid,
                triggerType="API",
                status="open",
                severity=4,
                urgency=4,
                impactedObjectType="Location",
                impactedObjectId=WAREHOUSE,
                description=f"Firline simulated RH {rh:g}% at {event['at']}. Inspect exposed stock.",
            ),
        )
    elif current and current["status"].lower() == "open" and target == "closed":
        _api(
            "/scbi/v1/closeissue/" + uid,
            "POST",
            {
                "comment": f"Simulated RH recovered to {rh:g}% at {event['at']}. Confirm stock condition."
            },
        )
    actual = _api(path)
    if actual.get("uid") != uid or actual.get("status", "").lower() != target:
        raise RuntimeError("SCO did not confirm " + uid + " as " + target)


def push_weather(reading):
    """Write via the SC production. Complete the action only after the SCBI value agrees."""
    with WRITE_LOCK:
        event = _observation(reading)
        rh = _scalar("FirlineRH")
        if (
            event["at"] != reading["at"]
            or rh != reading["rh"]
            or rh != float(event["rh"])
        ):
            raise RuntimeError("Weather service and SCBI disagree. Retry this reading.")
        _reconcile(event, rh)
        return dict(event, uid=event["uid"] or None)


def weather_health(events=()):
    """Deliver a retryable batch to SC and read counts back from the production's facts."""
    from bridge import sql

    for item in events:
        if (
            set(item) != {"key", "at", "outcome"}
            or not re.fullmatch(r"[0-9a-f]{32}", item["key"])
            or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", item["at"])
            or item["outcome"] not in ("ok", *ERRORS)
        ):
            raise ValueError("Invalid production check")
    with WRITE_LOCK:
        for start in range(0, len(events), 16):
            payload = dict(operation="check", events=events[start : start + 16])
            encoded = base64.b64encode(json.dumps(payload).encode()).decode()
            _session(f'##class(Firline.WeatherService).Ingest("{encoded}")')
        rows = sql(
            "SELECT Outcome, COUNT(*) AS n, MAX(EndedUTC) AS stamp, MAX(ID) AS seq "
            "FROM Firline.ServiceCheck WHERE ServiceName='Firline.WeatherService' GROUP BY Outcome"
        )
    counts = {row["outcome"]: int(row["n"]) for row in rows}
    stamps = {row["outcome"]: row["stamp"] for row in rows}
    last = max(rows, key=lambda r: int(r["seq"]))["outcome"] if rows else None
    return health(
        "SCO", sum(counts.values()), counts, stamps.get("ok"),
        max((stamps[k] for k in ERRORS if k in stamps), default=None), last,
    )


def _verify_checks():
    state = weather_health()
    expected = dict(state["categories"], ok=state["attempts"] - state["failures"])
    checks = _values("FirlineFeedChecks?expandDimension=outcome")
    measured = {row["label"]: row["value"] for row in checks if row["value"]}
    if (
        measured != {name: n for name, n in expected.items() if n}
        or _scalar("FirlineFeedChecks") != state["attempts"]
    ):
        raise RuntimeError("Production checks differ from SCBI outcome counts")
    print("Weather checks verified", state)


def _reading():
    client = http.client.HTTPConnection("127.0.0.1", int(os.getenv("FIRLINE_WEATHER_PORT", "53844")), timeout=5)
    try:
        client.request("GET", "/reading")
        response = client.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Weather feed unavailable ({response.status})")
        return json.loads(response.read())
    finally:
        client.close()


def install():
    from bridge import session

    tables = load_sco()
    _session('$System.OBJ.Import("/app/native/cls/","ck")')
    session(
        "%SYS",
        """set p("DeepSeeEnabled")=1
set sc=##class(Security.Applications).Modify("/csp/sc",.p)
if sc write "FIRLINE","-BI",!
if 'sc do $System.Status.DisplayError(sc)""",
        "FIRLINE-BI",
    )
    with NamedTemporaryFile(
        mode="w",
        encoding="ascii",
        newline="\n",
        dir=ROOT / ".local",
        prefix="firline-",
        suffix=".jsonl",
        delete=False,
    ) as stream:
        staged = Path(stream.name)
        try:
            for row in facts(tables):
                stream.write(json.dumps(row) + "\n")
            stream.close()
            staged.chmod(
                0o644
            )  # Public derived facts must be readable by the container UID.
            _session(f'##class(Firline.Loader).Refresh("/app/.local/{staged.name}")')
        finally:
            stream.close()
            staged.unlink(missing_ok=True)
    _session("##class(Firline.Loader).Configure()")
    _definitions()
    print("SC weather receipt", push_weather(_reading()))
    weather_health([check_event("ok")])


def verify():
    from bridge import session, sql

    tables = load_sco()
    expected = suppliers(tables, SNAPSHOT)
    scores = kpis()
    _verify_checks()
    actual = {row["label"]: row for row in scores["suppliers"]}
    actual["overall"] = scores["total"]
    for supplier in [*expected, dict(totals(expected), id="overall")]:
        row = actual[supplier["id"]]
        if (
            row["details"]["rawValue"] != supplier["onTime"]
            or row["details"]["baseValue"] != supplier["total"]
            or row["rate"] != supplier["rate"]
        ):
            raise RuntimeError(
                "SCBI counts disagree with PO receipts for " + supplier["id"]
            )
    observation = _reading()
    latest = sql(
        "SELECT ReadingUID, Decision, Incident FROM Firline.Observation WHERE Focus='Latest'"
    )
    if (
        len(latest) != 1
        or latest[0]["readinguid"] != observation["id"]
        or scores["humidity"] != observation["rh"]
    ):
        raise RuntimeError(
            "SCBI humidity differs from the current external observation"
        )
    if latest[0]["incident"]:
        issue = _api(ISSUES + "/" + latest[0]["incident"])
        if (
            issue["status"].lower() != latest[0]["decision"].lower()
            or issue["impactedObjectId"] != WAREHOUSE
        ):
            raise RuntimeError("Issue Management and the latest observation disagree")
    stock = sql(
        "SELECT SKU, SUM(Available) AS safeUnits FROM Firline.Stock GROUP BY SKU"
    )
    expected_units = {
        row["ProductId"]
        for row in tables["productInventory"]
        if row["LocationId"] == WAREHOUSE
    }
    expected_units = {
        sku: fefo(tables, sku, SNAPSHOT)["available"] for sku in expected_units
    }
    if {row["sku"]: int(row["safeunits"]) for row in stock} != expected_units:
        raise RuntimeError("Native dashboard stock facts differ from FEFO availability")
    session(
        "SC",
        """set found=##class(%DeepSee.UserLibrary.Utils).%FolderItemExists("Firline/Warehouse.dashboard",.id)
if found=1 write "FIRLINE","-DASH",!""",
        "FIRLINE-DASH",
    )
    print("SCBI, issue state, stock facts and dashboard registration verified", scores)
    return scores


if __name__ == "__main__":
    install()
    verify()
