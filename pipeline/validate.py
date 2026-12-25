import great_expectations as gx
import pandas as pd
import pandera.pandas as pa

from pipeline.farmer_privacy import (
    assert_no_personal_columns,
    assert_valid_farmer_codes,
)

TRANSACTION_SCHEMA = pa.DataFrameSchema(
    {
        "txn_no": pa.Column(str, nullable=False, unique=True),
        "source_file": pa.Column(str, nullable=False),
        "txn_date": pa.Column(object, nullable=False),
        "txn_type": pa.Column(str, checks=pa.Check.isin(["PURCHASE", "SALE"]), nullable=False),
        "party_code": pa.Column(str, nullable=False),
        "collection_point": pa.Column(str, nullable=True),
        "destination_market": pa.Column(str, nullable=True),
        "variety": pa.Column(str, checks=pa.Check.isin(["LOCAL", "HYBRID"]), nullable=False),
        "grade": pa.Column(str, checks=pa.Check.isin(["GRADE_1", "GRADE_2", "GRADE_3"]), nullable=False),
        "qty_kg": pa.Column(float, checks=pa.Check.gt(0), coerce=True),
        "rate_per_kg": pa.Column(float, checks=pa.Check.gt(0), coerce=True),
        "gross_amount": pa.Column(float, checks=pa.Check.ge(0), coerce=True),
        "reject_pct": pa.Column(float, checks=pa.Check.in_range(0.0, 1.0), coerce=True),
        "good_qty_kg": pa.Column(float, checks=pa.Check.ge(0), coerce=True),
        "rejected_qty_kg": pa.Column(float, checks=pa.Check.ge(0), coerce=True),
        "freight_rate_kg": pa.Column(float, checks=pa.Check.ge(0), coerce=True),
        "freight_cost": pa.Column(float, checks=pa.Check.ge(0), coerce=True),
        "pay_date": pa.Column(object, nullable=True),
        "days_to_pay": pa.Column(float, nullable=True, coerce=True),
        "truck_no": pa.Column(str, nullable=True),
        "row_status": pa.Column(str, checks=pa.Check.isin(["LOADED", "LOADED_WITH_CORRECTION"]), nullable=False),
        "correction_reasons": pa.Column(str, nullable=True),
    },
    strict=True,
)

MARKET_PRICE_SCHEMA = pa.DataFrameSchema(
    {
        "price_date": pa.Column(object, nullable=False),
        "market_name": pa.Column(str, checks=pa.Check.isin(["Kolar APMC", "Chintamani APMC"]), nullable=False),
        "variety": pa.Column(str, nullable=False),
        "min_price_kg": pa.Column(float, checks=pa.Check.gt(0), coerce=True),
        "max_price_kg": pa.Column(float, checks=pa.Check.gt(0), coerce=True),
        "modal_price_kg": pa.Column(float, checks=pa.Check.gt(0), coerce=True),
        "arrivals_tonnes": pa.Column(float, checks=pa.Check.ge(0), coerce=True),
        "source_file": pa.Column(str, nullable=False),
    },
    strict=True,
)


def validate_transactions(df: pd.DataFrame) -> pd.DataFrame:

    # Privacy validation (BRD R9, R11 and Annexure A.4).
    assert_no_personal_columns(df)

    # Validate farmer identifiers before schema validation.
    assert_valid_farmer_codes(df)

    # Validate the transaction schema.
    validated = TRANSACTION_SCHEMA.validate(df)

    context = gx.get_context(mode="ephemeral")
    batch = (
        context.data_sources.add_pandas(name="kfa_txn_src")
        .add_dataframe_asset(name="transactions")
        .add_batch_definition_whole_dataframe(name="all_txns")
        .get_batch(batch_parameters={"dataframe": validated})
    )
    validator = context.get_validator(
        batch=batch,
        create_expectation_suite_with_name="kfa_transaction_suite",
    )
    checks = [
        validator.expect_column_values_to_not_be_null("txn_no"),
        validator.expect_column_values_to_be_unique("txn_no"),
        validator.expect_column_values_to_be_in_set("txn_type", ["PURCHASE", "SALE"]),
        validator.expect_column_values_to_be_in_set("grade", ["GRADE_1", "GRADE_2", "GRADE_3"]),
        validator.expect_column_values_to_be_between("qty_kg", min_value=0, strict_min=True),
        validator.expect_column_values_to_be_between("rate_per_kg", min_value=0, strict_min=True),
        validator.expect_column_values_to_be_between("reject_pct", min_value=0.0, max_value=1.0),
    ]
    failed = [c.expectation_config.type for c in checks if not c.success]
    if failed:
        raise ValueError(f"Great Expectations transaction validation failed on: {failed}")
    return validated


def validate_market_prices(df: pd.DataFrame) -> pd.DataFrame:
    validated = MARKET_PRICE_SCHEMA.validate(df)
    if (validated["min_price_kg"] > validated["modal_price_kg"]).any() or (
        validated["modal_price_kg"] > validated["max_price_kg"]
    ).any():
        raise ValueError("Agmarknet price ordering violated: expected min <= modal <= max")
    return validated
