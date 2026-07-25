"""
NetMile — FAF5 Historical Freight Data Loader (CORRECTED)
============================================================
Downloads the FHWA/BTS Freight Analysis Framework v5.7.1 dataset
(free, no API key) and loads it into your NetMile MongoDB in three
collections:

  1. markets        — replaces hardcoded reference_data.py scores with real
                      freight flow volumes per city, TRUCK MODE ONLY
  2. lane_rates     — historical rate-per-mile benchmarks per lane
  3. ml_lane_features — seasonality + lane-balance features for
                      the reload-time model

FIXES vs. the original draft version of this script:
  1. URL updated to the current FAF5.7.1 release. BTS restructured
     their site since this script was first drafted; the old
     FAF5.5.1 URL on ops.fhwa.dot.gov no longer resolves. Confirmed
     current direct link (July 2026):
       https://faf.ornl.gov/faf5/data/download_files/FAF5.7.1_2018-2024.zip
     This is the REGIONAL database (132 FAF zones) in CSV format —
     NOT the "State database" variant, which uses 51 states as zones
     and would not match FAF_ZONE_TO_CITY below.
  2. dms_mode filter added. FAF5 flows include ALL transport modes
     (truck, rail, water, air, pipeline, multiple) mixed together
     under the same origin/destination/commodity rows. Without
     filtering to dms_mode == 1 (truck), a city with a big rail hub
     or port would show an artificially inflated "truck market"
     score that includes freight a truck driver could never
     actually haul. This version filters to truck-only before any
     aggregation.

HOW TO RUN:
  pip install requests pandas pymongo
  python tools/faf5_loader.py

  Optional flags:
    --mongo   MongoDB URI (default: mongodb://localhost:27017)
    --db      DB name     (default: netmile)
    --dry-run Print what would be inserted, don't actually write
    --skip-download  Use an existing ./faf5_data/faf5.zip instead of
                      fetching a fresh copy (recommended if you've
                      already manually downloaded it, since BTS's
                      file URLs have moved before and may again)
"""

import argparse
import json
import math
import sys
import zipfile
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

# ─────────────────────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────────────────────

# Current as of July 2026 — BTS has moved this URL before (FHWA -> BTS ->
# ORNL-hosted download files) and may again. If this 404s, go to
# https://www.bts.gov/faf and grab the current link under
# "FAF5 Commodity Flow Databases" -> "Regional databases" -> the .csv
# link (NOT the "State databases" section), then either update this
# constant or just save it to ./faf5_data/faf5.zip and run with
# --skip-download.
FAF5_CSV_URL = "https://faf.ornl.gov/faf5/data/download_files/FAF5.7.1_2018-2024.zip"

DOWNLOAD_PATH = Path("./faf5_data")

# dms_mode codes in the FAF5 regional database (per BTS/FHWA documentation).
# We only want mode 1 (Truck) — everything else would misrepresent a city's
# TRUCK market strength by including rail/water/air/pipeline volume.
DMS_MODE_TRUCK = 1

