
"""Tests for Agmarknet market data ingestion and validation."""

import pandas as pd
import pytest

from pipeline.ingest import ingest_agmarknet_files


def make_market_row(**overrides):
    """Create a valid synthetic Agmarknet record."""
    row = {
        "State/UT": "Karnataka",
        "District": "Kolar",
        "Market": "Kolar APMC",
        "Commodity Group": "Vegetables",
        "Commodity": "Tomato",
        "Variety": "Tomato",
        "Grade": "Local",
        "Min Price": "1,000.00",
        "Max Price": "2,500.00",
        "Modal Price": "1,800.00",
        "Price Unit": "Rs./Quintal",
        "Arrival Quantity": "900.00",
        "Arrival Unit": "Metric Tonnes",
        "Arrival Date": "10-01-2026",
    }

    row.update(overrides)
    return row


def write_market_file(tmp_path, rows):
    """Write a synthetic CSV using the Agmarknet export format."""
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir(exist_ok=True)

    clean_dir = tmp_path / "clean"

    file_path = raw_dir / "agmarknet_test.csv"

    csv_content = pd.DataFrame(rows).to_csv(index=False)

    file_path.write_text(
        "Daily Price Arrival Report\n" + csv_content,
        encoding="utf-8",
    )

    return raw_dir, clean_dir


def test_price_conversion(tmp_path):
    raw_dir, clean_dir = write_market_file(
        tmp_path, [make_market_row()]
    )

    result = ingest_agmarknet_files(raw_dir, clean_dir)
    row = result.iloc[0]

    assert row["min_price_kg"] == 10.0
    assert row["max_price_kg"] == 25.0
    assert row["modal_price_kg"] == 18.0


def test_arrival_quantity_preserved(tmp_path):
    raw_dir, clean_dir = write_market_file(
        tmp_path, [make_market_row()]
    )

    result = ingest_agmarknet_files(raw_dir, clean_dir)

    assert result.iloc[0]["arrivals_tonnes"] == 900.0


def test_original_variety_preserved(tmp_path):
    rows = [
        make_market_row(),
        make_market_row(
            **{
                "Variety": "Hybrid",
                "Arrival Date": "11-01-2026",
            }
        ),
    ]

    raw_dir, clean_dir = write_market_file(tmp_path, rows)

    result = ingest_agmarknet_files(raw_dir, clean_dir)

    assert set(result["variety"]) == {"Tomato", "Hybrid"}
    assert len(result) == 2


def test_invalid_price_unit_rejected(tmp_path):
    row = make_market_row(
        **{"Price Unit": "Rs./Kg"}
    )

    raw_dir, clean_dir = write_market_file(tmp_path, [row])

    with pytest.raises(
        ValueError, match="Unsupported Agmarknet price unit"
    ):
        ingest_agmarknet_files(raw_dir, clean_dir)


def test_invalid_arrival_unit_rejected(tmp_path):
    row = make_market_row(
        **{"Arrival Unit": "Kg"}
    )

    raw_dir, clean_dir = write_market_file(tmp_path, [row])

    with pytest.raises(
        ValueError, match="Unsupported Agmarknet arrival unit"
    ):
        ingest_agmarknet_files(raw_dir, clean_dir)


@pytest.mark.parametrize(
    "column",
    [
        "Min Price",
        "Max Price",
        "Modal Price",
        "Arrival Quantity",
        "Arrival Date",
        "Variety",
    ],
)
def test_missing_required_fields_rejected(tmp_path, column):
    row = make_market_row(**{column: None})

    raw_dir, clean_dir = write_market_file(tmp_path, [row])

    with pytest.raises(
        ValueError, match="incomplete or invalid market records"
    ):
        ingest_agmarknet_files(raw_dir, clean_dir)


def test_invalid_numeric_value_rejected(tmp_path):
    row = make_market_row(
        **{"Modal Price": "invalid"}
    )

    raw_dir, clean_dir = write_market_file(tmp_path, [row])

    with pytest.raises(
        ValueError, match="incomplete or invalid market records"
    ):
        ingest_agmarknet_files(raw_dir, clean_dir)


def test_blank_variety_rejected(tmp_path):
    row = make_market_row(Variety="   ")

    raw_dir, clean_dir = write_market_file(tmp_path, [row])

    with pytest.raises(
        ValueError, match="empty variety values"
    ):
        ingest_agmarknet_files(raw_dir, clean_dir)


def test_duplicate_keys_rejected(tmp_path):
    rows = [
        make_market_row(),
        make_market_row(),
    ]

    raw_dir, clean_dir = write_market_file(tmp_path, rows)

    with pytest.raises(
        ValueError, match="duplicate market-date-variety keys"
    ):
        ingest_agmarknet_files(raw_dir, clean_dir)


def test_conflicting_duplicate_keys_rejected(tmp_path):
    rows = [
        make_market_row(),
        make_market_row(**{"Modal Price": "1900"}),
    ]

    raw_dir, clean_dir = write_market_file(tmp_path, rows)

    with pytest.raises(
        ValueError, match="duplicate market-date-variety keys"
    ):
        ingest_agmarknet_files(raw_dir, clean_dir)


def test_zero_arrivals_allowed(tmp_path):
    row = make_market_row(
        **{"Arrival Quantity": "0"}
    )

    raw_dir, clean_dir = write_market_file(tmp_path, [row])

    result = ingest_agmarknet_files(raw_dir, clean_dir)

    assert result.iloc[0]["arrivals_tonnes"] == 0.0


def test_invalid_price_order_rejected(tmp_path):
    row = make_market_row(
        **{"Modal Price": "3000"}
    )

    raw_dir, clean_dir = write_market_file(tmp_path, [row])

    with pytest.raises(
        ValueError, match="price ordering violated"
    ):
        ingest_agmarknet_files(raw_dir, clean_dir)


def test_clean_parquet_created(tmp_path):
    raw_dir, clean_dir = write_market_file(
        tmp_path, [make_market_row()]
    )

    result = ingest_agmarknet_files(raw_dir, clean_dir)

    parquet_path = clean_dir / "agmarknet_clean.parquet"

    assert parquet_path.is_file()

    saved = pd.read_parquet(parquet_path)

    assert len(saved) == len(result)
    assert list(saved.columns) == list(result.columns)
    assert saved.iloc[0]["modal_price_kg"] == 18.0
