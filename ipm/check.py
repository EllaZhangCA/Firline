"""Check a loopback SCO installation of the standalone lot API with the Dec 11 dataset."""

import argparse
from base64 import b64encode
from http.client import HTTPConnection
import json
from os import getenv


def query(port, route, expected_status, *, auth=True):
    headers = {}
    if auth:
        credentials = getenv("SCO_USER", "SuperUser") + ":" + getenv("SCO_PASSWORD", "SYS")
        headers["Authorization"] = "Basic " + b64encode(credentials.encode()).decode()
    connection = HTTPConnection("127.0.0.1", port, timeout=20)
    try:
        connection.request("GET", "/firline/lots/" + route, headers=headers)
        response = connection.getresponse()
        if response.status != expected_status:
            raise RuntimeError(f"{route} returned HTTP {response.status}, expected {expected_status}")
        return json.loads(response.read()) if auth else None
    finally:
        connection.close()


def check(port):
    query(port, "PART004", 401, auth=False)
    first = query(port, "PART004?asOf=2026-12-11", 200)
    if (
        first["after"] != "2027-01-01"
        or first["available"] != 233
        or first["lot"]["id"] != "7c6c1fec-05e8-4c04-864c-c1be8d6d942e"
        or first["lot"]["qty"] != 93
        or first["lot"]["expiry"] != "2027-01-04"
    ):
        raise RuntimeError("Unexpected Dec 11 lot selection. Check the CrunchCo snapshot.")
    later = query(port, "PART004?asOf=2026-12-14", 200)
    if later["available"] != 140 or later["lot"]["expiry"] != "2027-01-14":
        raise RuntimeError("The 21-day boundary should exclude the Jan 4 lot.")
    if query(port, "PART004?asOf=2027-01-31", 200)["lot"] is not None:
        raise RuntimeError("Expected no eligible lot on Jan 31.")
    query(port, "PART004?asOf=2026-12-10", 400)
    query(port, "NOT-AN-ITEM", 400)
    print("PASS    PART004    Dec 11: 233 available, pick 93 from 7c6c1fec")
    print("PASS    PART004    Dec 14: 140 available, Jan 4 lot excluded")
    print("PASS    Jan 31 null lot, invalid item/date and password protection")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=53843, help="Local SCO Web Gateway port")
    check(parser.parse_args().port)
