"""
Reads the OFFICIAL 132-zone table from FAF5_metadata.xlsx and builds a
CORRECTED FAF_ZONE_TO_CITY dictionary, auto-matched against our
existing target city list by name. Prints it ready to paste directly
into tools/faf5_loader.py, replacing the old (wrong) dictionary.

Keeps our existing lat/lng values (those are standalone geographic
facts, unrelated to the zone-numbering bug) — only fixes which zone
ID is attached to which city.
"""
import pandas as pd

# Our existing city list with (lat, lng) — the geography here was never
# wrong, only the zone ID attached to each city was wrong. Add/remove
# cities from this list as needed; the matcher below will find the
# correct zone for anything present in the real BTS table.
TARGET_CITIES = {
    "Washington, DC": (38.9072, -77.0369), "Baltimore, MD": (39.2904, -76.6122),
    "Boston, MA": (42.3601, -71.0589), "Providence, RI": (41.8240, -71.4128),
    "New York, NY": (40.7128, -74.0060), "Newark, NJ": (40.7357, -74.1724),
    "Philadelphia, PA": (39.9526, -75.1652), "Pittsburgh, PA": (40.4406, -79.9959),
    "Buffalo, NY": (42.8864, -78.8784), "Cleveland, OH": (41.4993, -81.6944),
    "Detroit, MI": (42.3314, -83.0458), "Chicago, IL": (41.8781, -87.6298),
    "Milwaukee, WI": (43.0389, -87.9065), "Minneapolis, MN": (44.9778, -93.2650),
    "Kansas City, MO": (39.0997, -94.5786), "St. Louis, MO": (38.6270, -90.1994),
    "Indianapolis, IN": (39.7684, -86.1581), "Columbus, OH": (39.9612, -82.9988),
    "Cincinnati, OH": (39.1031, -84.5120), "Louisville, KY": (38.2527, -85.7585),
    "Memphis, TN": (35.1495, -90.0490), "Nashville, TN": (36.1627, -86.7816),
    "Birmingham, AL": (33.5186, -86.8104), "Atlanta, GA": (33.7490, -84.3880),
    "Charlotte, NC": (35.2271, -80.8431), "Miami, FL": (25.7617, -80.1918),
    "Tampa, FL": (27.9506, -82.4572), "Orlando, FL": (28.5383, -81.3792),
    "Jacksonville, FL": (30.3322, -81.6557), "New Orleans, LA": (29.9511, -90.0715),
    "Houston, TX": (29.7604, -95.3698), "Dallas, TX": (32.7767, -96.7970),
    "San Antonio, TX": (29.4241, -98.4936), "Austin, TX": (30.2672, -97.7431),
    "Fort Worth, TX": (32.7555, -97.3308), "Oklahoma City, OK": (35.4676, -97.5164),
    "Denver, CO": (39.7392, -104.9903), "Phoenix, AZ": (33.4484, -112.0740),
    "Los Angeles, CA": (34.0522, -118.2437), "San Diego, CA": (32.7157, -117.1611),
    "San Francisco, CA": (37.7749, -122.4194), "Sacramento, CA": (38.5816, -121.4944),
    "Seattle, WA": (47.6062, -122.3321), "Portland, OR": (45.5051, -122.6750),
    "Las Vegas, NV": (36.1699, -115.1398), "Salt Lake City, UT": (40.7608, -111.8910),
    "Albuquerque, NM": (35.0844, -106.6504), "El Paso, TX": (31.7619, -106.4850),
    "Tucson, AZ": (32.2226, -110.9747), "Fresno, CA": (36.7378, -119.7871),
    "Mobile, AL": (30.6954, -88.0399), "Wichita, KS": (37.6872, -97.3301),
    "Spokane, WA": (47.6588, -117.4260), "Boise, ID": (43.6150, -116.2023),
    "Reno, NV": (39.5296, -119.8138), "Omaha, NE": (41.2565, -95.9345),
    "Des Moines, IA": (41.5868, -93.6250), "Richmond, VA": (37.5407, -77.4360),
    "Norfolk, VA": (36.8508, -76.2859), "Raleigh, NC": (35.7796, -78.6382),
    "Columbia, SC": (34.0007, -81.0348), "Savannah, GA": (32.0809, -81.0912),
    "Little Rock, AR": (34.7465, -92.2896), "Jackson, MS": (32.2988, -90.1848),
    "Shreveport, LA": (32.5252, -93.7502), "Corpus Christi, TX": (27.8006, -97.3964),
    "Lubbock, TX": (33.5779, -101.8552),
}

path = "faf5_data/extracted/FAF5_metadata.xlsx"
zones = pd.read_excel(path, sheet_name="FAF Zone (Domestic)")
zones.columns = [c.strip() for c in zones.columns]

def find_zone(city_full_name: str):
    """Match e.g. 'Los Angeles, CA' against short descriptions like
    'Los Angeles CA' in the official table."""
    city, state = [p.strip() for p in city_full_name.split(",")]
    needle = f"{city} {state}".lower()
    for _, row in zones.iterrows():
        short = str(row["Short Description"]).lower()
        if short == needle or short.startswith(city.lower()):
            return int(row["Numeric Label"]), row["Short Description"]
    return None, None

print("Matched cities (real zone ID from official BTS table):\n")
corrected = {}
unmatched = []
for city, (lat, lng) in TARGET_CITIES.items():
    zone_id, matched_label = find_zone(city)
    if zone_id is None:
        unmatched.append(city)
        continue
    corrected[zone_id] = (city, lat, lng)
    print(f"  {city:24} -> zone {zone_id:4}  (matched: {matched_label})")

if unmatched:
    print(f"\n⚠ Could not auto-match {len(unmatched)} cities — check spelling against the official table:")
    for c in unmatched:
        print("  -", c)

print("\n\n════ Corrected FAF_ZONE_TO_CITY dict — paste this into faf5_loader.py ════\n")
print("FAF_ZONE_TO_CITY = {")
for zone_id in sorted(corrected):
    city, lat, lng = corrected[zone_id]
    print(f'    {zone_id}: ("{city}", {lat}, {lng}),')
print("}")
