import re, json, glob
from collections import defaultdict

files = sorted(glob.glob("/tmp/ex_text/text/loads_part_*.txt"))
text = "\n".join(open(f, encoding="utf-8", errors="ignore").read() for f in files)

loads = []

def clean_city(s):
    s = re.sub(r"\s+\d{5}.*$", "", s)            # strip zip + trailing
    s = re.sub(r"\s*\([-\d.,\s]+\)\s*$", "", s)  # strip coords if present
    s = s.strip()
    # normalize "Baltimore,MD" -> "Baltimore, MD"
    s = re.sub(r",(\S)", r", \1", s)
    return s

# FORMAT A
for m in re.finditer(
    r"LOAD (L-\d{7})\s*\n"
    r"\s*Origin\.+:\s*(.+?)\s*\(([-\d.]+),\s*([-\d.]+)\)\s*\n"
    r"\s*Destination\.+:\s*(.+?)\s*\(([-\d.]+),\s*([-\d.]+)\)\s*\n"
    r"\s*Pickup\.+:\s*(.+?)\s+to\s+(.+?)\n"
    r"\s*Delivery\.+:\s*(.+?)\n"
    r"\s*Equipment\.+:\s*(.+?)\n"
    r"\s*Commodity\.+:\s*(.+?)\s*/\s*([\d,]+)\s*lbs\s*\n"
    r"\s*Miles\.+:\s*(\d+)\s*\n"
    r"\s*Rate\.+:\s*\$([\d,]+)\s*\(\$([\d.]+)/mi\)\s*\n"
    r"\s*Requirements:\s*(.+?)\n", text):
    g = m.groups()
    req = [] if g[16].strip().lower() in ("none","") else [x.strip() for x in re.split(r"[;,]", g[16])]
    loads.append(dict(loadRef=g[0], origin=clean_city(g[1]), originLat=float(g[2]), originLng=float(g[3]),
        dest=clean_city(g[4]), destLat=float(g[5]), destLng=float(g[6]),
        pickupDate=g[7].strip()[:10], deliveryDeadline=g[9].strip()[:10],
        equipment=g[10].strip(), commodity=g[11].strip(), weightLbs=float(g[12].replace(",","")),
        miles=float(g[13]), rate=float(g[14].replace(",","")), requirements=req))

# FORMAT B
for m in re.finditer(
    r"=== Load Ref (L-\d{7}) ===\s*\n"
    r"PU:\s*(.+?)\s*\|\s*(.+?)\n"
    r"DEL:\s*(.+?)\s*\|\s*(.+?)\n"
    r"Equip (.+?);\s*(\d+)\s*mi;\s*([\d,]+)#\s*(.+?)\n"
    r"Pay \$([\d,]+)\s*@\s*\$([\d.]+)/mile\s*\n"
    r"Notes:\s*(.+?)\n", text):
    g = m.groups()
    req = [] if g[10].strip().lower() in ("none","") else [g[10].strip()]
    loads.append(dict(loadRef=g[0], origin=clean_city(g[1]), dest=clean_city(g[3]),
        pickupDate=g[2].strip()[:10], deliveryDeadline=g[4].strip()[:10],
        equipment=g[5].strip(), miles=float(g[6]), weightLbs=float(g[7].replace(",","")),
        commodity=g[8].strip(), rate=float(g[9].replace(",","")), requirements=req))

# FORMAT C  (more tolerant)
for m in re.finditer(
    r"(L-\d{7}) \| (.+?) -> (.+?)\n"
    r"\s*pu\s+(\S+ \S+)\s+del\s+(\S+ \S+)\s*\n"
    r"\s*(\w[\w ]*?)\s+(\d+)mi\s+wt\s+(\d+)\s+comm=(.+?)\n"
    r"\s*rate \$([\d,]+)\s+rpm\s+([\d.]+)\s+req\[(.+?)\]", text):
    g = m.groups()
    req = [] if g[11].strip().lower() in ("none","") else [x.strip() for x in g[11].split(",")]
    loads.append(dict(loadRef=g[0], origin=clean_city(g[1]), dest=clean_city(g[2]),
        pickupDate=g[3][:10], deliveryDeadline=g[4][:10],
        equipment=g[5].strip(), miles=float(g[6]), weightLbs=float(g[7]),
        commodity=g[8].strip(), rate=float(g[9].replace(",","")), requirements=req))

# dedupe
seen = {}
for l in loads: seen[l["loadRef"]] = l
loads = list(seen.values())

# Build coordinate lookup from Format A loads (the ones with coords)
coords = {}
for l in loads:
    if "originLat" in l:
        coords[l["origin"]] = (l["originLat"], l["originLng"])
        coords[l["dest"]] = (l["destLat"], l["destLng"])

# Backfill coords onto B/C loads where city name matches
filled = 0
for l in loads:
    if "originLat" not in l and l["origin"] in coords:
        l["originLat"], l["originLng"] = coords[l["origin"]]; filled += 1
    if "destLat" not in l and l["dest"] in coords:
        l["destLat"], l["destLng"] = coords[l["dest"]]

# Add standard fields
for l in loads:
    l.setdefault("originLat", None); l.setdefault("originLng", None)
    l.setdefault("destLat", None); l.setdefault("destLng", None)
    l["broker"] = "NetMile Dataset"
    l["status"] = "open"
    l["source"] = "dataset"
    l["commodity"] = l.get("commodity", "General Freight")

print(f"TOTAL parsed: {len(loads)}")
fmt_counts = defaultdict(int)
print(f"  with coords: {sum(1 for l in loads if l['originLat'] is not None)}")
print(f"  coords backfilled onto B/C: {filled}")

# ---- Real market scores from outbound density ----
out = defaultdict(lambda: {"loads":0, "rpm_sum":0.0, "lat":None, "lng":None})
for l in loads:
    c = l["origin"]
    out[c]["loads"] += 1
    if l["miles"] > 0: out[c]["rpm_sum"] += l["rate"]/l["miles"]
    if l["originLat"] is not None and out[c]["lat"] is None:
        out[c]["lat"], out[c]["lng"] = l["originLat"], l["originLng"]

maxv = max(v["loads"] for v in out.values())
markets = {}
for c, v in out.items():
    if v["loads"] < 8: continue
    density = v["loads"]/maxv
    avg_rpm = v["rpm_sum"]/v["loads"]
    score = max(20, min(99, round(30 + density*55 + min(15,(avg_rpm-2.0)*30))))
    markets[c] = dict(city=c, score=score,
        loadsPerDay=round(v["loads"]/7),  # dataset ~ a week of postings
        avgRatePerMile=round(avg_rpm,2),
        lat=v["lat"] or 0, lng=v["lng"] or 0,
        description=f"{v['loads']} active loads in dataset")

json.dump(loads, open("/tmp/build/loads_dataset.json","w"))
json.dump(markets, open("/tmp/build/markets_dataset.json","w"))
print(f"\nMarket cities scored: {len(markets)}")
print("Saved loads_dataset.json + markets_dataset.json")

import os
print(f"\nFile sizes:")
print(f"  loads: {os.path.getsize('/tmp/build/loads_dataset.json')/1e6:.1f} MB")
print(f"  markets: {os.path.getsize('/tmp/build/markets_dataset.json')/1e3:.0f} KB")
