# ════════════════════════════════════════════════════════════════
# Dataset provider — serves REAL freight loads parsed from the
# broker dataset (100k loads across 3 export formats, normalized
# into our internal schema). This is the drop-in replacement for
# the simulator: same (name, fetch_fn) interface the live data job
# already expects, so nothing downstream changes.
#
# Data files (shipped in app/data/, built offline by tools/build_dataset.py):
#   • loads_seed.json   — 15k normalized loads w/ lat/lng coords
#   • markets_seed.json  — per-city outbound market scores derived
#                          from real outbound load density + avg rate
#
# REAL-DATA SWAP: this is exactly where a DAT/Truckstop feed would
# attach. The dataset stands in for that live feed with real-shaped,
# real-distribution data instead of synthetic noise.
# ════════════════════════════════════════════════════════════════
import json
import random
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_LOADS_FILE = _DATA_DIR / "loads_seed.json"
_MARKETS_FILE = _DATA_DIR / "markets_seed.json"
# Optional supplemental dataset: real single-day board snapshot spread
# across synthetic dates for demo/testing (see its _meta block). Loaded
# alongside the main seed when present; safe to delete the file to
# remove these loads entirely — nothing else references it.
_SYNTH_60DAY_FILE = _DATA_DIR / "synthetic_test_loads_60day.json"


def _haversine_miles(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    import math
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _iso_to_display_date(iso_str: str) -> str:
    """'2026-08-15' -> 'Aug 15' — the format the rest of the app (and the
    frontend's parsePickupDate) expects. Falls back to the raw string if
    it isn't a recognizable ISO date."""
    try:
        return datetime.strptime(iso_str, "%Y-%m-%d").strftime("%b %d")
    except (ValueError, TypeError):
        return iso_str or ""


def _normalize_synth_load(l: dict) -> dict | None:
    """Adapt a synthetic_test_loads_60day record to the loads_seed schema.
    Returns None for records that can't be served: no rate (a board can't
    rank an unpriced load) or missing coordinates (routing/market scoring
    all depend on them)."""
    if not l.get("rate"):
        return None
    if not all(l.get(k) is not None for k in ("originLat", "originLng", "destLat", "destLng")):
        return None
    # Road miles ≈ straight-line * 1.21 — the same well-known circuity
    # factor used by the dataset builder for loads lacking real mileage.
    est_miles = round(_haversine_miles(l["originLat"], l["originLng"], l["destLat"], l["destLng"]) * 1.21)
    if est_miles < 5:
        return None  # same-city noise rows aren't useful board entries
    return {
        "loadRef": l["loadRef"],
        "origin": l["origin"],
        "originLat": l["originLat"],
        "originLng": l["originLng"],
        "dest": l["dest"],
        "destLat": l["destLat"],
        "destLng": l["destLng"],
        "equipment": l.get("equipment", "Flatbed"),
        "pickupDate": _iso_to_display_date(l.get("pickupDate", "")),
        "deliveryDeadline": "",
        "miles": est_miles,
        "rate": l["rate"],
        "weightLbs": l.get("weightLbs") or 38000,
        "commodity": "General Freight",
        "requirements": [],
        "broker": "NetMile Dataset",
        "status": "open",
        # Distinct source tag — these loads carry real, deliberately
        # spread-out pickup dates (up to 60 days out) and must NOT be
        # overwritten by fetch_loads_from_dataset's near-term rotation,
        # unlike the main loads_seed.json batch whose dates are stale
        # and only meant to look "current" via that rotation.
        "source": "dataset_60day",
    }


@lru_cache(maxsize=1)
def _all_loads() -> list[dict]:
    """Load and cache the full parsed dataset once per process —
    main seed plus the optional synthetic 60-day supplement."""
    loads: list[dict] = []
    if _LOADS_FILE.exists():
        with open(_LOADS_FILE, encoding="utf-8") as fh:
            loads = json.load(fh)
    if _SYNTH_60DAY_FILE.exists():
        try:
            with open(_SYNTH_60DAY_FILE, encoding="utf-8") as fh:
                synth = json.load(fh).get("loads", [])
            normalized = [n for n in (_normalize_synth_load(l) for l in synth) if n]
            loads = loads + normalized
            print(f"[dataset] merged {len(normalized)} synthetic 60-day test loads into the board")
        except Exception as exc:  # noqa: BLE001 — a bad supplement file must never break the main board
            print(f"[dataset] failed to load synthetic 60-day file, continuing without it: {exc}")
    return loads


@lru_cache(maxsize=1)
def _all_markets() -> dict[str, dict]:
    if not _MARKETS_FILE.exists():
        return {}
    with open(_MARKETS_FILE, encoding="utf-8") as fh:
        return json.load(fh)


def dataset_is_available() -> bool:
    return _LOADS_FILE.exists() and len(_all_loads()) > 0


def _fresh_pickup(seed: int) -> str:
    """Give each served batch near-term pickup dates so the board
    always looks current, regardless of the dataset's static dates."""
    day = (seed % 4)
    return (datetime.now() + timedelta(days=day)).strftime("%b %d")


async def fetch_loads_from_dataset(origin: str, equipment: str, count: int = 200) -> list[dict]:
    """
    Return a fresh batch of open loads from the parsed dataset.

    Matches the signature the live data job calls providers with
    (origin, equipment, count). Origin/equipment are accepted for
    interface parity; the job pulls a broad national batch and the
    carrier router filters per-driver downstream, so we return a
    rotating national sample here (not pre-filtered) to keep the
    whole board populated.
    """
    loads = _all_loads()
    if not loads:
        return []

    # Rotate the batch each tick so the live board visibly "refreshes"
    tick = int(datetime.now().timestamp()) // 8
    rng = random.Random(tick)
    batch = rng.sample(loads, min(count, len(loads)))

    out: list[dict] = []
    for i, l in enumerate(batch):
        is_60day = l.get("source") == "dataset_60day"
        out.append(
            {
                "loadRef": l["loadRef"],
                "origin": l["origin"],
                "originLat": l.get("originLat"),
                "originLng": l.get("originLng"),
                "dest": l["dest"],
                "destLat": l.get("destLat"),
                "destLng": l.get("destLng"),
                "equipment": l["equipment"],
                # Real, deliberately spread-out dates (up to 60 days out)
                # must survive as-is; only the stale main-seed batch gets
                # the near-term rotation so it still looks "current".
                "pickupDate": l["pickupDate"] if is_60day else _fresh_pickup(tick + i),
                "deliveryDeadline": l.get("deliveryDeadline", ""),
                "miles": l["miles"],
                "rate": l["rate"],
                "weightLbs": l.get("weightLbs", 38000),
                "commodity": l.get("commodity", "General Freight"),
                "requirements": l.get("requirements", []),
                "broker": l.get("broker", "NetMile Dataset"),
                "status": "open",
                "source": "dataset_60day" if is_60day else "dataset",
            }
        )
    return out


def market_docs_from_dataset() -> list[dict]:
    """
    Return per-city market intelligence documents derived from real
    outbound load density + average rate in the dataset. Shape matches
    what app/jobs/live_data_job.tick_markets writes into db.markets.
    """
    markets = _all_markets()
    docs: list[dict] = []
    for city, m in markets.items():
        docs.append(
            {
                "city": city,
                "lat": m.get("lat", 0),
                "lng": m.get("lng", 0),
                "score": m["score"],
                "loadsPerDay": m["loadsPerDay"],
                "avgRatePerMile": m["avgRatePerMile"],
                "description": m.get("description", ""),
                "updatedFromSource": "dataset",
            }
        )
    return docs
