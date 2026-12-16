import argparse
from pathlib import Path

import pandas as pd

from pipeline.validate import validate_trades


REQUIRED_COLUMNS = {"trade_id", "quantity", "price", "profit"}
OUTPUT_COLUMNS = ["trade_id", "symbol", "trade_date", "quantity", "price", "profit"]


def normalize_trades(trades: pd.DataFrame) -> pd.DataFrame:
    missing = REQUIRED_COLUMNS - set(trades.columns)
    if missing:
        raise ValueError(f"Input is missing required columns: {', '.join(sorted(missing))}")

    normalized = trades.copy()
    if "symbol" not in normalized:
        normalized["symbol"] = "UNKNOWN"
    normalized["symbol"] = normalized["symbol"].fillna("UNKNOWN").astype(str)

    if "trade_date" not in normalized:
        normalized["trade_date"] = None
    else:
        parsed_dates = pd.to_datetime(normalized["trade_date"], errors="raise")
        normalized["trade_date"] = parsed_dates.dt.date

    trade_ids = normalized["trade_id"].astype("string").str.strip()
    if trade_ids.isna().any() or trade_ids.eq("").any():
        raise ValueError("trade_id values must be present and non-empty")
    normalized["trade_id"] = trade_ids.astype(str)
    for column in ("quantity", "price", "profit"):
        normalized[column] = pd.to_numeric(normalized[column], errors="raise")

    normalized = normalized[OUTPUT_COLUMNS]
    return validate_trades(normalized)


def read_trades(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    if path.suffix.lower() in {".parquet", ".pq"}:
        return pd.read_parquet(path)
    raise ValueError(f"Unsupported input format: {path.suffix or '(no extension)'}")


def ingest_file(input_path: Path, output_path: Path) -> pd.DataFrame:
    if not input_path.is_file():
        raise FileNotFoundError(f"Trade input file not found: {input_path}")
    trades = normalize_trades(read_trades(input_path))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    trades.to_parquet(output_path, index=False)
    return trades


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and clean trade data.")
    parser.add_argument("--input", type=Path, default=Path("data/raw/trades.csv"))
    parser.add_argument("--output", type=Path, default=Path("data/clean/trades.parquet"))
    args = parser.parse_args()
    trades = ingest_file(args.input, args.output)
    print(f"Validated and wrote {len(trades)} trades to {args.output}")


if __name__ == "__main__":
    main()
