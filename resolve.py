#!/usr/bin/env python3
"""One-time resolver: turn venue names into Google place_ids + real coordinates.

Run this once (and again only when you add new venues). It spends ~1 SerpAPI
search per unresolved venue, then never needs to run again. scrape.py reuses the
saved place_ids, which keeps the recurring polling cheap.
"""
import math
import sys
from lp_common import load_key, load_venues, save_venues, serpapi

# Stamford/Greenwich is the target area; reject matches more than this far away
# (kills the "Greenwich, London" and other same-name-elsewhere traps).
MAX_KM = 40


def parse_bias(bias):
    """'@41.0480,-73.5800,12z' -> (lat, lng) or None."""
    if not bias:
        return None
    try:
        body = bias.lstrip("@").split(",")
        return float(body[0]), float(body[1])
    except Exception:  # noqa: BLE001
        return None


def km_between(a, b):
    R = 6371
    dlat = math.radians(b[0] - a[0])
    dlng = math.radians(b[1] - a[1])
    x = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(a[0])) * math.cos(math.radians(b[0])) * math.sin(dlng / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(x), math.sqrt(1 - x))


def best_match(local_results, want_name, center=None):
    """Pick the local_result that best matches the name AND is near `center`."""
    want = want_name.lower()
    best, best_score = None, -1e9
    for r in local_results:
        title = (r.get("title") or "").lower()
        if not title:
            continue
        gps = r.get("gps_coordinates") or {}
        loc = (gps.get("latitude"), gps.get("longitude"))
        if center and None not in loc:
            dist = km_between(center, loc)
            if dist > MAX_KM:
                continue  # too far away — wrong city
        else:
            dist = 0
        # name overlap + prefix bonus, minus a small distance penalty
        shared = len(set(title.split()) & set(want.split()))
        score = shared + (2 if title.startswith(want[:6]) else 0) - dist / 50.0
        if score > best_score:
            best, best_score = r, score
    return best


def main():
    key = load_key()
    if not key:
        sys.exit("No SERPAPI_KEY found. Copy .env.example to .env and paste your key.")

    cfg, venues = load_venues()
    bias = cfg.get("search_bias")
    resolved = 0

    for v in venues:
        if v.get("place_id"):
            print(f"  skip (already resolved): {v['name']}")
            continue
        print(f"  resolving: {v['name']} ...", end=" ", flush=True)
        params = {"engine": "google_maps", "type": "search", "q": v["query"]}
        if bias:
            params["ll"] = bias
        try:
            data = serpapi(params, key)
        except Exception as e:  # noqa: BLE001
            print(f"FAILED ({e})")
            continue

        # A specific query may return either place_results or local_results.
        pr = data.get("place_results")
        match = None
        if pr and pr.get("place_id"):
            match = pr
        else:
            match = best_match(data.get("local_results", []), v["name"])

        if not match or not match.get("place_id"):
            print("no match")
            continue

        v["place_id"] = match.get("place_id")
        gps = match.get("gps_coordinates") or {}
        v["lat"] = gps.get("latitude")
        v["lng"] = gps.get("longitude")
        v["address"] = match.get("address")
        v["google_title"] = match.get("title")
        resolved += 1
        print(f"OK -> {match.get('title')}")

    save_venues(cfg)
    print(f"\nResolved {resolved} new venue(s). Saved to venues.json.")
    print("Now run:  python scrape.py")


if __name__ == "__main__":
    main()
