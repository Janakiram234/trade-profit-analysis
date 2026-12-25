"""Quantity standardisation for HarvestIQ Release 1.0.

References:
    BRD R5: Standardise transaction quantities to kg.
    BRD Section 11, Rule 1: One crate equals 15 kg.
"""

import math


STANDARD_UNIT = "KG"

CRATE_KG = 15
QUINTAL_KG = 100

CONVERSION_FACTORS = {
    "KG": 1,
    "CRATES": CRATE_KG,
    "QTL": QUINTAL_KG,
}


def standardise_quantity(quantity, unit):
    """Convert a valid transaction quantity to kilograms.

    Returns:
        tuple: Converted quantity and correction reason.

    Raises:
        ValueError: If the quantity or unit is invalid.
    """

    # Step 1: Convert quantity to a numeric value.
    try:
        qty = float(quantity)
    except (ValueError, TypeError):
        raise ValueError("INVALID_QUANTITY") from None

    # Step 2: Validate the quantity.
    if not math.isfinite(qty) or qty <= 0:
        raise ValueError("INVALID_QUANTITY")

    # Step 3: Normalise the source unit.
    normalised_unit = str(unit).strip().upper()

    # Step 4: Validate the source unit.
    if normalised_unit not in CONVERSION_FACTORS:
        raise ValueError("INVALID_UNIT")

    # Step 5: Convert the quantity to kilograms.
    qty_kg = qty * CONVERSION_FACTORS[normalised_unit]

    if not math.isfinite(qty_kg):
        raise ValueError("INVALID_QUANTITY")

    # Step 6: Generate a safe correction reason.
    correction_reason = None

    if normalised_unit != STANDARD_UNIT:
        correction_reason = (
            f"QTY_{normalised_unit}_TO_KG"
        )

    return qty_kg, correction_reason