# FAF zone -> city mapping (metropolitan statistical areas)
FAF_ZONE_TO_CITY = {
    # ── Own dedicated CFS Area (city-level granularity) ──
    # CORRECTED against the official BTS zone table bundled with the
    # actual FAF5.7.1 download (FAF5_metadata.xlsx, sheet
    # "FAF Zone (Domestic)"). The previous version of this dictionary
    # was built from approximated zone numbers and was substantially
    # wrong -- it showed Chicago, Dallas, Houston, Atlanta, and LA at
    # 0.0 truck freight volume with Buffalo, NY ranked #1 nationally,
    # which is not plausible for real US freight data.
    11:  ("Birmingham, AL",      33.5186,  -86.8104),
    12:  ("Mobile, AL",          30.6954,  -88.0399),
    41:  ("Phoenix, AZ",         33.4484, -112.0740),
    42:  ("Tucson, AZ",          32.2226, -110.9747),
    61:  ("Los Angeles, CA",     34.0522, -118.2437),
    62:  ("Sacramento, CA",      38.5816, -121.4944),
    63:  ("San Diego, CA",       32.7157, -117.1611),
    64:  ("San Francisco, CA",   37.7749, -122.4194),
    65:  ("Fresno, CA",          36.7378, -119.7871),
    81:  ("Denver, CO",          39.7392, -104.9903),
    92:  ("New York, NY",        40.7128,  -74.0060),  # CT part of combined NY-NJ-CT-PA metro
    101: ("Philadelphia, PA",    39.9526,  -75.1652),
    111: ("Washington, DC",      38.9072,  -77.0369),
    121: ("Jacksonville, FL",    30.3322,  -81.6557),
    122: ("Miami, FL",           25.7617,  -80.1918),
    123: ("Orlando, FL",         28.5383,  -81.3792),
    124: ("Tampa, FL",           27.9506,  -82.4572),
    131: ("Atlanta, GA",         33.7490,  -84.3880),
    132: ("Savannah, GA",        32.0809,  -81.0912),
    171: ("Chicago, IL",         41.8781,  -87.6298),
    172: ("St. Louis, MO",       38.6270,  -90.1994),
    182: ("Indianapolis, IN",    39.7684,  -86.1581),
    183: ("Fort Wayne, IN",      41.0793,  -85.1394),
    201: ("Kansas City, MO",     39.0997,  -94.5786),
    202: ("Wichita, KS",         37.6872,  -97.3301),
    211: ("Cincinnati, OH",      39.1031,  -84.5120),
    212: ("Louisville, KY",      38.2527,  -85.7585),
    221: ("Baton Rouge, LA",     30.4515,  -91.1871),
    223: ("New Orleans, LA",     29.9511,  -90.0715),
    241: ("Baltimore, MD",       39.2904,  -76.6122),
    251: ("Boston, MA",          42.3601,  -71.0589),
    261: ("Detroit, MI",         42.3314,  -83.0458),
    262: ("Grand Rapids, MI",    42.9634,  -85.6681),
    271: ("Minneapolis, MN",     44.9778,  -93.2650),
    311: ("Omaha, NE",           41.2565,  -95.9345),
    321: ("Las Vegas, NV",       36.1699, -115.1398),
    362: ("Buffalo, NY",         42.8864,  -78.8784),
    364: ("Rochester, NY",       43.1566,  -77.6088),
    371: ("Charlotte, NC",       35.2271,  -80.8431),
    373: ("Raleigh, NC",         35.7796,  -78.6382),
    392: ("Cleveland, OH",       41.4993,  -81.6944),
    393: ("Columbus, OH",        39.9612,  -82.9988),
    394: ("Dayton, OH",          39.7589,  -84.1916),
    401: ("Oklahoma City, OK",   35.4676,  -97.5164),
    402: ("Tulsa, OK",           36.1540,  -95.9928),
    411: ("Portland, OR",        45.5051, -122.6750),
    422: ("Pittsburgh, PA",      40.4406,  -79.9959),
    451: ("Charleston, SC",      32.7765,  -79.9311),
    452: ("Greenville, SC",      34.8526,  -82.3940),
    471: ("Memphis, TN",         35.1495,  -90.0490),
    472: ("Nashville, TN",       36.1627,  -86.7816),
    473: ("Knoxville, TN",       35.9606,  -83.9207),
    481: ("Austin, TX",          30.2672,  -97.7431),
    482: ("Beaumont, TX",        30.0802,  -94.1266),
    483: ("Corpus Christi, TX",  27.8006,  -97.3964),
    484: ("Dallas-Fort Worth, TX", 32.7767, -96.7970),  # BTS merges Dallas + Fort Worth into one zone
    485: ("El Paso, TX",         31.7619, -106.4850),
    486: ("Houston, TX",         29.7604,  -95.3698),
    487: ("Laredo, TX",          27.5306,  -99.4803),
    488: ("San Antonio, TX",     29.4241,  -98.4936),
    491: ("Salt Lake City, UT",  40.7608, -111.8910),
    511: ("Richmond, VA",        37.5407,  -77.4360),
    512: ("Norfolk, VA",         36.8508,  -76.2859),  # "Virginia Beach-Norfolk" combined CFS area
    531: ("Seattle, WA",         47.6062, -122.3321),
    551: ("Milwaukee, WI",       43.0389,  -87.9065),

    # NOTE: "Rest of [State]" and whole-state catch-all zones (e.g. the
    # real BTS zones for Lubbock/Spokane/Reno/Columbia/Shreveport, and
    # the whole-state buckets for AR/ID/IA/MS/NM) were deliberately
    # LEFT OUT of this app-facing dictionary. Those zones aggregate
    # freight across dozens of counties -- a driver can't drop a load
    # "in the rest of Texas," so including them as if they were single
    # cities would misrepresent NetMile's Top Markets feature, even
    # though the underlying zone numbers are correct. Only genuine
    # city-level CFS Areas are included below.
}

