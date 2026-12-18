"""Offline checks. These do not compile or execute ObjectScript."""

import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from engine import DATA, WAREHOUSE, load_tables
from native import install as native


def xdata(path):
    text = path.read_text(encoding="utf-8")
    root = ET.fromstring(text[text.index("<") : text.rindex(">") + 1])
    for element in root.iter():
        element.tag = element.tag.rsplit("}", 1)[-1]
    return root


class ModelContract(unittest.TestCase):
    def test_scbi_display_does_not_replace_counts(self):
        raw = {
            "label": "SUP-0002",
            "value": 50,
            "details": {"rawValue": 110, "baseValue": 223},
        }
        self.assertEqual(native._delivery(raw), dict(raw, rate=49.3))

    def test_all_dashboard_panels_have_separate_grid_cells(self):
        library = xdata(Path(__file__).with_name("cls") / "Firline.Dashboard.cls")
        dashboard = library.find("dashboard")
        self.assertEqual(dashboard.get("snapGrid"), "true")
        occupied = set()
        for widget in dashboard.findall("widget"):
            r, c = int(widget.get("homeRowL")), int(widget.get("homeColL"))
            h, w = int(widget.get("rowSpanL")), int(widget.get("colSpanL"))
            cells = {(r + i, c + j) for i in range(h) for j in range(w)}
            self.assertTrue(cells.isdisjoint(occupied))
            self.assertLessEqual(r + h, int(dashboard.get("gridRows")))
            self.assertLessEqual(c + w, int(dashboard.get("gridCols")))
            occupied.update(cells)
        self.assertEqual(
            len(occupied),
            int(dashboard.get("gridRows")) * int(dashboard.get("gridCols")),
        )

    @unittest.skipUnless(
        (DATA / "productInventory.csv").exists(), "Run python setup.py data"
    )
    def test_fact_grain_on_pinned_inputs(self):
        facts = list(native.facts(load_tables()))
        orders = {row["id"]: row for row in facts if row["kind"] == "po"}
        lots = {row["id"]: row for row in facts if row["kind"] == "lot"}
        self.assertEqual((len(orders), len(lots)), (1277, 120))
        self.assertEqual(len(facts), len(orders) + len(lots))
        self.assertEqual(sum(r["outcome"] == "on_time" for r in orders.values()), 672)
        self.assertEqual(sum(r["outcome"] == "missing" for r in orders.values()), 27)
        boundary = [
            r
            for r in lots.values()
            if r["sku"] == "PART004" and r["expires"] == "2027-01-01"
        ]
        self.assertTrue(boundary)
        for row in boundary:
            self.assertEqual(row["held"], row["units"])

    def test_cube_sources_and_dashboard_links(self):
        src = Path(__file__).with_name("cls")
        cubes = {}
        for path in src.glob("*Cube.cls"):
            cube = xdata(path)
            cls = (src / (cube.attrib["sourceClass"] + ".cls")).read_text(
                encoding="utf-8"
            )
            props = set(re.findall(r"^Property (\w+)", cls, re.M))
            levels = {
                f"[{d.get('name')}].[H1].[{d.find('hierarchy/level').get('name')}]"
                for d in cube.findall("dimension")
            }
            measures = {m.get("name") for m in cube.findall("measure")}
            for node in cube.findall(".//*[@sourceProperty]"):
                self.assertIn(node.get("sourceProperty"), props)
            listing = cube.find("listing")
            self.assertEqual(cube.get("defaultListing"), listing.get("name"))
            self.assertLessEqual(set(listing.get("fieldList").split(",")), props)
            cubes[cube.get("name")] = levels, measures
        definitions = json.loads(native.CONFIG.read_text(encoding="utf-8"))
        for definition in definitions:
            spec = definition["deepseeKpiSpec"]
            levels, measures = cubes[spec["cube"]]
            self.assertIn(spec["kpiMeasure"], measures)
            for cond in spec["kpiConditions"] + spec.get("baseConditions", []):
                self.assertIn(cond.split(".&[")[0], levels)
            for dimension in spec["kpiDimensions"]:
                self.assertIn(dimension["cubeDimension"], levels)
        library = xdata(src / "Firline.Dashboard.cls")
        pivots = set()
        for pivot in library.findall("pivot"):
            pivots.add(f"{pivot.get('folderName')}/{pivot.get('name')}.pivot")
            levels, measures = cubes[pivot.get("cubeName")]
            mdx = pivot.get("userMDX")
            self.assertTrue(any(level + ".Members" in mdx for level in levels))
            self.assertIn("FROM [" + pivot.get("cubeName") + "]", mdx)
            for metric in re.findall(r"\[Measures\]\.\[(\w+)\]", mdx):
                self.assertIn(metric, measures)
        widgets = library.findall("dashboard/widget")
        self.assertEqual(len(widgets), 5)
        self.assertEqual({w.get("dataSource") for w in widgets}, pivots)


