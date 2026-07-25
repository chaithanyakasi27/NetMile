"""
Reads the OFFICIAL zone lookup table bundled with your FAF5 download
(FAF5_metadata.xlsx) to find the real zone code -> city name mapping,
instead of guessing. Prints every sheet name and a preview of each,
so we can find which sheet holds the zone list.
"""
import pandas as pd

path = "faf5_data/extracted/FAF5_metadata.xlsx"
xls = pd.ExcelFile(path)
print("Sheets found in FAF5_metadata.xlsx:")
for name in xls.sheet_names:
    print(" -", name)

print()
for name in xls.sheet_names:
    df = pd.read_excel(path, sheet_name=name, nrows=15)
    print(f"\n════ Preview of sheet: {name} ════")
    print(df.to_string())
