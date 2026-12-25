import argparse
import re
from pathlib import Path

import duckdb

from pipeline.ingest import GRADE_MAP, TYPE_MAP, VARIETY_MAP
from pipeline.farmer_privacy import standardise_farmer_code

REPO_ROOT = Path(__file__).resolve().parents[1]
DATE_FORMATS = [
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%d-%b-%y",
    "%d/%m/%y",
    "%d-%m-%Y",
    "%d-%m-%y",
    "%d/%m/%Y",
    "%d-%b-%Y",
]
CORRECTABLE_FIELDS = ("TYPE", "VARIETY", "GRADE", "REJECT_PCT")


def _normalize(value: str | None, field: str) -> tuple[str | None, str | None]:
    if value is None or not value.strip():
        return value, None

    original = value.strip()
    if field == "REJECT_PCT":
        match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:%|pct)", original, re.IGNORECASE)
        if match:
            return match.group(1), "Removed the %/pct suffix; retained the stated numeric value."
        return original, None

    maps = {"TYPE": TYPE_MAP, "VARIETY": VARIETY_MAP, "GRADE": GRADE_MAP}
    canonical_values = {
        "TYPE": {"PURCHASE", "SALE"},
        "VARIETY": {"LOCAL", "HYBRID"},
        "GRADE": {"GRADE_1", "GRADE_2", "GRADE_3"},
    }
    key = original.upper()
    corrected = maps[field].get(key)
    if corrected is None and key in canonical_values[field]:
        corrected = key
    if corrected is None:
        return original, None
    return corrected, f"Standardized {field.lower()} to the repository's canonical value."


