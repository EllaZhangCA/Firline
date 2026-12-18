"""A replayable client. An outage must never be interpreted as recovery."""

from datetime import datetime, timezone
import json
import logging
from threading import Lock
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from engine import WAREHOUSE


ERRORS = ("unavailable", "invalid", "sync")
log = logging.getLogger("firline")


def check_event(outcome):
    """Timestamp the actual integration attempt independently of the replay clock."""
    return dict(
        key=uuid4().hex,
        at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        outcome=outcome,
    )


def health(source, attempts=0, categories=None, success=None, failure=None, last=None):
    counts = {key: (categories or {}).get(key, 0) for key in ERRORS}
    failures = sum(counts.values())
    return dict(
        source=source, attempts=attempts, failures=failures, categories=counts,
        failureRate=round(100 * failures / attempts, 1) if attempts else None,
        lastSuccess=success, lastFailure=failure, lastOutcome=last, stale=False,
    )


def _preview(stats, event):
    counts = stats["categories"].copy()
    success, failure = stats["lastSuccess"], stats["lastFailure"]
    outcome = event["outcome"]
    if outcome == "ok":
        success = event["at"]
    else:
        counts[outcome] += 1
        failure = event["at"]
    return health("CSV", stats["attempts"] + 1, counts, success, failure, outcome)


def _write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(path)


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
    def __init__(self, url, path, push=None, telemetry=None):
        self.url, self.path, self.push = url, path, push
        self.lock = Lock()
        self.history = json.loads(path.read_text()) if path.exists() else []
        self.error = ""
        self.telemetry = telemetry
        self.checks = path.with_suffix(".checks.json")
        self.stats = health("SCO" if telemetry else "CSV")
        self.pending = []
        if self.checks.exists():
            state = json.loads(self.checks.read_text(encoding="utf-8"))
            if state["stats"]["source"] == self.stats["source"]:
                self.stats, self.pending = state["stats"], state["pending"]

    def _report(self, outcome):
        """Keep an unacknowledged check for retry without changing the warehouse issue."""
        event = check_event(outcome)
        if self.telemetry:
            self.pending.append(event)
            try:
                self.stats = self.telemetry(self.pending)
                self.pending = []
            except Exception as exc:
                self.stats = dict(self.stats, stale=True)
                log.warning("Weather checks pending: %s", type(exc).__name__)
        else:
            self.stats = _preview(self.stats, event)
        try:
            _write(self.checks, dict(stats=self.stats, pending=self.pending))
        except OSError as exc:
            self.stats = dict(self.stats, stale=True)
            log.warning("Cannot save weather check state: %s", type(exc).__name__)

    def view(self):
        return dict(
            history=self.history,
            error=self.error,
            health=self.stats,
            current=self.history[-1] if self.history else None,
        )

    def sync(self, action="refresh"):
        with self.lock:
            headers = {}
            path = "/unavailable" if action == "outage" else "/reading"
            if action == "next" and self.history and not self.error:
                path = "/advance"
                headers["If-Match"] = self.history[-1]["reading"]["id"]
            outcome = "unavailable"
            try:
                req = Request(self.url + path, headers=headers, method="POST" if headers else "GET")
                with urlopen(req, timeout=3) as r:
                    raw = r.read()
                outcome = "invalid"
                obs = json.loads(raw)
                new = apply(self.history, obs)
                outcome = "sync"
                if self.push:
                    remote = self.push(obs)
                    if (
                        remote["status"] != new[-1]["status"]
                        or (remote["uid"] or "") != new[-1]["uid"]
                    ):
                        raise RuntimeError("Native incident disagrees with replay")
                _write(self.path, new)
                self.history, self.error = new, ""
                outcome = "ok"
            except Exception as exc:
                if isinstance(exc, HTTPError):
                    if exc.code == 409:
                        outcome = "invalid"
                    exc.close()
                self.error = (
                    "Simulated outage"
                    if action == "outage"
                    else "Reading or issue sync unavailable"
                ) + " · Last known state retained"
                if action != "outage":
                    log.info("Weather sync failed: %s", type(exc).__name__)
            self._report(outcome)
            return self.view()
