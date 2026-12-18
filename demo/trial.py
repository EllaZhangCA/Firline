"""Use the same calculations as the installed app. Every tab starts at W01."""

import json
from pathlib import Path

from climate import Climate, apply
from engine import load_tables
from run import Desk
from weather import reading


class Replay(Climate):
    def sync(self, action="refresh"):
        if action == "outage":
            self.error = "Simulated outage · Last known state retained"
            self._report("unavailable")
        else:
            index = max(0, len(self.history) - 1)
            if action == "next" and not self.error and self.history and not reading(index)["last"]:
                index += 1
            self.history = apply(self.history, reading(index))
            self.error = ""
            self._report("ok")
        return self.view()


station = Replay("", Path("tab.json"))
station.sync()
desk = Desk(load_tables(Path("dataset")), station)


def request(text):
    path, args, post = json.loads(text)
    if post:
        if path not in ("weather/next", "weather/outage", "weather/refresh"):
            raise ValueError("Unknown replay action")
        result = station.sync(path.split("/")[-1])
    else:
        result = desk.read("/api/" + path, args)
    return json.dumps(result, separators=(",", ":"))
