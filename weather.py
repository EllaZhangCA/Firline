"""Small independent weather station for repeatable, key-free HTTP integration."""

import argparse
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "data/harrisburg.json").read_text())
SOURCE = DATA["rh"]


def reading(index):
    stamp = datetime.fromisoformat(DATA["start"]) + timedelta(
        minutes=DATA["intervalMinutes"] * index
    )
    return dict(
        id=f"W{index + 1:02d}",
        at=stamp.isoformat(),
        rh=SOURCE[index],
        location=DATA["location"],
        simulated=True,
        source=DATA["source"],
        zone=DATA["zone"],
        last=index + 1 == len(SOURCE),
    )


def server(address, state):
    state = Path(state)
    lock = Lock()

    class Station(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, payload):
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/unavailable":
                return self.reply(503, {"error": "Simulated weather outage"})
            if self.path != "/reading":
                return self.reply(404, {"error": "Use GET /reading"})
            with lock:
                self.reply(200, reading(int(state.read_text()) if state.exists() else 0))

        def do_POST(self):
            with lock:
                i = int(state.read_text()) if state.exists() else 0
                now = reading(i)
                if (
                    self.path != "/advance"
                    or self.headers.get("If-Match") != now["id"]
                    or now["last"]
                ):
                    return self.reply(
                        409, {"error": "Read current observation first or end of tape"}
                    )
                tmp = state.with_suffix(".tmp")
                tmp.write_text(str(i + 1))
                tmp.replace(state)
                self.reply(200, reading(i + 1))

    return ThreadingHTTPServer(address, Station)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", action="store_true")
    args = parser.parse_args()
    address = ("0.0.0.0", 8080) if args.container else ("127.0.0.1", 53844)
    server(
        address, "/tmp/firline.cursor" if args.container else ROOT / ".local/cursor"
    ).serve_forever()