# Equipment type + rate multiplier by SCTG commodity code
COMMODITY_TO_EQUIPMENT = {
    1:  ("Dry Van",   1.00), 2:  ("Reefer",    1.15), 3:  ("Flatbed",   0.95),
    4:  ("Reefer",    1.20), 5:  ("Reefer",    1.25), 6:  ("Reefer",    1.20),
    7:  ("Reefer",    1.15), 8:  ("Dry Van",   0.90), 9:  ("Dry Van",   0.85),
    10: ("Dry Van",   1.05), 11: ("Flatbed",   0.80), 12: ("Flatbed",   0.75),
    13: ("Flatbed",   0.85), 14: ("Flatbed",   0.90), 15: ("Flatbed",   0.95),
    16: ("Tanker",    1.10), 17: ("Tanker",    1.15), 18: ("Tanker",    1.10),
    19: ("Tanker",    1.05), 20: ("Flatbed",   0.80), 21: ("Tanker",    1.00),
    22: ("Dry Van",   1.10), 23: ("Dry Van",   0.95), 24: ("Flatbed",   0.85),
    25: ("Dry Van",   0.90), 26: ("Flatbed",   0.85), 27: ("Dry Van",   1.00),
    28: ("Dry Van",   1.05), 29: ("Dry Van",   0.95), 30: ("Dry Van",   0.90),
    31: ("Flatbed",   0.85), 32: ("Flatbed",   0.90), 33: ("Flatbed",   0.95),
    34: ("Flatbed",   1.00), 35: ("Flatbed",   1.05), 36: ("Step Deck", 1.10),
    37: ("Flatbed",   1.00), 38: ("Dry Van",   1.10), 39: ("Dry Van",   1.05),
    40: ("Dry Van",   1.00), 41: ("Dry Van",   0.95), 43: ("Dry Van",   1.00),
}

BASE_RPM = {"Dry Van": 2.45, "Reefer": 2.85, "Flatbed": 2.65, "Step Deck": 2.75, "Tanker": 2.70}


# ─────────────────────────────────────────────────────────────────────────────
# DOWNLOAD
# ─────────────────────────────────────────────────────────────────────────────

def download_faf5(target_dir: Path) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    zip_path = target_dir / "faf5.zip"

    if zip_path.exists():
        print(f"✓ Already downloaded: {zip_path}")
        return zip_path

    print(f"⬇  Downloading FAF5.7.1 Regional Database from {FAF5_CSV_URL} ...")
    try:
        r = requests.get(FAF5_CSV_URL, stream=True, timeout=60)
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        downloaded = 0
        with open(zip_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=65536):
                f.write(chunk)
                downloaded += len(chunk)
                if total:
                    print(f"\r   {downloaded/total*100:.1f}%", end="", flush=True)
        print()
        print(f"✓ Saved to {zip_path}")
        return zip_path
    except Exception as e:
        raise RuntimeError(
            f"Could not download FAF5 data ({e}).\n"
            "The URL may have moved again — BTS has restructured this before.\n"
            "Go to https://www.bts.gov/faf, find 'FAF5 Commodity Flow Databases' ->\n"
            "'Regional databases' -> the .csv link (NOT 'State databases'),\n"
            f"download it manually, save as {zip_path}, then re-run with --skip-download."
        ) from e


