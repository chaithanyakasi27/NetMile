"""
Safely merges REAL FAF5 market scores into reference_data.py's
MARKET_BASE, WITHOUT deleting BROKERS, CITIES, EQUIPMENT_TYPES, or
anything else the rest of the app depends on.

This replaces the earlier bad advice to blindly `copy` the patch file
over the whole reference_data.py -- that patch file uses a different
variable name (CITY_MARKET_DATA) and schema than what the app actually
imports (MARKET_BASE), and overwriting the whole file deleted BROKERS
and other required exports, breaking the server on startup.

Run this from netmile-backend-python/ AFTER you've already run
tools/faf5_loader.py successfully (so faf5_data/reference_data_patch.py
exists with your real 65-city data).

  python merge_faf5_into_reference_data.py

It will print a diff-style summary of every city it updates, then
write the merged result to app/services/reference_data.py --
preserving everything else in the file untouched.
"""
import re
import sys
from pathlib import Path

PATCH_PATH = Path("faf5_data/reference_data_patch.py")
TARGET_PATH = Path("app/services/reference_data.py")

if not PATCH_PATH.exists():
    print(f"✗ {PATCH_PATH} not found. Run tools/faf5_loader.py first (without --dry-run).")
    sys.exit(1)
if not TARGET_PATH.exists():
    print(f"✗ {TARGET_PATH} not found. Are you running this from netmile-backend-python/?")
    sys.exit(1)

# Load the real FAF5 data (CITY_MARKET_DATA dict from the patch file)
patch_ns = {}
exec(PATCH_PATH.read_text(encoding="utf-8"), patch_ns)
faf5_data = patch_ns["CITY_MARKET_DATA"]

# Load the CURRENT reference_data.py as text, so we can surgically
# replace only the MARKET_BASE block and leave everything else intact.
original_text = TARGET_PATH.read_text(encoding="utf-8", errors="replace")

# Extract the current MARKET_BASE dict via exec in an isolated namespace
# (safe here since this is your own local generated code, not external input)
orig_ns = {}
exec(original_text, orig_ns)
market_base = dict(orig_ns.get("MARKET_BASE", {}))
cities_list = orig_ns.get("CITIES", [])
city_names_in_app = {c["city"] for c in cities_list}

print(f"App currently tracks {len(market_base)} cities in MARKET_BASE.")
print(f"Real FAF5 data has {len(faf5_data)} cities.\n")

updated = 0
for city_name, real in faf5_data.items():
    # Special case: FAF5 merges Dallas + Fort Worth into one zone.
    # Apply that real combined score to BOTH existing entries, since
    # they're genuinely the same BTS metro area.
    targets = [city_name] if city_name in market_base else []
    if city_name == "Dallas-Fort Worth, TX":
        targets = [c for c in ("Dallas, TX", "Fort Worth, TX") if c in market_base]

    for target in targets:
        old = market_base[target]
        market_base[target] = {
            "score": real["score"],
            "loadsPerDay": real["loadsPerDay"],
            "rpm": real["rpm"],
            "desc": real["desc"] + " (FAF5.7.1 real data)",
        }
        print(f"  {target:22} score {old['score']:>5} -> {real['score']:<6}  "
              f"loads/day {old['loadsPerDay']:>4} -> {real['loadsPerDay']:<4}")
        updated += 1

print(f"\n{updated} cities updated with real FAF5 data.")
print(f"{len(market_base) - updated} cities kept their original synthetic scores "
      f"(no FAF5 zone match for them).\n")

# Rebuild MARKET_BASE block text and splice it back into the original
# file, leaving every other line (CITIES, BROKERS, etc.) untouched.
lines = ["MARKET_BASE = {\n"]
for city, d in market_base.items():
    lines.append(
        f'    "{city}": {{"score": {d["score"]}, "loadsPerDay": {d["loadsPerDay"]}, '
        f'"rpm": {d["rpm"]}, "desc": "{d["desc"]}"}},\n'
    )
lines.append("}\n")
new_market_base_block = "".join(lines)

pattern = re.compile(r"MARKET_BASE = \{.*?\n\}\n", re.DOTALL)
if not pattern.search(original_text):
    print("✗ Could not find MARKET_BASE block in the original file — aborting, nothing written.")
    sys.exit(1)

merged_text = pattern.sub(new_market_base_block, original_text, count=1)

TARGET_PATH.write_text(merged_text, encoding="utf-8")
print(f"✓ Wrote merged result to {TARGET_PATH}")
print("  CITIES, BROKERS, EQUIPMENT_TYPES, and everything else preserved untouched.")
