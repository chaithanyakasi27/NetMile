"""
Merges REAL FAF5 market scores into app/data/markets_seed.json --
the ACTUAL live data source for the app's Carrier search results
(confirmed by tracing: live_data_job.py -> market_docs_from_dataset()
-> _all_markets() -> markets_seed.json -> db.markets -> what
carrier_router.py's market_lookup reads).

The earlier merge script targeted reference_data.py's MARKET_BASE,
which turned out to be a separate, unused-by-the-live-path data
source -- this script fixes that mistake by targeting the correct
file.

Run this from netmile-backend-python/ AFTER tools/faf5_loader.py has
generated faf5_data/reference_data_patch.py.

  python merge_faf5_into_markets_seed.py

Prints a summary of every city updated, preserves every city NOT
covered by FAF5 data untouched (all 99 stay -- only matching ones get
real scores), and writes the result back to markets_seed.json.
"""
import json
import sys
from pathlib import Path

PATCH_PATH = Path("faf5_data/reference_data_patch.py")
SEED_PATH = Path("app/data/markets_seed.json")

if not PATCH_PATH.exists():
    print(f"✗ {PATCH_PATH} not found. Run tools/faf5_loader.py first.")
    sys.exit(1)
if not SEED_PATH.exists():
    print(f"✗ {SEED_PATH} not found. Are you running this from netmile-backend-python/?")
    sys.exit(1)

# Load real FAF5 data
patch_ns = {}
exec(PATCH_PATH.read_text(encoding="utf-8"), patch_ns)
faf5_data = patch_ns["CITY_MARKET_DATA"]

# Load the current live seed file
seed = json.loads(SEED_PATH.read_text(encoding="utf-8"))
print(f"markets_seed.json currently has {len(seed)} cities.")
print(f"Real FAF5 data has {len(faf5_data)} cities.\n")

updated = 0
for city_name, real in faf5_data.items():
    targets = [city_name] if city_name in seed else []
    # FAF5 merges Dallas + Fort Worth into one zone -- apply that real
    # combined score to both existing entries, since they're genuinely
    # the same BTS-defined metro area.
    if city_name == "Dallas-Fort Worth, TX":
        targets = [c for c in ("Dallas, TX", "Fort Worth, TX") if c in seed]

    for target in targets:
        old = seed[target]
        seed[target] = {
            "city": target,
            "score": real["score"],
            "loadsPerDay": real["loadsPerDay"],
            "avgRatePerMile": real["rpm"],
            "lat": old.get("lat", real["lat"]),
            "lng": old.get("lng", real["lng"]),
            "description": real["desc"] + " (FAF5.7.1 real data)",
        }
        print(f"  {target:22} score {old['score']:>5} -> {real['score']:<6}  "
              f"loads/day {old['loadsPerDay']:>4} -> {real['loadsPerDay']:<4}")
        updated += 1

print(f"\n{updated} cities updated with real FAF5 data.")
print(f"{len(seed) - updated} cities kept their original dataset-derived scores "
      f"(no FAF5 zone match for them).\n")

SEED_PATH.write_text(json.dumps(seed, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"✓ Wrote merged result to {SEED_PATH}")
print("  All 99 cities preserved -- only matching ones updated with real data.")
print("\nRestart the server for this to take effect (the live_data_job tick")
print("re-reads this file and republishes to db.markets automatically).")