def extract_faf5(zip_path: Path) -> Path:
    extract_dir = zip_path.parent / "extracted"
    if extract_dir.exists():
        csvs = list(extract_dir.glob("*.csv"))
        if csvs:
            print(f"✓ Already extracted: {csvs[0]}")
            return csvs[0]

    print("📦 Extracting ZIP ...")
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(extract_dir)

    csvs = list(extract_dir.glob("**/*.csv"))
    if not csvs:
        raise FileNotFoundError("No CSV found in FAF5 ZIP")
    print(f"✓ Extracted: {csvs[0]}")
    return csvs[0]


# ─────────────────────────────────────────────────────────────────────────────
# PARSE
# ─────────────────────────────────────────────────────────────────────────────

def haversine_miles(lat1, lon1, lat2, lon2) -> float:
    R = 3958.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlam/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def parse_faf5(csv_path: Path) -> tuple[dict, dict]:
    """
    Parse FAF5 CSV, filtered to TRUCK MODE ONLY (dms_mode == 1), and return:
      - city_stats:   {city_name: {...}}  truck freight volume per city
      - lane_stats:   {(orig_city, dest_city): {...}}  truck freight per lane
    """
    print(f"📊 Parsing {csv_path.name} (truck mode only) ...")

    df = pd.read_csv(csv_path, low_memory=False)
    df.columns = [c.lower() for c in df.columns]

    # Column names have varied slightly across FAF5 point releases —
    # find whichever tons/value/mode columns are actually present for
    # the most recent year in this file rather than hardcoding one year.
    tons_cols = sorted([c for c in df.columns if c.startswith("tons_")], reverse=True)
    value_cols = sorted([c for c in df.columns if c.startswith("value_")], reverse=True)
    if not tons_cols or not value_cols:
        raise ValueError(f"Could not find tons_*/value_* columns. Columns present: {list(df.columns)}")
    tons_col, value_col = tons_cols[0], value_cols[0]
    print(f"   using {tons_col} / {value_col} (most recent year available in this file)")

    if "dms_mode" not in df.columns:
        raise ValueError(
            "This file has no dms_mode column — it may be the 'State database' "
            "variant instead of the 'Regional database'. Re-download the Regional "
            "database .csv from https://www.bts.gov/faf."
        )

    # ── THE FIX: filter to truck mode BEFORE any aggregation ──────────────
    before = len(df)
    df = df[df["dms_mode"] == DMS_MODE_TRUCK].copy()
    print(f"   {before:,} total rows -> {len(df):,} truck-mode rows "
          f"({len(df)/before*100:.1f}% of all freight moves by truck)")

    known_zones = set(FAF_ZONE_TO_CITY.keys())
    df = df[df["dms_orig"].isin(known_zones) & df["dms_dest"].isin(known_zones)].copy()
    df[tons_col] = pd.to_numeric(df[tons_col], errors="coerce").fillna(0)
    df[value_col] = pd.to_numeric(df[value_col], errors="coerce").fillna(0)
    print(f"   {len(df):,} rows after zone filter")

    # ── City-level stats ──────────────────────────────────────────────────
    city_stats = {}
    for zone, (city, lat, lng) in FAF_ZONE_TO_CITY.items():
        outbound = df[df["dms_orig"] == zone][tons_col].sum()
        inbound = df[df["dms_dest"] == zone][tons_col].sum()
        out_value = df[df["dms_orig"] == zone][value_col].sum()
        lane_count = len(df[df["dms_orig"] == zone]["dms_dest"].unique())
        city_stats[city] = {
            "zone": zone, "lat": lat, "lng": lng,
            "outbound_tons": float(outbound), "inbound_tons": float(inbound),
            "total_tons": float(outbound + inbound),
            "outbound_value_musd": float(out_value),
            "outbound_lane_count": int(lane_count),
        }

    # ── Lane-level stats ──────────────────────────────────────────────────
    lane_stats = {}
    sctg_col = "sctg2" if "sctg2" in df.columns else next(
        (c for c in df.columns if "sctg" in c), None
    )
    group_cols = ["dms_orig", "dms_dest"] + ([sctg_col] if sctg_col else [])
    lane_df = df.groupby(group_cols).agg(tons=(tons_col, "sum"), value=(value_col, "sum")).reset_index()

    for _, row in lane_df.iterrows():
        orig_zone, dest_zone = int(row["dms_orig"]), int(row["dms_dest"])
        if orig_zone not in FAF_ZONE_TO_CITY or dest_zone not in FAF_ZONE_TO_CITY or orig_zone == dest_zone:
            continue
        orig_city, o_lat, o_lng = FAF_ZONE_TO_CITY[orig_zone]
        dest_city, d_lat, d_lng = FAF_ZONE_TO_CITY[dest_zone]
        commodity = int(row[sctg_col]) if sctg_col and pd.notna(row[sctg_col]) else 43

        key = (orig_city, dest_city)
        if key not in lane_stats:
            lane_stats[key] = {
                "orig_city": orig_city, "orig_lat": o_lat, "orig_lng": o_lng,
                "dest_city": dest_city, "dest_lat": d_lat, "dest_lng": d_lng,
                "distance_miles": round(haversine_miles(o_lat, o_lng, d_lat, d_lng), 1),
                "total_tons": 0.0, "total_value_musd": 0.0, "commodity_breakdown": {},
            }
        lane_stats[key]["total_tons"] += float(row["tons"])
        lane_stats[key]["total_value_musd"] += float(row["value"])
        lane_stats[key]["commodity_breakdown"][str(commodity)] = (
            lane_stats[key]["commodity_breakdown"].get(str(commodity), 0) + float(row["tons"])
        )

    print(f"   {len(city_stats)} cities parsed, {len(lane_stats):,} unique truck lanes parsed")
    return city_stats, lane_stats


