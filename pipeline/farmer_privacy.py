"""Farmer identifier standardisation and privacy protection.

References:
    BRD R9: Farmer dimension contains codes only.
    BRD R11: Farmers appear only as codes outside raw files.
    Annexure A.4: Prevent personal data exposure.
"""

import re

import pandas as pd


# Personal information must not appear in clean outputs.
PII_FORBIDDEN_COLUMNS = frozenset({
    "party_name",
    "farmer_name",
    "buyer_name",
    "name",
    "mobile",
    "mobile_number",
    "phone",
    "phone_number",
    "contact_number",
    "village",
    "address",
    "farmer_address",
    "email",
    "email_address",
})


# Farmer identifiers must start with F followed by digits.
FARMER_CODE_PATTERN = re.compile(r"F[0-9]+")


def remove_personal_columns(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Remove personal columns without modifying raw data."""

    personal_columns = [
        column
        for column in df.columns
        if str(column).strip().casefold()
        in PII_FORBIDDEN_COLUMNS
    ]

    return df.drop(columns=personal_columns).copy()


def standardise_farmer_code(value):
    """Validate and normalise an existing farmer identifier.

    Returns:
        tuple: Farmer code and optional correction reason.

    Raises:
        ValueError: Missing or invalid farmer identifier.
    """

    # Step 1: Check for missing identifiers.
    if pd.isna(value):
        raise ValueError("MISSING_FARMER_CODE")

    original = str(value)

    if not original.strip():
        raise ValueError("MISSING_FARMER_CODE")

    # Step 2: Normalise the identifier.
    code = original.strip().upper()

    # Step 3: Validate the farmer code format.
    if FARMER_CODE_PATTERN.fullmatch(code) is None:
        raise ValueError("INVALID_FARMER_CODE")

    # Step 4: Record normalisation when required.
    correction_reason = (
        "FARMER_CODE_NORMALIZED"
        if code != original
        else None
    )

    return code, correction_reason


def assert_no_personal_columns(
    df: pd.DataFrame,
) -> None:
    """Reject datasets containing forbidden personal columns."""

    leaked_columns = {
        str(column).strip().casefold()
        for column in df.columns
    }.intersection(PII_FORBIDDEN_COLUMNS)

    if leaked_columns:
        raise ValueError(
            "SECURITY VIOLATION: "
            "Forbidden personal columns detected"
        )


def assert_valid_farmer_codes(
    df: pd.DataFrame,
) -> None:
    """Ensure purchase records contain canonical farmer codes."""

    farmer_codes = df.loc[
        df["txn_type"] == "PURCHASE",
        "party_code",
    ]

    valid_codes = farmer_codes.map(
        lambda code: (
            isinstance(code, str)
            and FARMER_CODE_PATTERN.fullmatch(code)
            is not None
        )
    )

    if not valid_codes.all():
        raise ValueError(
            "SECURITY VIOLATION: "
            "Missing or invalid farmer identifiers"
        )