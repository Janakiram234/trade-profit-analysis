import great_expectations as gx
import pandas as pd
import pandera.pandas as pa


TRADE_SCHEMA = pa.DataFrameSchema(
    {
        "trade_id": pa.Column(str, nullable=False, unique=True),
        "symbol": pa.Column(str, nullable=False),
        "trade_date": pa.Column(object, nullable=True),
        "quantity": pa.Column(float, checks=pa.Check.gt(0), coerce=True),
        "price": pa.Column(float, checks=pa.Check.gt(0), coerce=True),
        "profit": pa.Column(float, coerce=True),
    },
    strict=True,
)


def validate_trades(trades: pd.DataFrame) -> pd.DataFrame:
    """Validate normalized trades with Pandera and Great Expectations."""
    validated = TRADE_SCHEMA.validate(trades)

    context = gx.get_context(mode="ephemeral")
    batch_definition = (
        context.data_sources.add_pandas(name="trade_validation")
        .add_dataframe_asset(name="trades")
        .add_batch_definition_whole_dataframe(name="all_trades")
    )
    batch = batch_definition.get_batch(batch_parameters={"dataframe": validated})
    validator = context.get_validator(
        batch=batch,
        create_expectation_suite_with_name="trade_expectations",
    )
    results = [
        validator.expect_column_values_to_not_be_null("trade_id"),
        validator.expect_column_values_to_be_unique("trade_id"),
        validator.expect_column_values_to_be_between(
            "quantity", min_value=0, strict_min=True
        ),
        validator.expect_column_values_to_be_between(
            "price", min_value=0, strict_min=True
        ),
    ]
    if not all(result.success for result in results):
        raise ValueError("Great Expectations trade validation failed")
    return validated