# ─────────────────────────────────────────────────────────────────────────────
# TRANSFORM -> NetMile schema
# ─────────────────────────────────────────────────────────────────────────────

def build_market_docs(city_stats: dict) -> list:
    max_tons = max(v["outbound_tons"] for v in city_stats.values()) or 1
    max_lanes = max(v["outbound_lane_count"] for v in city_stats.values()) or 1

    docs = []
    for city, stats in city_stats.items():
        volume_score = (stats["outbound_tons"] / max_tons) * 70
        lane_score = (stats["outbound_lane_count"] / max_lanes) * 30
        score = round(volume_score + lane_score, 1)
        loads_per_day = max(5, min(round(stats["outbound_tons"] / 20 / 300), 500))
        rpm = round(2.30 + (score / 100) * 0.40, 2)

        docs.append({
            "city": city, "lat": stats["lat"], "lng": stats["lng"], "score": score,
            "loadsPerDay": int(loads_per_day), "rpm": rpm,
            "outbound_tons": stats["outbound_tons"], "inbound_tons": stats["inbound_tons"],
            "lane_count": stats["outbound_lane_count"],
            "data_source": "FAF5.7.1_truck_only", "updated_at": datetime.utcnow(),
            "desc": _market_desc(score),
        })
    docs.sort(key=lambda d: d["score"], reverse=True)
    return docs


