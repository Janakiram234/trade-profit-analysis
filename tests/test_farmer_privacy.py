"""Unit tests for farmer privacy protection.

References:
    BRD R9: Code-only farmer dimension.
    BRD R11: Farmer identifier privacy.
    Annexure A.4: Personal data protection.

All test data is synthetic.
"""

import pandas as pd
import pytest

from pipeline.farmer_privacy import (
    remove_personal_columns,
    standardise_farmer_code,
    assert_no_personal_columns,
    assert_valid_farmer_codes,
)


@pytest.mark.parametrize(
    "value, expected_code, expected_reason",
    [
        ("F001", "F001", None),
        ("F042", "F042", None),
        ("F1234", "F1234", None),
        ("f001", "F001", "FARMER_CODE_NORMALIZED"),
        (" F001 ", "F001", "FARMER_CODE_NORMALIZED"),
        (" f042 ", "F042", "FARMER_CODE_NORMALIZED"),
    ],
)
def test_valid_farmer_codes(
    value, expected_code, expected_reason
):
    """Preserve or normalise valid farmer identifiers."""

    code, reason = standardise_farmer_code(value)

    assert code == expected_code
    assert reason == expected_reason


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "   ",
        float("nan"),
        pd.NA,
    ],
)
def test_missing_farmer_codes(value):
    """Reject missing farmer identifiers."""

    with pytest.raises(
        ValueError,
        match="^MISSING_FARMER_CODE$",
    ):
        standardise_farmer_code(value)


@pytest.mark.parametrize(
    "value",
    [
        "B001",
        "FABC",
        "001",
        "F",
        "F-001",
        "F001A",
        "nan",
        "SYNTHETIC_NAME",
    ],
)
def test_invalid_farmer_codes(value):
    """Reject identifiers that violate the code format."""

    with pytest.raises(
        ValueError,
        match="^INVALID_FARMER_CODE$",
    ):
        standardise_farmer_code(value)


def test_remove_personal_columns():
    """Remove personal fields and retain safe fields."""

    raw = pd.DataFrame({
        "PARTY_CODE": ["F001"],
        "PARTY_NAME": ["SYNTHETIC_NAME"],
        "MOBILE": ["SYNTHETIC_PHONE"],
        "VILLAGE": ["SYNTHETIC_VILLAGE"],
        "ADDRESS": ["SYNTHETIC_ADDRESS"],
        "QTY": [10],
        "UNIT": ["Crates"],
    })

    clean = remove_personal_columns(raw)

    assert clean.columns.tolist() == [
        "PARTY_CODE",
        "QTY",
        "UNIT",
    ]

    assert clean.loc[0, "PARTY_CODE"] == "F001"
    assert clean.loc[0, "QTY"] == 10


def test_original_dataframe_unchanged():
    """Ensure personal column removal preserves raw data."""

    raw = pd.DataFrame({
        "PARTY_CODE": ["F001"],
        "PARTY_NAME": ["SYNTHETIC_NAME"],
        "MOBILE": ["SYNTHETIC_PHONE"],
    })

    original = raw.copy(deep=True)

    clean = remove_personal_columns(raw)

    pd.testing.assert_frame_equal(raw, original)

    assert "PARTY_NAME" not in clean.columns
    assert "MOBILE" not in clean.columns


@pytest.mark.parametrize(
    "column",
    [
        "PARTY_NAME",
        "party_name",
        "Mobile",
        " MOBILE ",
        "VILLAGE",
        "Address",
        "PHONE_NUMBER",
        "EMAIL",
        "farmer_name",
        "buyer_name",
    ],
)
def test_personal_columns_are_blocked(column):
    """Detect personal columns regardless of formatting."""

    df = pd.DataFrame(columns=[
        "party_code",
        column,
    ])

    with pytest.raises(
        ValueError,
        match="SECURITY VIOLATION",
    ):
        assert_no_personal_columns(df)


def test_safe_columns_are_allowed():
    """Allow datasets containing only approved fields."""

    df = pd.DataFrame(columns=[
        "party_code",
        "txn_type",
        "qty_kg",
        "rate_per_kg",
    ])

    assert_no_personal_columns(df)


def test_valid_purchase_and_sale_codes():
    """Apply farmer validation only to purchases."""

    df = pd.DataFrame({
        "txn_type": ["PURCHASE", "PURCHASE", "SALE"],
        "party_code": ["F001", "F042", "B001"],
    })

    assert_valid_farmer_codes(df)


@pytest.mark.parametrize(
    "code",
    [
        None,
        "",
        "nan",
        "B001",
        "FABC",
        "f001",
        " F001 ",
    ],
)
def test_invalid_purchase_codes_are_blocked(code):
    """Prevent invalid farmer codes in clean data."""

    df = pd.DataFrame({
        "txn_type": ["PURCHASE"],
        "party_code": [code],
    })

    with pytest.raises(
        ValueError,
        match="SECURITY VIOLATION",
    ):
        assert_valid_farmer_codes(df)


def test_error_message_does_not_expose_input():
    """Ensure invalid identifiers do not leak into errors."""

    sensitive_value = "SYNTHETIC_PRIVATE_VALUE"

    with pytest.raises(ValueError) as error:
        standardise_farmer_code(sensitive_value)

    assert sensitive_value not in str(error.value)

    assert str(error.value) == "INVALID_FARMER_CODE"