class IssueContract(unittest.TestCase):
    def test_checks_drop_neither_retries_nor_error_categories(self):
        rows = [
            dict(outcome="ok", n=10, stamp="2026-12-18T10:20:11Z", seq=13),
            dict(outcome="invalid", n=1, stamp="2026-12-18T10:19:05Z", seq=9),
            dict(outcome="sync", n=2, stamp="2026-12-18T10:20:10Z", seq=12),
        ]
        with patch("bridge.sql", return_value=rows):
            state = native.weather_health()
            self.assertEqual(state["failureRate"], 23.1)
            self.assertEqual(state["lastOutcome"], "ok")
            self.assertEqual(state["lastSuccess"], rows[0]["stamp"])
            self.assertEqual(state["lastFailure"], rows[2]["stamp"])
            self.assertEqual(state["categories"], {"invalid": 1, "sync": 2, "unavailable": 0})
            bad = [{"label": "ok", "value": 13}]
            with patch.object(native, "_values", return_value=bad):
                with self.assertRaisesRegex(RuntimeError, "SCBI outcome counts"):
                    native._verify_checks()

    def test_check_metadata_only(self):
        event = native.check_event("ok")
        with patch.object(native, "_session") as command:
            for change in ({"payload": "raw"}, {"key": "untrusted"}, {"outcome": "unknown"}):
                with self.assertRaises(ValueError):
                    native.weather_health([event | change])
            command.assert_not_called()

    def test_threshold_retries_and_recovery(self):
        uid = "FL-RH-W01"
        event = {"uid": uid, "status": "open", "at": "2026-12-11T06:00:00"}
        path = native.ISSUES + "/" + uid
        writes, records = [], {}

        def request(url, method="GET", body=None, missing_ok=False):
            if method == "GET":
                self.assertEqual(url, path)
                return records.get(uid) if missing_ok else records[uid]
            writes.append((url, method))
            if url == native.ISSUES:
                self.assertEqual(body["impactedObjectId"], WAREHOUSE)
                self.assertNotIn(uid, records)
                records[uid] = body
            else:
                self.assertIn("comment", body)
                records[uid]["status"] = "closed"

        with patch.object(native, "_api", side_effect=request):
            for rh in [75, 75, 84, 70]:
                native._reconcile(event, rh)
            for rh in [69, 69]:
                native._reconcile(dict(event, status="closed"), rh)
        self.assertEqual(
            writes, [(native.ISSUES, "POST"), ("/scbi/v1/closeissue/" + uid, "POST")]
        )

    def test_false_positive_close_is_reported(self):
        uid = "FL-RH-W01"
        opened = {"uid": uid, "impactedObjectId": WAREHOUSE, "status": "open"}
        event = dict(uid=uid, status="closed", at="2026-12-11T07:30:00")
        with patch.object(native, "_api", side_effect=[opened, {}, opened]):
            with self.assertRaisesRegex(RuntimeError, "did not confirm"):
                native._reconcile(event, 67)

    def test_stale_cube_does_not_mutate_issue(self):
        with (
            patch.object(native, "_observation", return_value={"at": "T", "rh": 80}),
            patch.object(native, "_scalar", return_value=69),
            patch.object(native, "_reconcile") as write,
        ):
            with self.assertRaisesRegex(RuntimeError, "disagree"):
                native.push_weather({"at": "T", "rh": 80})
            write.assert_not_called()

    def test_validate_before_invoking_service(self):
        source = dict(
            id="W01",
            location=WAREHOUSE,
            at="2026-12-11T06:00:00",
            rh=78,
            simulated=True,
        )
        with patch.object(native, "_session") as command:
            for bad in (
                dict(simulated=False),
                dict(rh=True),
                dict(rh=101),
                dict(rh=float("nan")),
                dict(at="wrong"),
                dict(id="foreign/key"),
                dict(location="ELSEWHERE"),
            ):
                with self.assertRaises(ValueError):
                    native.push_weather(source | bad)
            command.assert_not_called()
