#!/usr/bin/env python3
"""Poll Google busyness for each resolved venue and write public/data.json.

This is the recurring job. Run it on a schedule (cron / launchd) every N minutes
during the hours you care about. It:
  - fetches popular_times for each venue via SerpAPI place_id lookup,
  - extracts live + usual busyness and today's curve,
  - merges into public/data.json, preserving last-known data for venues that
    return nothing this round (e.g. closed places with no live signal).

Free tier is 250 searches/month, 50/hour, so poll a handful of venues and only
during nightlife hours. See --max and --only flags.
"""
import argparse
import datetime as dt
import json
import sys

from lp_common import (DATA_PATH, classify, extract_busyness, load_key,
                       load_venues, serpapi)


def now_iso():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def load_existing():
    if DATA_PATH.exists():
        try:
            return json.loads(DATA_PATH.read_text())
        except Exception:  # noqa: BLE001
            pass
    return {"updated": None, "venues": []}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=0,
                    help="cap number of venues polled this run (0 = all)")
    ap.add_argument("--only", default="",
                    help="comma-separated venue name substrings to poll")
    args = ap.parse_args()

    key = load_key()
    if not key:
        sys.exit("No SERPAPI_KEY found. Copy .env.example to .env and paste your key.")

    cfg, venues = load_venues()
    resolved = [v for v in venues if v.get("place_id")]
    if not resolved:
        sys.exit("No resolved venues. Run:  python resolve.py  first.")

    if args.only:
        wants = [s.strip().lower() for s in args.only.split(",") if s.strip()]
        resolved = [v for v in resolved if any(w in v["name"].lower() for w in wants)]
    if args.max > 0:
        resolved = resolved[: args.max]

    existing = load_existing()
    by_id = {x.get("place_id"): x for x in existing.get("venues", [])}

    used = 0
    for v in resolved:
        pid = v["place_id"]
        print(f"  polling: {v['name']} ...", end=" ", flush=True)
        try:
            data = serpapi({"engine": "google_maps", "place_id": pid}, key)
            used += 1
        except Exception as e:  # noqa: BLE001
            print(f"FAILED ({e})")
            continue

        place = data.get("place_results", {}) or {}
        b = extract_busyness(place)
        rec = by_id.get(pid, {})
        rec.update({
            "name": v["name"],
            "place_id": pid,
            "lat": v.get("lat"),
            "lng": v.get("lng"),
            "address": v.get("address"),
        })
        if b is None:
            # No popular_times this round; keep any prior data, just note staleness.
            rec.setdefault("status", "unknown")
            rec.setdefault("status_label", "No data")
            print("no popular_times")
        else:
            status, label = classify(b["score"])
            rec.update({
                "status": status,
                "status_label": label,
                "score": b["score"],
                "is_live": b["is_live"],
                "live_info": b["live_info"],
                "now_time": b["now_time"],
                "today_curve": b["today_curve"],
                "last_seen": now_iso(),
            })
            live = "LIVE" if b["is_live"] else "usual"
            print(f"{label} ({b['score']}) [{live}] {b['live_info'] or ''}")
        by_id[pid] = rec

    out = {
        "updated": now_iso(),
        "venues": list(by_id.values()),
    }
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(json.dumps(out, indent=2) + "\n")
    print(f"\nWrote {DATA_PATH} ({len(out['venues'])} venues). "
          f"SerpAPI searches used this run: {used}.")


if __name__ == "__main__":
    main()
