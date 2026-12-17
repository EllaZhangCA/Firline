"""A replayable client. An outage must never be interpreted as recovery."""

from datetime import datetime
import json
from threading import Lock
from urllib.request import Request, urlopen

from engine import WAREHOUSE


def apply(history, obs):
    if (
        obs.get("simulated") is not True
        or obs.get("location") != WAREHOUSE
        or type(obs.get("rh")) is not int
        or not 0 <= obs["rh"] <= 100
        or not obs.get("id")
    ):
        raise ValueError("Unexpected weather payload")
    datetime.fromisoformat(obs["at"])
    if history:
        last = history[-1]
        if obs == last["reading"]:
            return history
        if obs["at"] <= last["reading"]["at"] or any(
            r["reading"]["id"] == obs["id"] for r in history
        ):
            raise ValueError("Observation conflict")
    opened = history and history[-1]["status"] == "open"
    uid, status = "", "clear"
    if opened:
        uid = history[-1]["uid"]
        status = "closed" if obs["rh"] < 70 else "open"
    elif obs["rh"] >= 75:
        uid, status = "FL-RH-" + obs["id"], "open"
    return [*history, dict(reading=obs, uid=uid, status=status)]


class Climate:
    def __init__(self, url, path, push=None):
        self.url, self.path, self.push = url, path, push
        self.lock = Lock()
        self.history = json.loads(path.read_text()) if path.exists() else []
        self.error = ""

    def view(self):
        return dict(
            history=self.history,
            error=self.error,
            current=self.history[-1] if self.history else None,
        )

    def sync(self, action="refresh"):
        with self.lock:
            headers = {}
            path = "/unavailable" if action == "outage" else "/reading"
            if action == "next" and self.history and not self.error:
                path = "/advance"
                headers["If-Match"] = self.history[-1]["reading"]["id"]
            try:
                req = Request(self.url + path, headers=headers, method="POST" if headers else "GET")
                with urlopen(req, timeout=3) as r:
                    obs = json.load(r)
                new = apply(self.history, obs)
                if self.push:
                    remote = self.push(obs)
                    if (
                        remote["status"] != new[-1]["status"]
                        or (remote["uid"] or "") != new[-1]["uid"]
                    ):
                        raise RuntimeError("Native incident disagrees with replay")
                tmp = self.path.with_suffix(".tmp")
                tmp.write_text(json.dumps(new))
                tmp.replace(self.path)
                self.history, self.error = new, ""
            except Exception as exc:
                self.error = (
                    "Simulated outage"
                    if action == "outage"
                    else "Reading or issue sync unavailable"
                ) + " · Last known state retained"
                if action != "outage":
                    import logging

                    logging.getLogger("firline").info("Weather sync failed: %s", type(exc).__name__)
            return self.view()
