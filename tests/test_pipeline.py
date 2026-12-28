import duckdb
import pandas as pd
import pytest

from metrics.calculate import calculate_metrics
from pipeline.build_measure_results import validate_measure_inputs
from pipeline.ingest import convert_rate_to_kg, ingest_agmarknet_files, ingest_client_files, parse_rejection
from pipeline.load_warehouse import load_warehouse
from pipeline.validate import validate_transactions


def test_rate_conversion_rule_2():
    assert convert_rate_to_kg(15.0) == (15.0, None)
    assert convert_rate_to_kg(300.0) == (20.0, "RATE_CONVERTED_PER_CRATE")
    assert convert_rate_to_kg(1500.0) == (15.0, "RATE_CONVERTED_PER_QUINTAL")
    assert convert_rate_to_kg(-5.0)[0] is None


def test_rejection_parsing_and_remarks_crates():
    assert parse_rejection("8 pct", None, 300.0) == (0.08, "REJECT_SUFFIX_STRIPPED")
    assert parse_rejection("5%", None, 300.0) == (0.05, "REJECT_SUFFIX_STRIPPED")
    # 2 crates * 15 kg = 30 kg out of 300 kg = 10%
    assert parse_rejection(None, "rejected 2 crates", 300.0) == (0.10, "REJECT_PARSED_FROM_REMARKS_CRATES")


def test_pii_columns_are_blocked():
    bad_df = pd.DataFrame(
        [
            {
                "txn_no": "KF99999",
                "source_file": "test.csv",
                "txn_date": pd.Timestamp("2026-01-10").date(),
                "txn_type": "PURCHASE",
                "party_code": "F001",
                "PARTY_NAME": "Ramesh",
                "village": "Kolar",
                "collection_point": "Kolar yard",
                "destination_market": None,
                "variety": "LOCAL",
                "grade": "GRADE_1",
                "qty_kg": 150.0,
                "rate_per_kg": 15.0,
                "gross_amount": 2250.0,
                "reject_pct": 0.05,
                "good_qty_kg": 142.5,
                "rejected_qty_kg": 7.5,
                "freight_rate_kg": 0.0,
                "freight_cost": 0.0,
                "pay_date": None,
                "days_to_pay": None,
                "truck_no": None,
                "row_status": "LOADED",
                "correction_reasons": None,
            }
        ]
    )
    with pytest.raises(ValueError, match="SECURITY VIOLATION"):
        validate_transactions(bad_df)


