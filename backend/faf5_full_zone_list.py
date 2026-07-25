"""
Prints the COMPLETE 132-row official FAF Zone (Domestic) table, no
matching logic, no filtering — just the raw truth from BTS's own file.
Used to manually resolve the 13 cities the auto-matcher missed, and to
fix the Jackson/Jacksonville false-positive collision.
"""
import pandas as pd

path = "faf5_data/extracted/FAF5_metadata.xlsx"
zones = pd.read_excel(path, sheet_name="FAF Zone (Domestic)")
zones.columns = [c.strip() for c in zones.columns]

pd.set_option("display.max_rows", None)
pd.set_option("display.width", 160)
pd.set_option("display.max_colwidth", 60)
print(zones[["Numeric Label", "Short Description", "Long Description"]].to_string(index=False))
