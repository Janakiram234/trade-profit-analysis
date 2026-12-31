import argparse
import re
from pathlib import Path

import pandas as pd

from pipeline.farmer_privacy import (
    remove_personal_columns,
    standardise_farmer_code,
)

from pipeline.quantity_standardisation import (
    CRATE_KG,
    QUINTAL_KG,
    standardise_quantity,
)
from pipeline.validate import validate_market_prices, validate_transactions

TYPE_MAP = {
    "PUR": "PURCHASE", "BUY": "PURCHASE", "PURCHASE": "PURCHASE",
    "SALE": "SALE", "DISPATCH": "SALE",
}
VARIETY_MAP = {
    "NATI": "LOCAL", "DESI": "LOCAL", "LOCAL": "LOCAL",
    "1057": "HYBRID", "ARKA RAKSHAK": "HYBRID", "SAAHO": "HYBRID",
    "HY": "HYBRID", "HYBRID": "HYBRID",
}
GRADE_MAP = {
    "1ST": "GRADE_1", "FIRST": "GRADE_1", "A": "GRADE_1", "EXPORT": "GRADE_1",
    "2ND": "GRADE_2", "SECOND": "GRADE_2", "B": "GRADE_2", "MEDIUM": "GRADE_2",
    "3RD": "GRADE_3", "C": "GRADE_3", "GOLA": "GRADE_3", "SAUCE": "GRADE_3",
}
MARKET_MAP = {
    "KOLAR": "Kolar APMC", "KOLAR APMC": "Kolar APMC",
    "CHINTAMANI": "Chintamani APMC", "CHINTAMANI APMC": "Chintamani APMC",
    "HOSUR": "Hosur", "AZADPUR": "Azadpur", "DIRECT-MT": "Direct-MT",
    "SRINIVASPUR POINT": "Srinivaspur point", "KOLAR YARD": "Kolar yard",
    "MULBAGAL POINT": "Mulbagal point",
}
FREIGHT_MAP = {
    "Azadpur": 1.20, "Delhi": 1.20, "Hyderabad": 0.70, "Chennai": 0.70,
    "Kolar APMC": 0.15, "Chintamani APMC": 0.15, "Hosur": 0.15, "Direct-MT": 0.15,
}


def parse_mixed_date(val) -> pd.Timestamp | None:
    if pd.isna(val) or str(val).strip() == "":
        return None
    s = str(val).strip()
    m_ydm = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
    if m_ydm:
        y, p1, p2 = int(m_ydm.group(1)), int(m_ydm.group(2)), int(m_ydm.group(3))
        if p1 > 12:
            return pd.Timestamp(year=y, month=p2, day=p1)
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d-%b-%y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return pd.to_datetime(s, format=fmt)
        except ValueError:
            continue
    return pd.to_datetime(s, dayfirst=True, errors="coerce")


def parse_agmarknet_date(val) -> pd.Timestamp | None:
    if pd.isna(val) or str(val).strip() == "":
        return None
    s = str(val).strip()
    m_iso = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
    if m_iso:
        y, d, m = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
        return pd.Timestamp(year=y, month=m, day=d)
    return pd.to_datetime(s, format="%d-%m-%Y", errors="coerce")


def convert_rate_to_kg(rate: float) -> tuple[float | None, str | None]:
    if pd.isna(rate) or rate <= 0:
        return None, "INVALID_NON_POSITIVE_RATE"
    if rate < 50:
        return round(rate, 4), None
    if 50 <= rate <= 1000:
        return round(rate / CRATE_KG, 4), "RATE_CONVERTED_PER_CRATE"
    if rate > 1000:
        return round(rate / QUINTAL_KG, 4), "RATE_CONVERTED_PER_QUINTAL"
    return None, "RATE_OUT_OF_RULE_2"