def test_end_to_end_reconciliation_and_metrics(tmp_path):
    client_dir = tmp_path / "client"
    agm_dir = tmp_path / "agm"
    clean_dir = tmp_path / "clean"
    db_path = tmp_path / "warehouse.duckdb"
    client_dir.mkdir()
    agm_dir.mkdir()

    # 3 raw rows: 1 purchase, 1 exact duplicate purchase, 1 sale
    pd.DataFrame(
        [
            {
                "TXN_NO": "KF1001",
                "TXN_DATE": "2026-01-10",
                "TYPE": "PUR",
                "PARTY_CODE": "F001",
                "PARTY_NAME": "Hidden Name",
                "MOBILE": "9999999999",
                "VILLAGE": "Vemagal",
                "VARIETY": "Nati",
                "GRADE": "1st",
                "QTY": 10,
                "UNIT": "Crates",
                "RATE": 300,
                "AMOUNT": 3000,
                "MARKET": "Kolar yard",
                "PAY_DATE": "2026-01-12",
                "REMARKS": "",
                "REJECT_PCT": "5%",
                "TRUCK_NO": "",
            },
            {
                "TXN_NO": "KF1001",
                "TXN_DATE": "2026-01-10",
                "TYPE": "PUR",
                "PARTY_CODE": "F001",
                "PARTY_NAME": "Hidden Name",
                "MOBILE": "9999999999",
                "VILLAGE": "Vemagal",
                "VARIETY": "Nati",
                "GRADE": "1st",
                "QTY": 10,
                "UNIT": "Crates",
                "RATE": 300,
                "AMOUNT": 3000,
                "MARKET": "Kolar yard",
                "PAY_DATE": "2026-01-12",
                "REMARKS": "",
                "REJECT_PCT": "5%",
                "TRUCK_NO": "",
            },
            {
                "TXN_NO": "KF2001",
                "TXN_DATE": "11-01-2026",
                "TYPE": "SALE",
                "PARTY_CODE": "B001",
                "PARTY_NAME": "Buyer Co",
                "MOBILE": "8888888888",
                "VILLAGE": "",
                "VARIETY": "Saaho",
                "GRADE": "Export",
                "QTY": 150,
                "UNIT": "Kg",
                "RATE": 25,
                "AMOUNT": 3750,
                "MARKET": "Azadpur",
                "PAY_DATE": "2026-01-16",
                "REMARKS": "",
                "REJECT_PCT": "",
                "TRUCK_NO": "KA07AB1234",
            },
        ]
    ).to_csv(client_dir / "KFA_trades_2026_01.csv", index=False)

    # Agmarknet CSV with 1 banner row
    agm_csv = (
        "Banner\n"
        "State/UT,District,Market,Commodity Group,Commodity,Variety,Grade,Min Price,Max Price,Modal Price,Price Unit,Arrival Quantity,Arrival Unit,Arrival Date\n"
        "Karnataka,Kolar,Kolar APMC,Vegetables,Tomato,Tomato,Local,1000,2500,1800,Rs./Quintal,900.0,Metric Tonnes,10-01-2026\n"
        "Karnataka,Kolar,Kolar APMC,Vegetables,Tomato,Tomato,Local,1000,2500,1800,Rs./Quintal,900.0,Metric Tonnes,11-01-2026\n"
    )
    (agm_dir / "agmarknet_kolar_2026-12-16.csv").write_text(agm_csv, encoding="utf-8")

    txns, quar, recon = ingest_client_files(client_dir, clean_dir)
    assert len(txns) == 2
    assert len(quar) == 1
    assert int(recon["raw_rows"].sum()) == 3

    validate_measure_inputs(
        pd.read_parquet(clean_dir / "transactions_clean.parquet"),
        pd.DataFrame(
            columns=[
                "price_date",
                "market_name",
                "min_price_kg",
                "modal_price_kg",
                "max_price_kg",
                "arrivals_tonnes",
            ]
        ),
    )

    mkt = ingest_agmarknet_files(agm_dir, clean_dir)
    assert len(mkt) == 2
    assert mkt.iloc[0]["modal_price_kg"] == 18.0

    counts = load_warehouse(clean_dir, db_path)
    assert counts == {"transactions": 2, "market_prices": 2}

    with duckdb.connect(str(db_path), read_only=True) as con:
        audit = con.execute(
            """
            SELECT requirement, table_name, row_count, empty_columns
            FROM measure_result_audit
            ORDER BY requirement, table_name
            """
        ).fetchall()
        assert len(audit) == 8
        assert all(
            row_count > 0 and empty_columns == "none"
            for _, _, row_count, empty_columns in audit
        )
        assert con.execute(
            "SELECT count(*) FROM result_purchase_price_vs_market"
        ).fetchone()[0] == 1
        assert con.execute(
            "SELECT count(*) FROM result_sale_price_vs_market"
        ).fetchone()[0] == 1
        assert con.execute(
            "SELECT count(*) FROM result_buyer_margin_by_month_grade"
        ).fetchone()[0] == 2

    kpis = calculate_metrics(db_path)
    assert kpis["total_transactions"] == 2
    assert kpis["purchase_volume_kg"] == 150.0
    assert kpis["sale_volume_kg"] == 150.0
    assert kpis["avg_buyer_payment_delay_days"] == 5.0