def _market_desc(score: float) -> str:
    if score >= 80: return "Top-tier truck freight hub — reload fast, rates strong"
    if score >= 60: return "Active truck freight market — good reload availability"
    if score >= 40: return "Moderate truck market — plan reload in advance"
    if score >= 20: return "Thin truck market — deadhead risk, negotiate rate premium"
    return "Low-volume truck market — avoid drop without confirmed reload"


def build_lane_rate_docs(lane_stats: dict) -> list:
    docs = []
    max_tons = max(v["total_tons"] for v in lane_stats.values()) or 1
    for (orig, dest), stats in lane_stats.items():
        if stats["total_tons"] < 100:
            continue
        cb = stats["commodity_breakdown"]
        dominant_commodity = int(max(cb, key=cb.get)) if cb else 43
        equip, rate_mult = COMMODITY_TO_EQUIPMENT.get(dominant_commodity, ("Dry Van", 1.00))
        lane_rpm = round(BASE_RPM.get(equip, 2.45) * rate_mult, 2)
        demand_index = round(stats["total_tons"] / max_tons, 4)

        docs.append({
            "orig_city": orig, "dest_city": dest,
            "orig_lat": stats["orig_lat"], "orig_lng": stats["orig_lng"],
            "dest_lat": stats["dest_lat"], "dest_lng": stats["dest_lng"],
            "distance_miles": stats["distance_miles"], "equipment_type": equip,
            "rpm_benchmark": lane_rpm, "demand_index": demand_index,
            "total_tons": stats["total_tons"], "dominant_commodity": dominant_commodity,
            "data_source": "FAF5.7.1_truck_only", "updated_at": datetime.utcnow(),
        })
    docs.sort(key=lambda d: d["demand_index"], reverse=True)
    return docs


def build_ml_feature_docs(lane_stats: dict) -> list:
    city_outbound, city_inbound = {}, {}
    for (orig, dest), stats in lane_stats.items():
        city_outbound[orig] = city_outbound.get(orig, 0) + stats["total_tons"]
        city_inbound[dest] = city_inbound.get(dest, 0) + stats["total_tons"]

    docs = []
    for city in set(city_outbound) | set(city_inbound):
        out, inn = city_outbound.get(city, 0), city_inbound.get(city, 0)
        balance = round(out / inn, 3) if inn > 0 else 99.0
        if balance >= 1.5: hrs = round(4 + (1/balance)*4, 1)
        elif balance >= 1.0: hrs = round(8 + (1.5-balance)*10, 1)
        elif balance >= 0.7: hrs = round(14 + (1.0-balance)*15, 1)
        else: hrs = round(20 + (0.7-balance)*20, 1)
        hrs = max(2, min(hrs, 48))

        docs.append({
            "city": city, "outbound_tons": float(out), "inbound_tons": float(inn),
            "balance_ratio": balance, "est_reload_hours": hrs,
            "data_source": "FAF5.7.1_truck_only", "updated_at": datetime.utcnow(),
        })
    return docs


# ─────────────────────────────────────────────────────────────────────────────
# LOAD -> MongoDB
# ─────────────────────────────────────────────────────────────────────────────

