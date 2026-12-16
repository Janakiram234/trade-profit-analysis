import zipfile
from pathlib import Path
import pandas as pd

RAW_DIR = Path("data/raw")

def load_raw_frames() -> list[pd.DataFrame]:
    zips = sorted(RAW_DIR.glob("KFA_tomato_trades*.zip"))
    if not zips:
        raise FileNotFoundError(f"Place KFA_tomato_trades*.zip in {RAW_DIR.resolve()}")
    zip_path = zips[0]
    frames = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        csv_files = sorted(f for f in zf.namelist() if f.lower().endswith(".csv") and not f.startswith("__MACOSX"))
        print(f"Zip: {zip_path.name} ({len(csv_files)} CSV files)")
        for fname in csv_files:
            with zf.open(fname) as f:
                df = pd.read_csv(f, dtype=str)
                df["_SOURCE_FILE"] = Path(fname).name
                frames.append(df)
                print(f"  - {Path(fname).name}: {len(df)} rows")
    return frames

def main() -> None:
    df = pd.concat(load_raw_frames(), ignore_index=True)
    print(f"\nTotal rows: {len(df)}")
    print(f"Columns: {list(df.columns)}")
    print(f"Exact duplicates (excl. file): {df.drop(columns=['_SOURCE_FILE']).duplicated().sum()}")

    for col in ["TYPE", "VARIETY", "GRADE", "UNIT", "MARKET"]:
        if col in df.columns:
            print(f"\n--- {col} ---")
            print(df[col].value_counts(dropna=False).to_string())

    if "REJECT_PCT" in df.columns:
        print("\n--- REJECT_PCT (top 25) ---")
        print(df["REJECT_PCT"].value_counts(dropna=False).head(25).to_string())

    # Show any extra columns (e.g., payment date / status) safely
    known = {"TXN_NO", "TXN_DATE", "TYPE", "PARTY_NAME", "MOBILE", "VARIETY", "GRADE", "QTY", "UNIT", "RATE", "AMOUNT", "MARKET", "REJECT_PCT", "TRUCK_NO", "_SOURCE_FILE"}
    extra = [c for c in df.columns if c not in known]
    if extra:
        print(f"\n--- Extra columns found: {extra} ---")
        for col in extra:
            print(f"\n{col} sample/counts:")
            print(df[col].value_counts(dropna=False).head(15).to_string())

    # Check QTY * RATE vs AMOUNT consistency (critical for Rule 2!)
    qty = pd.to_numeric(df["QTY"], errors="coerce")
    rate = pd.to_numeric(df["RATE"], errors="coerce")
    amt = pd.to_numeric(df["AMOUNT"], errors="coerce")
    print(f"\n--- Numeric & Rule 2 Check ---")
    print(f"RATE < 50: {(rate < 50).sum()} | 50..1000: {((rate >= 50) & (rate <= 1000)).sum()} | > 1000: {(rate > 1000).sum()} | NaN: {rate.isna().sum()}")
    print(f"|QTY*RATE - AMOUNT| > 1: {((qty * rate - amt).abs() > 1).sum()}")

if __name__ == "__main__":
    main()
