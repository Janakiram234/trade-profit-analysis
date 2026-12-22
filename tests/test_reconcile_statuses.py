import csv

import duckdb

from pipeline.reconcile_statuses import reconcile_files


SOURCE_COLUMNS = [
    "TXN_NO",
    "TXN_DATE",
    "TYPE",
    "PARTY_CODE",
    "PARTY_NAME",
    "MOBILE",
    "VILLAGE",
    "VARIETY",
    "GRADE",
    "QTY",
    "UNIT",
    "RATE",
    "AMOUNT",
    "MARKET",
    "PAY_DATE",
    "REMARKS",
    "REJECT_PCT",
    "TRUCK_NO",
]


def _row(txn_no: str, **updates: str) -> dict[str, str]:
    row = {
        "TXN_NO": txn_no,
        "TXN_DATE": "2026-01-10",
        "TYPE": "PURCHASE",
        "PARTY_CODE": "F001",
        "PARTY_NAME": "Farmer One",
        "MOBILE": "",
        "VILLAGE": "Kolar",
        "VARIETY": "LOCAL",
        "GRADE": "GRADE_1",
        "QTY": "10",
        "UNIT": "Kg",
        "RATE": "10",
        "AMOUNT": "100",
        "MARKET": "Kolar yard",
        "PAY_DATE": "2026-01-12",
        "REMARKS": "",
        "REJECT_PCT": "0",
        "TRUCK_NO": "",
    }
    row.update(updates)
    return row


def test_reconcile_labels_rows_and_persists_audit_details(tmp_path):
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    csv_path = input_dir / "KFA_trades_2026_01.csv"
    rows = [
        _row("KF1"),
        _row(
            "KF2",
            TYPE="Buy",
            VARIETY="Nati",
            GRADE="First",
            REJECT_PCT="5%",
            QTY="10",
            RATE="20",
            AMOUNT="200",
        ),
        _row("KF3", PARTY_CODE=""),
        _row("KF4", QTY="10", RATE="10", AMOUNT="500"),
        _row("KF5"),
        _row("KF5", PARTY_NAME="Farmer Two"),
        _row("KF6", PARTY_NAME="test entry"),
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=SOURCE_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    database = tmp_path / "reconciliation.duckdb"
    counts = reconcile_files(input_dir, database)

    assert counts == {
        "initial_blank": 7,
        "loaded": 1,
        "loaded_with_correction": 1,
        "set_aside": 5,
        "total": 7,
        "invalid_status": 0,
        "missing_set_aside_reason": 0,
        "correction_entries": 4,
    }

    with duckdb.connect(str(database), read_only=True) as con:
        corrected = con.execute(
            """
            SELECT TYPE, VARIETY, GRADE, REJECT_PCT
            FROM loaded_trades
            WHERE TXN_NO = 'KF2'
            """
        ).fetchone()
        assert corrected == ("PURCHASE", "LOCAL", "GRADE_1", "5")
        reasons = con.execute(
            "SELECT COUNT(*) FROM set_aside WHERE reason IS NOT NULL AND trim(reason) <> ''"
        ).fetchone()[0]
        assert reasons == 5
