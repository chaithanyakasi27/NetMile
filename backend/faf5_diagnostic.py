"""
Diagnostic: shows the top 20 FAF zones by truck freight volume using
their RAW zone codes only — no city name mapping applied. Run this to
sanity-check whether our FAF_ZONE_TO_CITY dictionary's zone numbers
actually correspond to the right cities, before trusting any output
that uses city names.
"""
import pandas as pd
from pathlib import Path

csv_path = Path("faf5_data/extracted/FAF5.7.1_2018-2024.csv")
df = pd.read_csv(csv_path, low_memory=False)
df.columns = [c.lower() for c in df.columns]

tons_col = "tons_2024"
df = df[df["dms_mode"] == 1].copy()  # truck only
df[tons_col] = pd.to_numeric(df[tons_col], errors="coerce").fillna(0)

by_zone = df.groupby("dms_orig")[tons_col].sum().sort_values(ascending=False)
print("Top 20 FAF zones by RAW truck-outbound tonnage (zone code only, no city label):")
print(by_zone.head(20))
