from pathlib import Path
import os

import duckdb
import streamlit as st

from metrics.calculate import calculate_metrics


DATABASE_PATH = Path(os.environ.get("TRADE_DB_PATH", "data/warehouse.duckdb"))

st.set_page_config(page_title="Trade Profit Analysis", layout="wide")
st.title("Trade Profit Analysis")

if not DATABASE_PATH.is_file():
    st.error("Warehouse not found. Run `make demo` or `make pipeline` first.")
    st.stop()

metrics = calculate_metrics(DATABASE_PATH)
columns = st.columns(4)
columns[0].metric("Trades", f"{metrics['trade_count']:,}")
columns[1].metric("Total profit", f"${metrics['total_profit']:,.2f}")
columns[2].metric("Win rate", f"{metrics['win_rate_percent']:.1f}%")
columns[3].metric("Average profit", f"${metrics['average_profit']:,.2f}")

with duckdb.connect(str(DATABASE_PATH), read_only=True) as connection:
    trades = connection.execute(
        "SELECT * FROM fact_trades ORDER BY trade_date, trade_id"
    ).fetchdf()

st.subheader("Trades")
st.dataframe(trades, use_container_width=True, hide_index=True)
if not trades.empty:
    daily_profit = (
        trades.dropna(subset=["trade_date"])
        .groupby("trade_date", as_index=False)["profit"]
        .sum()
    )
    if not daily_profit.empty:
        st.subheader("Daily profit")
        st.line_chart(daily_profit, x="trade_date", y="profit")