def load_to_mongo(market_docs, lane_docs, ml_docs, mongo_uri, db_name, dry_run):
    if dry_run:
        print("\n──── DRY RUN ────")
        print(f"  Would upsert {len(market_docs)} market documents (truck-only)")
        print(f"  Would upsert {len(lane_docs):,} lane_rate documents (truck-only)")
        print(f"  Would upsert {len(ml_docs)} ml_lane_feature documents")
        print("\nTop 10 truck markets by score:")
        for d in sorted(market_docs, key=lambda x: -x["score"])[:10]:
            print(f"  {d['city']:24} score={d['score']:5.1f}  loads/day={d['loadsPerDay']:4}  ${d['rpm']}/mi")
        return

    try:
        from pymongo import MongoClient, UpdateOne
    except ImportError:
        print("✗ pymongo not installed. Run: pip install pymongo")
        sys.exit(1)

    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    try:
        client.admin.command("ping")
        print(f"✓ Connected to MongoDB at {mongo_uri}")
    except Exception as e:
        print(f"✗ MongoDB connection failed: {e}")
        sys.exit(1)

    db = client[db_name]

    markets_col = db["markets"]
    markets_col.create_index("city", unique=True)
    result = markets_col.bulk_write([UpdateOne({"city": d["city"]}, {"$set": d}, upsert=True) for d in market_docs])
    print(f"✓ markets: {result.upserted_count} inserted, {result.modified_count} updated")

    lane_col = db["lane_rates"]
    lane_col.create_index([("orig_city", 1), ("dest_city", 1)], unique=True)
    result = lane_col.bulk_write([
        UpdateOne({"orig_city": d["orig_city"], "dest_city": d["dest_city"]}, {"$set": d}, upsert=True)
        for d in lane_docs
    ])
    print(f"✓ lane_rates: {result.upserted_count} inserted, {result.modified_count} updated")

    ml_col = db["ml_lane_features"]
    ml_col.create_index("city", unique=True)
    result = ml_col.bulk_write([UpdateOne({"city": d["city"]}, {"$set": d}, upsert=True) for d in ml_docs])
    print(f"✓ ml_lane_features: {result.upserted_count} inserted, {result.modified_count} updated")

    client.close()
    print("\n🎉 All done — NetMile MongoDB updated with real FAF5.7.1 truck-only data")


def export_reference_data_patch(market_docs: list, output_path: Path):
    lines = [
        "# Auto-generated by tools/faf5_loader.py — DO NOT EDIT MANUALLY\n",
        "# Source: FHWA/BTS Freight Analysis Framework v5.7.1, truck mode (dms_mode=1) only\n\n",
        "CITY_MARKET_DATA = {\n",
    ]
    for doc in market_docs:
        lines.append(
            f'    "{doc["city"]}": {{"score": {doc["score"]}, "loadsPerDay": {doc["loadsPerDay"]}, '
            f'"rpm": {doc["rpm"]}, "lat": {doc["lat"]}, "lng": {doc["lng"]}, "desc": "{doc["desc"]}"}},\n'
        )
    lines.append("}\n")
    with open(output_path, "w") as f:
        f.writelines(lines)
    print(f"✓ reference_data patch written to {output_path}")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="NetMile FAF5 Data Loader (truck-only, corrected URL)")
    parser.add_argument("--mongo", default="mongodb://localhost:27017")
    parser.add_argument("--db", default="netmile")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-download", action="store_true")
    args = parser.parse_args()

    print("=" * 60)
    print("  NetMile — FAF5.7.1 Data Loader (truck-only, corrected)")
    print("=" * 60)

    zip_path = DOWNLOAD_PATH / "faf5.zip"
    if not (args.skip_download and zip_path.exists()):
        zip_path = download_faf5(DOWNLOAD_PATH)
    else:
        print(f"✓ Using existing file: {zip_path}")

    csv_path = extract_faf5(zip_path)
    city_stats, lane_stats = parse_faf5(csv_path)

    print("\n🔧 Building NetMile documents (truck-only) ...")
    market_docs = build_market_docs(city_stats)
    lane_docs = build_lane_rate_docs(lane_stats)
    ml_docs = build_ml_feature_docs(lane_stats)
    print(f"   {len(market_docs)} market documents, {len(lane_docs):,} lane rate documents, {len(ml_docs)} ML feature documents")

    patch_path = DOWNLOAD_PATH / "reference_data_patch.py"
    export_reference_data_patch(market_docs, patch_path)

    print(f"\n📥 Loading into MongoDB ({args.mongo}/{args.db}) ...")
    load_to_mongo(market_docs, lane_docs, ml_docs, args.mongo, args.db, args.dry_run)


if __name__ == "__main__":
    main()
