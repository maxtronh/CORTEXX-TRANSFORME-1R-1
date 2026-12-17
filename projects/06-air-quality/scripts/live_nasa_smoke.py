"""Read-only integration smoke test against NASA's public CMR catalogue."""
import json
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = "https://cmr.earthdata.nasa.gov/search/granules.json"
PRODUCTS = (("OMNO2", "004"), ("MCD19A2", "061"))


def main():
    for short_name, version in PRODUCTS:
        query = urlencode({"short_name": short_name, "version": version, "page_size": 3, "sort_key": "-start_date"})
        request = Request(f"{BASE}?{query}", headers={
            "Accept": "application/json",
            "User-Agent": "CORTEXX-Project06-SmokeTest/1.0",
        })
        with urlopen(request, timeout=30) as response:
            if response.status != 200:
                raise RuntimeError(f"{short_name}: NASA CMR HTTP {response.status}")
            payload = json.load(response)
        entries = payload.get("feed", {}).get("entry", [])
        print(f"{short_name} v{version}: HTTP 200; {len(entries)} granule records")
        for entry in entries:
            print(f"  {entry.get('producer_granule_id') or entry.get('title')} | {entry.get('time_start')}")
        if not entries:
            raise RuntimeError(f"{short_name}: no records returned; verify product/version")
    print("NASA CMR live catalogue smoke test: PASS")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"NASA CMR live smoke test FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
