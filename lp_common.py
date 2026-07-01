"""Shared helpers for LinePulse: config loading, SerpAPI calls, busyness math."""
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENUES_PATH = ROOT / "venues.json"
DATA_PATH = ROOT / "public" / "data.json"
SERP_ENDPOINT = "https://serpapi.com/search.json"


def load_key():
    """Read SERPAPI_KEY from the environment or a local .env file."""
    key = os.environ.get("SERPAPI_KEY", "").strip()
    if key:
        return key
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line.startswith("SERPAPI_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def serpapi(params, key, retries=2):
    """Call SerpAPI and return parsed JSON. Raises on hard failure."""
    params = dict(params)
    params["api_key"] = key
    url = SERP_ENDPOINT + "?" + urllib.parse.urlencode(params)
    last_err = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "linepulse/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("error"):
                raise RuntimeError(f"SerpAPI error: {data['error']}")
            return data
        except Exception as e:  # noqa: BLE001 - surface after retries
            last_err = e
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
    raise last_err


def load_venues():
    cfg = json.loads(VENUES_PATH.read_text())
    return cfg, cfg.get("venues", [])


def save_venues(cfg):
    VENUES_PATH.write_text(json.dumps(cfg, indent=2) + "\n")


# Busyness score (0-100) -> human status. Tuned so a dead Tuesday reads "Dead"
# and a packed Friday reads "Packed". This is the "is anyone even there" call.
def classify(score):
    if score is None:
        return "unknown", "No data"
    if score <= 12:
        return "dead", "Dead"
    if score <= 33:
        return "quiet", "Quiet"
    if score <= 60:
        return "lively", "Lively"
    if score <= 82:
        return "busy", "Busy"
    return "packed", "Packed"


def extract_busyness(place_results):
    """Pull live + usual busyness and today's curve from a SerpAPI place result.

    Returns a dict or None if the place has no popular_times data.
    """
    pt = place_results.get("popular_times")
    if not pt:
        return None

    graph = pt.get("graph_results", {}) or {}
    current_day = (pt.get("current_day") or "").lower()
    live_info = (pt.get("live_hash") or {}).get("info")

    live_score = None
    usual_now = None
    now_time = None

    # graph_results is keyed by weekday name; each value is a list of hour entries.
    for entries in graph.values():
        if not isinstance(entries, list):
            continue
        for e in entries:
            if isinstance(e, dict) and e.get("current"):
                live_score = e.get("live_busyness_score")
                usual_now = e.get("busyness_score")
                now_time = e.get("time")
                break

    # Today's usual curve for the sparkline.
    today_curve = []
    today_entries = graph.get(current_day) or []
    for e in today_entries:
        if isinstance(e, dict):
            today_curve.append({
                "time": e.get("time"),
                "score": e.get("busyness_score"),
                "live": e.get("live_busyness_score"),
                "current": bool(e.get("current")),
            })

    score = live_score if live_score is not None else usual_now
    return {
        "score": score,
        "live_score": live_score,
        "usual_score": usual_now,
        "is_live": live_score is not None,
        "live_info": live_info,
        "now_time": now_time,
        "today_curve": today_curve,
    }
