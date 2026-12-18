"""Local HTTP workspace. No outbound requests except the configured loopback services."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import subprocess
from functools import lru_cache
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from climate import Climate
from engine import ROOT, SNAPSHOT, day, load_tables, load_sco, suppliers, fefo, totals, units
from planning import plan, rank_calls
import weather


def native_delivery(rows, measured):
    """Use the SCBI counts for display, checking the drill-down against each cohort."""
    by_id = {r["label"]: r for r in measured["suppliers"]}
    if set(by_id) != {row["id"] for row in rows} or len(by_id) != len(measured["suppliers"]):
        raise RuntimeError("SCBI supplier list differs from SC_Data. Run python setup.py verify.")

    def counts(metric, expected):
        result = dict(
            total=metric["details"]["baseValue"],
            onTime=metric["details"]["rawValue"],
            rate=metric["rate"],
        )
        if any(expected[k] != v for k, v in result.items()):
            raise RuntimeError("SCBI disagrees with receipts. Run python setup.py verify.")
        return result

    details = [dict(row, **counts(by_id[row["id"]], row)) for row in rows]
    return details, counts(measured["total"], totals(rows))


class Desk:
    def __init__(self, data, climate, sco=False):
        self.data, self.climate, self.sco = data, climate, sco
        self.products = {p["ID"]: p["Name"] for p in data["products"]}
        self.scores = {b: suppliers(data, basis=b) for b in ("committed", "requested")}
        if sco:
            from native.install import kpis

            self.scores["committed"], self.promised = native_delivery(
                self.scores["committed"], kpis()
            )
        else:
            self.promised = totals(self.scores["committed"])
        self.inbound = {}
        lookup = {h["ID"]: h for h in data["supplyShipments"]}
        names = {s["ID"]: s["Name"] for s in data["suppliers"]}
        for r in data["supplyShipmentLines"]:
            h = lookup[r["ShipmentId"]]
            if h["Status"] == "Shipped" and not h["DeliveryDate"] and units(r["Quantity"]):
                self.inbound.setdefault(r["ProductId"], []).append(
                    dict(
                        id=h["ID"],
                        po=r["OrderId"],
                        supplier=h["SupplierId"],
                        name=names[h["SupplierId"]],
                        eta=day(h["ETA"]),
                        qty=units(r["Quantity"]),
                    )
                )
        for rows in self.inbound.values():
            rows.sort(key=lambda r: (r["eta"] or "9999", r["id"]))

    @lru_cache(maxsize=3)
    def calls(self, when):
        rates = {s["id"]: s["rate"] for s in self.scores["committed"]}
        return [dict(t, rate=rates[t["supplier"]]) for t in rank_calls(self.data, when)]

    def read(self, route, q):
        when = q.get("asOf", SNAPSHOT)
        if day(when) != when or not SNAPSHOT <= when <= "2027-01-31":
            raise ValueError("Invalid planning date")
        if route == "/api/calls":
            return self.calls(when)
        if route == "/api/bi":
            if not self.sco:
                raise ValueError("Start Firline with SCO to refresh this report")
            return [
                dict(Rank=i, Shipment=t["id"][:8], Supplier=t["name"], ETA=t["eta"],
                     OnTimePct=t["rate"], Gained=t["gained"], Displaced=t["lost"],
                     Net=t["net"], Risk="Reallocates stock" if t["lost"] else "No displacement")
                for i, t in enumerate(self.calls(when), start=1)
            ]
        if route == "/api/board":
            result = plan(
                self.data,
                when,
                q.get("hold", ""),
                q.get("rescue", ""),
                q.get("detail", ""),
                q.get("arrival", ""),
                q.get("quantities"),
            )
            return dict(
                result,
                asOf=when,
                source="SCO" if self.sco else "CSV",
                gateway=int(os.getenv("FIRLINE_GATEWAY_PORT", "53843")) if self.sco else None,
                products=self.products,
                inbound=self.inbound,
                scores=self.promised,
                climate=self.climate.view(),
            )
        if route == "/api/lots":
            item = q.get("item")
            if not item or item not in self.products:
                raise ValueError("Expected an item ID such as PART004")
            if self.sco:
                from bridge import lot_api

                return lot_api(item, when)
            return fefo(self.data, item, when)
        if route == "/api/suppliers":
            basis = q.get("basis", "committed")
            if basis not in self.scores:
                raise ValueError("Unknown date basis")
            rows = self.scores[basis]
            key = q.get("id", rows[0]["id"])
            selected = next((s for s in rows if s["id"] == key), None)
            if not selected:
                raise ValueError("Unknown supplier")
            return dict(
                totals=self.promised if basis == "committed" else totals(rows),
                basis=basis,
                selected=selected,
                suppliers=[{k: v for k, v in s.items() if k != "orders"} for s in rows],
            )
        if route == "/api/weather":
            return self.climate.view()
        raise KeyError("Unknown resource")


def handler(desk):
    class Request(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def local(self):
            port = self.server.server_port
            hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
            return self.headers.get("Host") in hosts and self.headers.get("Origin", "") in (
                "",
                *("http://" + h for h in hosts),
            )

        def reply(self, data, status=200, mime="application/json"):
            body = (
                data
                if isinstance(data, bytes)
                else json.dumps(data, separators=(",", ":")).encode()
            )
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                "object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not self.local():
                return self.reply({"error": "Local access only"}, 403)
            url = urlsplit(self.path)
            if url.path in (
                "/",
                "/style.css",
                "/app.js",
                "/yard.js",
                "/mark.svg",
                "/fonts/Plex.woff2",
                "/fonts/Mono.woff2",
                "/fonts/Barlow600.woff2",
                "/data/harrisburg.json",
            ):
                if url.path == "/data/harrisburg.json":
                    return self.reply(weather.DATA)
                file = ROOT / "web" / (url.path[1:] or "index.html")
                mime = {
                    ".js": "text/javascript",
                    ".css": "text/css",
                    ".svg": "image/svg+xml",
                    ".html": "text/html",
                    ".woff2": "font/woff2",
                }[file.suffix]
                return self.reply(file.read_bytes(), mime=mime)
            try:
                params = parse_qs(url.query, keep_blank_values=True, max_num_fields=8)
                if any(len(v) > 1 for v in params.values()):
                    raise ValueError("Repeated parameters")
                result = desk.read(url.path, {k: v[0] for k, v in params.items()})
            except ValueError as exc:
                return self.reply({"error": str(exc)}, 400)
            except KeyError:
                return self.reply({"error": "Not found"}, 404)
            except (OSError, RuntimeError):
                return self.reply({"error": "SCO unavailable. Check the local gateway."}, 503)
            self.reply(result)

        def do_POST(self):
            if not self.local() or self.headers.get("X-Firline") != "replay":
                return self.reply({"error": "Local replay only"}, 403)
            if self.path not in (
                "/api/weather/next",
                "/api/weather/refresh",
                "/api/weather/outage",
            ):
                return self.reply({"error": "Not found"}, 404)
            self.reply(desk.climate.sync(self.path.split("/")[-1]))

    return Request


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--sco", action="store_true")
    parser.add_argument("--port", type=int, default=int(os.getenv("FIRLINE_PORT", "53842")))
    parser.add_argument("--weather-port", type=int)
    args = parser.parse_args(argv)
    if not args.weather_port:
        args.weather_port = int(os.getenv("FIRLINE_WEATHER_PORT", "53844")) if args.sco else 53845
    state = ROOT / ".local"
    data = load_sco() if args.sco else load_tables()
    push = None
    station = None
    history = state / "preview.json"
    if args.sco:
        from native.install import push_weather, weather_health

        push = push_weather
        container = subprocess.check_output(
            ["docker", "compose", "ps", "-q", "sco"], cwd=ROOT, text=True
        ).strip()
        if not container or any(c not in "0123456789abcdef" for c in container):
            raise RuntimeError("Expected one local Firline SCO container")
        history = state / ("sco-" + container[:16] + ".json")
    else:
        station = weather.server(("127.0.0.1", args.weather_port), state / "cursor")
        Thread(target=station.serve_forever, daemon=True).start()
    climate = Climate(
        f"http://127.0.0.1:{args.weather_port}", history, push, weather_health if args.sco else None
    )
    climate.sync()
    http = ThreadingHTTPServer(("127.0.0.1", args.port), handler(Desk(data, climate, args.sco)))
    print(
        "Firline", "SCO" if args.sco else "CSV preview", f"http://127.0.0.1:{args.port}", flush=True
    )
    try:
        http.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        http.server_close()
        if station:
            station.shutdown()
            station.server_close()


if __name__ == "__main__":
    main()
