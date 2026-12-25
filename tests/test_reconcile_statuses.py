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


def test_reconciliation_privacy_and_farmer_codes(tmp_path):
    input_dir = tmp_path / "input"
    input_dir.mkdir()

    csv_path = input_dir / "KFA_trades_2026_01.csv"

    rows = [
        _row(
            "KF9001",
            PARTY_CODE="F001",
            PARTY_NAME="SYNTHETIC_PRIVATE_NAME",
            MOBILE="SYNTHETIC_PRIVATE_PHONE",
            VILLAGE="SYNTHETIC_PRIVATE_VILLAGE",
            REMARKS="SYNTHETIC_PRIVATE_REMARK",
        ),
        _row("KF9002", PARTY_CODE="f002"),
        _row("KF9003", PARTY_CODE=" F003 "),
        _row("KF9004", PARTY_CODE="FABC"),
        _row("KF9005", PARTY_CODE=""),
        _row("KF9006", PARTY_NAME="test entry"),
    ]

    with csv_path.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=SOURCE_COLUMNS
        )
        writer.writeheader()
        writer.writerows(rows)

    database = tmp_path / "privacy_reconciliation.duckdb"

    counts = reconcile_files(input_dir, database)

    # Verify reconciliation counts.
    assert counts["total"] == 6
    assert counts["loaded"] == 1
    assert counts["loaded_with_correction"] == 2
    assert counts["set_aside"] == 3
    assert counts["invalid_status"] == 0
    assert counts["missing_set_aside_reason"] == 0
    assert counts["correction_entries"] == 2

    with duckdb.connect(
        str(database), read_only=True
    ) as con:

        # Raw personal data must not persist.
        tables = {
            row[0]
            for row in con.execute(
                "SHOW TABLES"
            ).fetchall()
        }

        assert tables == {
            "loaded_trades",
            "set_aside",
            "correction_log",
        }

        # Verify the complete loaded table schema.
        columns = {
            row[0]
            for row in con.execute(
                "DESCRIBE loaded_trades"
            ).fetchall()
        }

        assert columns == {
            "raw_row_id",
            "TXN_NO",
            "TXN_DATE",
            "TYPE",
            "PARTY_CODE",
            "VARIETY",
            "GRADE",
            "QTY",
            "UNIT",
            "RATE",
            "AMOUNT",
            "MARKET",
            "PAY_DATE",
            "REJECT_PCT",
            "TRUCK_NO",
            "filename",
            "status",
        }

        # Verify accepted farmer identifiers.
        loaded_codes = con.execute(
            """
            SELECT PARTY_CODE, status
            FROM loaded_trades
            ORDER BY TXN_NO
            """
        ).fetchall()

        assert loaded_codes == [
            ("F001", "loaded"),
            ("F002", "loaded with correction"),
            ("F003", "loaded with correction"),
        ]

        # Verify farmer correction audit entries.
        corrections = con.execute(
            """
            SELECT
                field_name,
                original_value,
                corrected_value,
                correction_reason
            FROM correction_log
            WHERE field_name = 'PARTY_CODE'
            ORDER BY raw_row_id
            """
        ).fetchall()

        assert corrections == [
            (
                "PARTY_CODE",
                "f002",
                "F002",
                "FARMER_CODE_NORMALIZED",
            ),
            (
                "PARTY_CODE",
                " F003 ",
                "F003",
                "FARMER_CODE_NORMALIZED",
            ),
        ]

        # Verify invalid farmer code rejection.
        invalid_codes = con.execute(
            """
            SELECT COUNT(*)
            FROM set_aside
            WHERE reason LIKE '%INVALID_FARMER_CODE%'
            """
        ).fetchone()[0]

        assert invalid_codes == 1

        # Search all persistent tables for synthetic PII.
        sensitive_values = [
            "SYNTHETIC_PRIVATE_NAME",
            "SYNTHETIC_PRIVATE_PHONE",
            "SYNTHETIC_PRIVATE_VILLAGE",
            "SYNTHETIC_PRIVATE_REMARK",
        ]

        for table in tables:
            records = con.execute(
                f"SELECT * FROM {table}"
            ).fetchall()

            for record in records:
                for value in record:
                    for sensitive in sensitive_values:
                        assert sensitive not in str(value), (
                            "Personal data leakage detected"
                        )

    # Check the newly generated database file itself.
    database_bytes = database.read_bytes()

    for sensitive in sensitive_values:
        assert sensitive.encode("utf-8") not in database_bytes
