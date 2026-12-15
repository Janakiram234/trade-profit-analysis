import great_expectations as gx
import pandas as pd
import pandera.pandas as pa


trades = pd.DataFrame(
    {
        "trade_id": ["T-001", "T-002"],
        "quantity": [10.0, 5.0],
        "price": [125.50, 80.25],
        "profit": [42.50, -12.00],
    }
)

trade_schema = pa.DataFrameSchema(
    {
        "trade_id": pa.Column(str, nullable=False, unique=True),
        "quantity": pa.Column(float, checks=pa.Check.gt(0)),
        "price": pa.Column(float, checks=pa.Check.gt(0)),
        "profit": pa.Column(float),
    }
)
trade_schema.validate(trades)
print("Pandera validation passed")

context = gx.get_context(mode="ephemeral")
batch_definition = (
    context.data_sources.add_pandas(name="trades")
    .add_dataframe_asset(name="trade_data")
    .add_batch_definition_whole_dataframe(name="all_trades")
)
batch = batch_definition.get_batch(batch_parameters={"dataframe": trades})
validator = context.get_validator(
    batch=batch,
    create_expectation_suite_with_name="trade_expectations",
)

expectations = [
    validator.expect_column_values_to_not_be_null("trade_id"),
    validator.expect_column_values_to_be_unique("trade_id"),
    validator.expect_column_values_to_be_between(
        "quantity", min_value=0, strict_min=True
    ),
    validator.expect_column_values_to_be_between(
        "price", min_value=0, strict_min=True
    ),
]
if not all(expectation.success for expectation in expectations):
    raise ValueError("Great Expectations validation failed")
print("Great Expectations validation passed")