def parse_rejection(reject_val, remarks_val, qty_kg: float) -> tuple[float, str | None]:
    if pd.notna(reject_val) and str(reject_val).strip() != "":
        raw_str = str(reject_val).strip()
        cleaned = re.sub(r"(?i)(pct|%)", "", raw_str).strip()
        num = float(cleaned)
        if num <= 15.0:
            note = "REJECT_SUFFIX_STRIPPED" if cleaned != raw_str else None
            return round(num / 100.0, 4), note
        if qty_kg > 0:
            rej_kg = num * CRATE_KG
            return round(min(rej_kg / qty_kg, 1.0), 4), "REJECT_GT15_CONVERTED_FROM_CRATES"
    if pd.notna(remarks_val):
        m = re.search(r"rejected\s+(\d+(?:\.\d+)?)\s*crates?", str(remarks_val), re.IGNORECASE)
        if m and qty_kg > 0:
            rej_kg = float(m.group(1)) * CRATE_KG
            return round(min(rej_kg / qty_kg, 1.0), 4), "REJECT_PARSED_FROM_REMARKS_CRATES"
    return 0.0, None


def ingest_client_files(raw_dir: Path, clean_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    csv_files = sorted(raw_dir.glob("KFA_trades_*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No KFA_trades_*.csv files found in {raw_dir}")

    raw_frames = list()
    for f in csv_files:
        df = pd.read_csv(f)

        # Remove personal information before further processing.
        # BRD R9, R11 and Annexure A.4.
        df = remove_personal_columns(df)

        df["_source_file"] = f.name
        raw_frames.append(df)

    combined = pd.concat(raw_frames, ignore_index=True)
    data_cols = [c for c in combined.columns if c != "_source_file"]
    quarantined_rows, clean_rows = list(), list()
    exact_dup_mask = combined.duplicated(subset=data_cols, keep="first")
    test_mask = (
        combined["TXN_NO"].astype(str).str.contains("TEST", case=False, na=False)
        | combined["REMARKS"].astype(str).str.contains(r"\btest\b", case=False, na=False)
    )
    seen_txn_nos = set()

    for idx, row in combined.iterrows():
        reasons = list()
        txn_no = str(row["TXN_NO"]).strip() if pd.notna(row["TXN_NO"]) else ""
        src_file = row["_source_file"]
        if exact_dup_mask.loc[idx]:
            quarantined_rows.append({"txn_no": txn_no, "source_file": src_file, "reason": "EXACT_DUPLICATE"})
            continue
        if test_mask.loc[idx]:
            quarantined_rows.append({"txn_no": txn_no, "source_file": src_file, "reason": "TEST_ROW"})
            continue
        if not txn_no or txn_no in seen_txn_nos:
            quarantined_rows.append({"txn_no": txn_no, "source_file": src_file, "reason": "CONFLICTING_DUPLICATE_TXN_NO"})
            continue
        txn_dt = parse_mixed_date(row["TXN_DATE"])
        if pd.isna(txn_dt):
            quarantined_rows.append({"txn_no": txn_no, "source_file": src_file, "reason": "UNPARSEABLE_TXN_DATE"})
            continue
        txn_type = TYPE_MAP.get(str(row["TYPE"]).strip().upper() if pd.notna(row["TYPE"]) else "")
        if not txn_type:
            quarantined_rows.append({"txn_no": txn_no, "source_file": src_file, "reason": "UNKNOWN_TYPE"})
            continue
        if str(row["TYPE"]).strip().upper() not in {"PURCHASE", "SALE"}:
            reasons.append("TYPE_NORMALIZED")
        # Standardise farmer identifiers (BRD R9 and R11).
        raw_party_code = row["PARTY_CODE"]

        if txn_type == "PURCHASE":
            try:
                party_code, farmer_note = (
                    standardise_farmer_code(raw_party_code)
                )

            except ValueError as error:
                quarantined_rows.append({
                    "txn_no": txn_no,
                    "source_file": src_file,
                    "reason": str(error),
                })
                continue

            if farmer_note:
                reasons.append(farmer_note)

        else:
            # Preserve existing buyer identifier handling.
            party_code = str(raw_party_code).strip()
        variety = VARIETY_MAP.get(str(row["VARIETY"]).strip().upper() if pd.notna(row["VARIETY"]) else "")
        if not variety:
            quarantined_rows.append({"txn_no": txn_no, "source_file": src_file, "reason": "UNKNOWN_VARIETY"})
            continue
        if str(row["VARIETY"]).strip().upper() not in {"LOCAL", "HYBRID"}:
            reasons.append("VARIETY_MAPPED")
        grade = GRADE_MAP.get(str(row["GRADE"]).strip().upper() if pd.notna(row["GRADE"]) else "")
        if not grade:
            quarantined_rows.append({"txn_no": txn_no, "source_file": src_file, "reason": "UNKNOWN_GRADE"})
            continue
        reasons.append("GRADE_MAPPED")
        # Standardise transaction quantity to kg (BRD R5).
        try:
            qty_kg, qty_note = standardise_quantity(
                row["QTY"],
                row["UNIT"],
            )
        except ValueError:
            quarantined_rows.append({
                "txn_no": txn_no,
                "source_file": src_file,
                "reason": "INVALID_QTY_UNIT",
            })
            continue

        if qty_note:
            reasons.append(qty_note)
        rate_per_kg, rate_note = convert_rate_to_kg(float(row["RATE"]) if pd.notna(row["RATE"]) else -1.0)
        if rate_per_kg is None:
            quarantined_rows.append({"txn_no": txn_no, "source_file": src_file, "reason": rate_note})
            continue
        if rate_note:
            reasons.append(rate_note)
        raw_mkt = str(row["MARKET"]).strip().upper() if pd.notna(row["MARKET"]) else ""
        canon_mkt = MARKET_MAP.get(raw_mkt, raw_mkt if raw_mkt else None)
        collection_point = (canon_mkt or "UNSPECIFIED") if txn_type == "PURCHASE" else None
        destination_market = (canon_mkt or "UNSPECIFIED") if txn_type == "SALE" else None
        freight_rate = 0.0 if txn_type == "PURCHASE" else FREIGHT_MAP.get(destination_market, 0.15)
        reject_pct, rej_note = parse_rejection(row.get("REJECT_PCT"), row.get("REMARKS"), qty_kg)
        if rej_note:
            reasons.append(rej_note)
        rejected_qty_kg = round(qty_kg * reject_pct, 4)
        good_qty_kg = round(qty_kg - rejected_qty_kg, 4)
        gross_amount = round(float(row["AMOUNT"]), 2) if pd.notna(row["AMOUNT"]) else round(qty_kg * rate_per_kg, 2)
        pay_dt = parse_mixed_date(row.get("PAY_DATE"))
        seen_txn_nos.add(txn_no)
        clean_rows.append({
            "txn_no": txn_no, "source_file": src_file, "txn_date": txn_dt.date(), "txn_type": txn_type,
            "party_code": party_code,
            "collection_point": collection_point, "destination_market": destination_market,
            "variety": variety, "grade": grade, "qty_kg": round(qty_kg, 4), "rate_per_kg": rate_per_kg,
            "gross_amount": gross_amount, "reject_pct": reject_pct, "good_qty_kg": good_qty_kg,
            "rejected_qty_kg": rejected_qty_kg, "freight_rate_kg": freight_rate,
            "freight_cost": round(qty_kg * freight_rate, 2),
            "pay_date": pay_dt.date() if pd.notna(pay_dt) else None,
            "days_to_pay": float((pay_dt - txn_dt).days) if pd.notna(pay_dt) else None,
            "truck_no": str(row["TRUCK_NO"]).strip() if pd.notna(row.get("TRUCK_NO")) else None,
            "row_status": "LOADED_WITH_CORRECTION" if reasons else "LOADED",
            "correction_reasons": "; ".join(reasons) if reasons else None,
        })

    clean_df = validate_transactions(pd.DataFrame(clean_rows))
    quarantine_df = pd.DataFrame(quarantined_rows, columns=["txn_no", "source_file", "reason"])
    recon_records = list()
    for f in csv_files:
        fname = f.name
        raw_cnt = len(combined[combined["_source_file"] == fname])
        f_clean = clean_df[clean_df["source_file"] == fname]
        lc = int((f_clean["row_status"] == "LOADED").sum())
        lcorr = int((f_clean["row_status"] == "LOADED_WITH_CORRECTION").sum())
        qc = int((quarantine_df["source_file"] == fname).sum())
        assert raw_cnt == lc + lcorr + qc
        recon_records.append({"source_file": fname, "raw_rows": raw_cnt, "loaded_clean": lc, "loaded_with_correction": lcorr, "quarantined": qc})
    recon_df = pd.DataFrame(recon_records)
    clean_dir.mkdir(parents=True, exist_ok=True)
    clean_df.to_parquet(clean_dir / "transactions_clean.parquet", index=False)
    quarantine_df.to_parquet(clean_dir / "quarantined_rows.parquet", index=False)
    recon_df.to_parquet(clean_dir / "reconciliation_log.parquet", index=False)
    return clean_df, quarantine_df, recon_df


def ingest_agmarknet_files(agmarknet_dir: Path, clean_dir: Path) -> pd.DataFrame:
    files = [f for f in sorted(agmarknet_dir.glob("*")) if f.is_file() and f.suffix.lower() in {".csv", ".xlsx"}]
    if not files:
        raise FileNotFoundError(f"No Agmarknet files found in {agmarknet_dir}")
    frames = list()
    for f in files:
        df = pd.read_excel(f, skiprows=1) if f.read_bytes()[:4].startswith(b"PK") else pd.read_csv(f, skiprows=1)
        df["_source_file"] = f.name
        frames.append(df)
    raw = pd.concat(frames, ignore_index=True)
    raw = raw[raw["Market"].isin(["Kolar APMC", "Chintamani APMC"])].copy()
    # Validate source units before converting market prices.
    if not raw["Price Unit"].eq("Rs./Quintal").fillna(False).all():
        raise ValueError(
            "Unsupported Agmarknet price unit: expected Rs./Quintal"
        )

    if not raw["Arrival Unit"].eq("Metric Tonnes").fillna(False).all():
        raise ValueError(
            "Unsupported Agmarknet arrival unit: expected Metric Tonnes"
        )
    for col in ("Min Price", "Max Price", "Modal Price", "Arrival Quantity"):
        raw[col] = pd.to_numeric(raw[col].astype(str).str.replace(",", "", regex=False), errors="coerce")
    raw["price_date"] = raw["Arrival Date"].apply(parse_agmarknet_date)
    # Reject incomplete or unparseable market records.
    required_fields = [
        "price_date",
        "Variety",
        "Min Price",
        "Max Price",
        "Modal Price",
        "Arrival Quantity",
    ]

    invalid_rows = raw[required_fields].isna().any(axis=1)

    if invalid_rows.any():
        raise ValueError(
            f"Agmarknet contains {int(invalid_rows.sum())} "
            "incomplete or invalid market records"
        )

    if raw["Variety"].astype(str).str.strip().eq("").any():
        raise ValueError("Agmarknet contains empty variety values")
    out = pd.DataFrame({
        "price_date": raw["price_date"].dt.date,
        "market_name": raw["Market"].astype(str).str.strip(),
        "variety": raw["Variety"].astype(str).str.strip(),
        "min_price_kg": (raw["Min Price"] / QUINTAL_KG).round(4),
        "max_price_kg": (raw["Max Price"] / QUINTAL_KG).round(4),
        "modal_price_kg": (raw["Modal Price"] / QUINTAL_KG).round(4),
        "arrivals_tonnes": raw["Arrival Quantity"].round(2),
        "source_file": raw["_source_file"],
    })
    # Enforce the warehouse market-price grain.
    market_key = ["price_date", "market_name", "variety"]

    duplicate_keys = out.duplicated(
        subset=market_key,
        keep=False,
    )

    if duplicate_keys.any():
        raise ValueError(
            f"Agmarknet contains {int(duplicate_keys.sum())} "
            "rows with duplicate market-date-variety keys"
        )
    validated = validate_market_prices(out)
    clean_dir.mkdir(parents=True, exist_ok=True)
    validated.to_parquet(clean_dir / "agmarknet_clean.parquet", index=False)
    return validated


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest and validate HarvestIQ data.")
    parser.add_argument("--client-dir", type=Path, default=Path("data/raw/client"))
    parser.add_argument("--agmarknet-dir", type=Path, default=Path("data/raw/agmarknet"))
    parser.add_argument("--clean-dir", type=Path, default=Path("data/clean"))
    args = parser.parse_args()
    txns, quar, recon = ingest_client_files(args.client_dir, args.clean_dir)
    mkt = ingest_agmarknet_files(args.agmarknet_dir, args.clean_dir)
    print(f"Loaded {len(txns)} clean transactions ({len(quar)} quarantined) across {len(recon)} files.")
    print(f"Loaded {len(mkt)} daily Agmarknet rows.")


if __name__ == "__main__":
    main()
