"""Tests for quantity standardisation.

References:
    BRD R3: Automated data validation.
    BRD R5: Standardise quantities to kilograms.
    BRD Section 11, Rule 1: 15 kg per crate.
"""

import pytest

from pipeline.quantity_standardisation import (
    standardise_quantity,
    STANDARD_UNIT,
    CRATE_KG,
    QUINTAL_KG,
)


def test_conversion_constants():
    """Verify the approved conversion factors."""
    assert STANDARD_UNIT == "KG"
    assert CRATE_KG == 15
    assert QUINTAL_KG == 100


@pytest.mark.parametrize(
    "quantity, unit, expected_qty, expected_reason",
    [
        (10, "Kg", 10.0, None),
        (10, "Crates", 150.0, "QTY_CRATES_TO_KG"),
        (10, "Qtl", 1000.0, "QTY_QTL_TO_KG"),
        (2.5, "Crates", 37.5, "QTY_CRATES_TO_KG"),
        (0.5, "Qtl", 50.0, "QTY_QTL_TO_KG"),
        ("10", "Kg", 10.0, None),
        (10, " crates ", 150.0, "QTY_CRATES_TO_KG"),
        (10, "kg", 10.0, None),
        (10, "QTL", 1000.0, "QTY_QTL_TO_KG"),
    ],
)
def test_valid_quantity_conversion(
    quantity, unit, expected_qty, expected_reason
):
    """Verify valid conversions and correction reasons."""

    qty_kg, reason = standardise_quantity(quantity, unit)

    assert qty_kg == pytest.approx(expected_qty)
    assert reason == expected_reason


@pytest.mark.parametrize(
    "quantity",
    [
        0,
        -10,
        None,
        "",
        "abc",
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_quantity(quantity):
    """Reject missing, invalid and non-positive quantities."""

    with pytest.raises(
        ValueError, match="^INVALID_QUANTITY$"
    ):
        standardise_quantity(quantity, "Kg")


@pytest.mark.parametrize(
    "unit",
    [
        "Tonnes",
        "Grams",
        "Unknown",
        "",
        None,
    ],
)
def test_invalid_unit(unit):
    """Reject unsupported or missing source units."""

    with pytest.raises(
        ValueError, match="^INVALID_UNIT$"
    ):
        standardise_quantity(10, unit)


def test_conversion_overflow():
    """Reject quantities that become infinite after conversion."""

    with pytest.raises(
        ValueError, match="^INVALID_QUANTITY$"
    ):
        standardise_quantity(1e308, "Qtl")