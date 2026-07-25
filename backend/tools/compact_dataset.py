import json, random
loads = json.load(open("/tmp/build/loads_dataset.json"))
random.seed(42)

# Keep a strong, diverse working set: all loads from top markets + a random sample
# Cap at 15000 to keep file ~6MB and boot fast, while staying realistic.
from collections import defaultdict
by_origin = defaultdict(list)
for l in loads: by_origin[l["origin"]].append(l)

# Ensure coverage: up to 200 loads per origin city, then global sample to 15k
kept = []
for city, ls in by_origin.items():
    random.shuffle(ls)
    kept.extend(ls[:200])
random.shuffle(kept)
kept = kept[:15000]

# round floats to keep file small
for l in kept:
    for k in ("originLat","originLng","destLat","destLng"):
        if l[k] is not None: l[k] = round(l[k], 4)

json.dump(kept, open("/tmp/build/loads_seed.json","w"), separators=(",",":"))
import os
print(f"Compact seed: {len(kept)} loads, {os.path.getsize('/tmp/build/loads_seed.json')/1e6:.1f} MB")
print(f"Distinct origin cities: {len(set(l['origin'] for l in kept))}")
print(f"Equipment types: {sorted(set(l['equipment'] for l in kept))}")
print(f"Sample load:")
print(json.dumps(kept[0], indent=2))
