import zipfile
from pathlib import Path
import pandas as pd

zip_path = sorted(Path("data/raw").glob("KFA_tomato_trades*.zip"))[0]
frames = []
with zipfile.ZipFile(zip_path) as zf:
    for f in sorted(zf.namelist()):
        if f.endswith(".csv"):
            df = pd.read_csv(zf.open(f), dtype=str)
            df["_FILE"] = Path(f).name
            frames.append(df)
df = pd.concat(frames, ignore_index=True)

# 1. Check test rows (R4)
test_mask = (
    df["TXN_NO"].str.contains("TEST|DUMMY|SAMPLE", case=False, na=False)

    | df["PARTY_NAME"].str.contains("TEST|DUMMY|SAMPLE", case=False, na=False)
    | df["REMARKS"].str.contains("TEST|DUMMY|SAMPLE", case=False, na=False)
)
print(f"Potential test rows: {test_mask.sum()}")
if test_mask.sum() > 0:
    print(df.loc[test_mask, ["TXN_NO", "TXN_DATE", "TYPE", "PARTY_CODE", "QTY", "UNIT", "RATE", "AMOUNT", "REMARKS"]].to_string())

# 2. Check crate deposit rows
cd_mask = df["REMARKS"].str.contains("crate deposit", case=False, na=False)
print(f"\nRows with 'crate deposit' in REMARKS: {cd_mask.sum()}")
print(df.loc[cd_mask, ["TXN_NO", "TYPE", "PARTY_CODE", "QTY", "UNIT", "RATE", "AMOUNT", "REMARKS"]].head(5).to_string())

# 3. Verify QTY_KG * RATE_PER_KG == AMOUNT under Rules 1 & 2
qty = pd.to_numeric(df["QTY"], errors="coerce")
rate = pd.to_numeric(df["RATE"], errors="coerce")
amt = pd.to_numeric(df["AMOUNT"], errors="coerce")

qty_kg = qty.copy()
qty_kg[df["UNIT"] == "Crates"] = qty[df["UNIT"] == "Crates"] * 15
qty_kg[df["UNIT"] == "Qtl"] = qty[df["UNIT"] == "Qtl"] * 100

rate_kg = rate.copy()
rate_kg[(rate >= 50) & (rate <= 1000)] = rate[(rate >= 50) & (rate <= 1000)] / 15.0
rate_kg[rate > 1000] = rate[rate > 1000] / 100.0

mismatch = (qty_kg * rate_kg - amt).abs() > 1.0
print(f"\nRows where |QTY_KG * RATE_PER_KG - AMOUNT| > 1.0: {mismatch.sum()} out of {len(df)}")
if mismatch.sum() > 0:
    print(df.loc[mismatch, ["TXN_NO", "TYPE", "QTY", "UNIT", "RATE", "AMOUNT", "REMARKS"]].head(10).to_string())

# 4. Check DATE formats
print("\nSample raw TXN_DATE formats (10 distinct examples):")
print(df["TXN_DATE"].dropna().drop_duplicates().head(10).to_string())