def reconcile_files(input_dir: Path, database_path: Path) -> dict[str, int]:
    files = sorted(input_dir.glob("KFA_trades_*.csv"))
    if not files:
        raise FileNotFoundError(f"No KFA_trades_*.csv files found in {input_dir}")

    database_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(database_path))
    try:
        # Prevent temporary staging data from spilling to disk.
        con.execute("SET temp_directory = ''")
        for table in ("set_aside", "correction_log", "loaded_trades", "raw_trades"):
            con.execute(f"DROP TABLE IF EXISTS {table}")

        con.execute(
            """
            CREATE TEMP TABLE raw_trades AS
            SELECT row_number() OVER () AS raw_row_id, *
            FROM read_csv(?, header=true, all_varchar=true, union_by_name=true, filename=true)
            """,
            [[str(path) for path in files]],
        )
        con.execute("ALTER TABLE raw_trades ADD COLUMN status VARCHAR DEFAULT ''")

        initial_status_counts = con.execute(
            """
            SELECT
                CASE WHEN status = '' THEN '(blank)' ELSE status END AS status,
                COUNT(*) AS row_count,
                SUM(COUNT(*)) OVER () AS total
            FROM raw_trades
            GROUP BY status
            ORDER BY CASE WHEN status = '' THEN 0 ELSE 1 END, status
            """
        ).fetchall()
        if (
            len(initial_status_counts) != 1
            or initial_status_counts[0][0] != "(blank)"
        ):
            raise RuntimeError("Newly loaded raw rows must start with blank status")
        _, initial_blank, initial_total = initial_status_counts[0]
        if initial_blank != initial_total:
            raise RuntimeError("The initial blank status count must equal the raw row count")

        date_formats = "[" + ", ".join(f"'{fmt}'" for fmt in DATE_FORMATS) + "]"
        con.execute(
            f"""
            CREATE TABLE set_aside AS
            WITH duplicate_ids AS (
                SELECT TXN_NO, COUNT(*) AS occurrences
                FROM raw_trades
                GROUP BY TXN_NO
                HAVING COUNT(*) > 1
            ),
            flagged AS (
                SELECT
                    r.raw_row_id,
                    concat_ws(
                        '; ',
                        CASE WHEN d.TXN_NO IS NOT NULL THEN
                            'Duplicate transaction identifier occurs '
                            || d.occurrences
                            || ' times; hold all matching rows for duplicate review'
                        END,
                        CASE WHEN regexp_matches(
                            lower(concat_ws(' ', r.TXN_NO, r.PARTY_NAME, r.REMARKS)),
                            '(^|[^a-z])test([^a-z]|$)'
                        ) THEN 'Source fields identify this as a test record' END,
                        CASE WHEN nullif(trim(r.TXN_NO), '') IS NULL THEN
                            'TXN_NO is blank'
                        END,
                        CASE WHEN nullif(trim(r.PARTY_CODE), '') IS NULL THEN
                            'PARTY_CODE is blank; party identity cannot be matched reliably'
                        END,
                        CASE WHEN upper(trim(r.TYPE))
                                IN ('PUR', 'BUY', 'PURCHASE')
                                AND nullif(trim(r.PARTY_CODE), '') IS NOT NULL
                                AND NOT regexp_full_match(
                                upper(trim(r.PARTY_CODE)),
                                'F[0-9]+'
                                )
                            THEN 'INVALID_FARMER_CODE'
                        END,
                        CASE WHEN try_strptime(r.TXN_DATE, {date_formats}) IS NULL THEN
                            'TXN_DATE is blank or unparseable'
                        END,
                        CASE WHEN coalesce(upper(trim(r.TYPE)), '') NOT IN
                            ('PUR', 'BUY', 'PURCHASE', 'SALE', 'DISPATCH') THEN
                            'TYPE is not recognized by the repository ingestion rules'
                        END,
                        CASE WHEN coalesce(upper(trim(r.VARIETY)), '') NOT IN
                            ('NATI', 'DESI', 'LOCAL', '1057', 'ARKA RAKSHAK',
                             'SAAHO', 'HY', 'HYBRID') THEN
                            'VARIETY is not recognized by the repository ingestion rules'
                        END,
                        CASE WHEN coalesce(upper(trim(r.GRADE)), '') NOT IN
                            ('1ST', 'FIRST', 'A', 'EXPORT', '2ND', 'SECOND', 'B',
                             'MEDIUM', '3RD', 'C', 'GOLA', 'SAUCE',
                             'GRADE_1', 'GRADE_2', 'GRADE_3') THEN
                            'GRADE is not recognized by the repository ingestion rules'
                        END,
                        CASE WHEN try_cast(r.QTY AS DOUBLE) IS NULL
                                  OR try_cast(r.QTY AS DOUBLE) <= 0 THEN
                            'QTY is not a positive number'
                        END,
                        CASE WHEN coalesce(upper(trim(r.UNIT)), '') NOT IN
                            ('KG', 'CRATES', 'QTL') THEN
                            'UNIT is not one of Kg, Crates, or Qtl'
                        END,
                        CASE WHEN try_cast(r.RATE AS DOUBLE) IS NULL
                                  OR try_cast(r.RATE AS DOUBLE) <= 0 THEN
                            'RATE is not a positive number'
                        END,
                        CASE WHEN try_cast(r.AMOUNT AS DOUBLE) IS NULL THEN
                            'AMOUNT is not numeric'
                        END,
                        CASE WHEN nullif(trim(r.REJECT_PCT), '') IS NOT NULL
                                  AND try_cast(
                                      regexp_replace(r.REJECT_PCT, '(?i)(pct|%)', '', 'g')
                                      AS DOUBLE
                                  ) IS NULL THEN
                            'REJECT_PCT is not numeric or a recognized percentage'
                        END,
                        CASE WHEN abs(
                            try_cast(r.QTY AS DOUBLE) * try_cast(r.RATE AS DOUBLE)
                            - try_cast(r.AMOUNT AS DOUBLE)
                        ) > 1 THEN
                            'AMOUNT differs from QTY × RATE by more than 1.00; '
                            || 'held for accounting-rule/source confirmation'
                        END
                    ) AS reason
                FROM raw_trades AS r
                LEFT JOIN duplicate_ids AS d USING (TXN_NO)
            )
            SELECT raw_row_id, reason
            FROM flagged
            WHERE reason <> ''
            """
        )
        con.execute(
            """
            UPDATE raw_trades
            SET status = 'set aside'
            WHERE raw_row_id IN (SELECT raw_row_id FROM set_aside)
            """
        )
        con.execute(
            """
            CREATE TABLE correction_log (
                raw_row_id BIGINT,
                field_name VARCHAR,
                original_value VARCHAR,
                corrected_value VARCHAR,
                correction_reason VARCHAR
            )
            """
        )

        rows = con.execute(
            f"""
            SELECT raw_row_id, {", ".join(CORRECTABLE_FIELDS)}, PARTY_CODE
            FROM raw_trades
            WHERE status = ''
            ORDER BY raw_row_id
            """
        ).fetchall()
        corrections = []

        for row in rows:
            raw_row_id = row[0]

            # Preserve existing correction rules.
            for field, value in zip(
                CORRECTABLE_FIELDS, row[1:-1]
            ):
                corrected, reason = _normalize(value, field)

                if reason and corrected != value:
                    corrections.append(
                        (raw_row_id, field, value, corrected, reason)
                    )

            # Record farmer identifier normalisation.
            raw_type = row[1]
            raw_party_code = row[-1]

            txn_type, _ = _normalize(raw_type, "TYPE")

            if txn_type == "PURCHASE":
                corrected_code, farmer_note = (
                    standardise_farmer_code(raw_party_code)
                )

                if farmer_note:
                    corrections.append(
                        (
                            raw_row_id,
                            "PARTY_CODE",
                            raw_party_code,
                            corrected_code,
                            farmer_note,
                        )
                    )
        if corrections:
            con.executemany(
                "INSERT INTO correction_log VALUES (?, ?, ?, ?, ?)",
                corrections,
            )

        con.execute(
            """
            UPDATE raw_trades
            SET status = CASE
                WHEN raw_row_id IN (
                    SELECT DISTINCT raw_row_id FROM correction_log
                ) THEN 'loaded with correction'
                ELSE 'loaded'
            END
            WHERE status = ''
            """
        )
        # Persist approved transaction fields only.
        # BRD R9, R11 and Annexure A.4.
        con.execute(
            """
            CREATE TABLE loaded_trades AS
            SELECT
                raw_row_id,
                TXN_NO,
                TXN_DATE,
                TYPE,
                PARTY_CODE,
                VARIETY,
                GRADE,
                QTY,
                UNIT,
                RATE,
                AMOUNT,
                MARKET,
                PAY_DATE,
                REJECT_PCT,
                TRUCK_NO,
                filename,
                status
            FROM raw_trades
            WHERE status IN ('loaded', 'loaded with correction')
            """
        )
        for field in (*CORRECTABLE_FIELDS, "PARTY_CODE"):
            con.execute(
                f"""
                UPDATE loaded_trades AS t
                SET "{field}" = c.corrected_value
                FROM correction_log AS c
                WHERE c.raw_row_id = t.raw_row_id AND c.field_name = ?
                """,
                [field],
            )

        loaded, corrected, set_aside_count, total, invalid = con.execute(
            """
            SELECT
                COUNT(*) FILTER (WHERE status = 'loaded'),
                COUNT(*) FILTER (WHERE status = 'loaded with correction'),
                COUNT(*) FILTER (WHERE status = 'set aside'),
                COUNT(*),
                COUNT(*) FILTER (
                    WHERE status IS NULL OR status NOT IN
                        ('loaded', 'loaded with correction', 'set aside')
                )
            FROM raw_trades
            """
        ).fetchone()
        missing_reasons = con.execute(
            """
            SELECT COUNT(*)
            FROM raw_trades AS r
            LEFT JOIN set_aside AS s USING (raw_row_id)
            WHERE r.status = 'set aside'
              AND (s.raw_row_id IS NULL OR s.reason IS NULL OR trim(s.reason) = '')
            """
        ).fetchone()[0]
        corrected_without_log = con.execute(
            """
            SELECT COUNT(*)
            FROM raw_trades AS r
            WHERE r.status = 'loaded with correction'
              AND NOT EXISTS (
                  SELECT 1 FROM correction_log AS c
                  WHERE c.raw_row_id = r.raw_row_id
              )
            """
        ).fetchone()[0]
        loaded_table_count = con.execute(
            "SELECT COUNT(*) FROM loaded_trades"
        ).fetchone()[0]
        if (
            loaded + corrected + set_aside_count != total
            or invalid
            or missing_reasons
            or corrected_without_log
            or loaded_table_count != loaded + corrected
            or initial_blank != initial_total
        ):
            raise RuntimeError("Status counts, set-aside reasons, or corrections failed reconciliation")

        return {
            "initial_blank": initial_blank,
            "loaded": loaded,
            "loaded_with_correction": corrected,
            "set_aside": set_aside_count,
            "total": total,
            "invalid_status": invalid,
            "missing_set_aside_reason": missing_reasons,
            "correction_entries": len(corrections),
        }
    finally:
        con.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reconcile KFA raw rows and store the audit tables in DuckDB."
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=REPO_ROOT / "data" / "raw" / "client",
        help="Directory containing KFA_trades_*.csv files.",
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=REPO_ROOT / "data" / "kfa_reconciliation.duckdb",
        help="Local DuckDB output path (contains client data; do not commit).",
    )
    args = parser.parse_args()

    counts = reconcile_files(args.input_dir, args.database)
    print(
        f"Initial blank={counts['initial_blank']} (total={counts['total']}); "
        f"loaded={counts['loaded']}, "
        f"loaded with correction={counts['loaded_with_correction']}, "
        f"set aside={counts['set_aside']}, total={counts['total']}"
    )
    print(
        f"Correction entries={counts['correction_entries']}; "
        f"unlabeled/invalid={counts['invalid_status']}; "
        f"set-aside rows missing a reason={counts['missing_set_aside_reason']}"
    )
    print(f"DuckDB: {args.database}")


if __name__ == "__main__":
    main()
