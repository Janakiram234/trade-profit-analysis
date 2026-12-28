import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import duckdb
import pandas as pd
import streamlit as st

from metrics.calculate import calculate_metrics
from metrics.definitions import ANALYTICAL_QUERIES

DATABASE_PATH = Path(os.environ.get("TRADE_DB_PATH", "data/warehouse.duckdb"))

st.set_page_config(
    page_title="HarvestIQ | Kolar Fresh Analytics",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.title("HarvestIQ — Kolar Fresh Tomato Analytics")
st.caption("Release 1.0 • Dec 2025 – Nov 2026 • Anonymized Party Codes Only (BRD R11)")

if not DATABASE_PATH.is_file():
    st.error("Warehouse not found. Run `uv run python -m pipeline.run` first.")
    st.stop()

@st.cache_data(ttl=300)
def load_dashboard_data(db_path: str):
    metrics = calculate_metrics(Path(db_path))
    with duckdb.connect(db_path, read_only=True) as con:
        daily_bench = con.execute(ANALYTICAL_QUERIES["daily_purchase_vs_kolar"]).fetchdf()
        daily_sale_bench = con.execute(ANALYTICAL_QUERIES["daily_sale_vs_kolar"]).fetchdf()
        buyer_margins = con.execute(ANALYTICAL_QUERIES["buyer_margin_summary"]).fetchdf()
        buyer_delays = con.execute(ANALYTICAL_QUERIES["buyer_payment_delays"]).fetchdf()
        sourcing_rej = con.execute(ANALYTICAL_QUERIES["sourcing_and_rejection"]).fetchdf()
        sourcing_volume = con.execute(
            ANALYTICAL_QUERIES["sourcing_volume_by_month"]
        ).fetchdf()
        recon = con.execute("SELECT * FROM audit_reconciliation ORDER BY source_file").fetchdf()
    return (
        metrics,
        daily_bench,
        daily_sale_bench,
        buyer_margins,
        buyer_delays,
        sourcing_rej,
        sourcing_volume,
        recon,
    )

(
    metrics,
    daily_bench,
    daily_sale_bench,
    buyer_margins,
    buyer_delays,
    sourcing_rej,
    sourcing_volume,
    recon,
) = load_dashboard_data(str(DATABASE_PATH))

c1, c2, c3, c4 = st.columns(4)
c1.metric("Purchase Volume", f"{metrics['purchase_volume_kg']:,.0f} kg")
c2.metric("Avg Purchase Rate", f"₹{metrics['avg_purchase_rate_kg']:.2f}/kg")
c3.metric("Avg Sale Rate", f"₹{metrics['avg_sale_rate_kg']:.2f}/kg")
c4.metric("Rejection Rate", f"{metrics['overall_rejection_pct']:.2f}%")

c5, c6, c7, c8 = st.columns(4)
c5.metric("Sale Volume", f"{metrics['sale_volume_kg']:,.0f} kg")
c6.metric("Avg Buyer Pay Delay", f"{metrics['avg_buyer_payment_delay_days']:.1f} days")
c7.metric("Unpaid Sale Invoices", f"{metrics['unpaid_sale_invoices']:,}")
c8.metric("Kolar Glut Days", f"{metrics['kolar_glut_days_count']:,}")

tab1, tab2, tab3, tab4 = st.tabs(
    [
        "1. Buying vs Kolar APMC",
        "2. Buyer Margins & Delays",
        "3. Sourcing & Rejection",
        "4. Data Reconciliation",
    ]
)

with tab1:
    st.subheader("Daily Price Paid vs. Kolar APMC Benchmark (Rs/kg)")
    grade_sel = st.selectbox("Select Grade", ["GRADE_1", "GRADE_2", "GRADE_3"], index=1)
    glut_only = st.checkbox("Highlight / Filter Glut Days Only (Top 10% Kolar Arrivals)")

    df_b = daily_bench[daily_bench["grade"] == grade_sel].copy()
    if glut_only:
        df_b = df_b[df_b["is_kolar_glut_day"] == True]
    if not df_b.empty:
        df_b["txn_date"] = pd.to_datetime(df_b["txn_date"])
        df_b = df_b.sort_values("txn_date")
        chart_df = df_b[
            ["txn_date", "average_price_paid_per_kg", "kolar_benchmark_price_per_kg"]
        ].rename(
            columns={
                "average_price_paid_per_kg": "KFA Purchase (Rs/kg)",
                "kolar_benchmark_price_per_kg": "Kolar APMC Benchmark (Rs/kg)",
            }
        )
        st.line_chart(chart_df, x="txn_date")
        df_display = df_b.copy()
        df_display["txn_date"] = df_display["txn_date"].dt.date
        st.dataframe(df_display, use_container_width=True, hide_index=True)

    st.subheader("Daily Price Received vs. Kolar APMC Benchmark (Rs/kg)")
    df_s = daily_sale_bench[daily_sale_bench["grade"] == grade_sel].copy()
    if glut_only:
        df_s = df_s[df_s["is_kolar_glut_day"] == True]
    if not df_s.empty:
        df_s["txn_date"] = pd.to_datetime(df_s["txn_date"])
        df_s = df_s.sort_values("txn_date")
        sale_chart = df_s[
            [
                "txn_date",
                "average_price_received_per_kg",
                "kolar_benchmark_price_per_kg",
            ]
        ].rename(
            columns={
                "average_price_received_per_kg": "KFA Sale (Rs/kg)",
                "kolar_benchmark_price_per_kg": "Kolar APMC Benchmark (Rs/kg)",
            }
        )
        st.line_chart(sale_chart, x="txn_date")
        df_s["txn_date"] = df_s["txn_date"].dt.date
        st.dataframe(df_s, use_container_width=True, hide_index=True)

with tab2:
    st.subheader("Buyer Margin by Month and Grade (After Rejection & Freight)")
    st.dataframe(buyer_margins, use_container_width=True, hide_index=True)

    st.subheader("Buyer and Farmer Payment Delays")
    st.dataframe(buyer_delays, use_container_width=True, hide_index=True)

with tab3:
    st.subheader("Sourcing Volume & Rejection % by Collection Point & Month")
    cp_options = ["All"] + sorted(sourcing_rej["collection_point"].dropna().unique().tolist())
    cp_sel = st.selectbox("Collection Point", cp_options)
    df_sr = sourcing_rej if cp_sel == "All" else sourcing_rej[sourcing_rej["collection_point"] == cp_sel]

    df_vol = sourcing_volume
    if cp_sel != "All":
        df_vol = df_vol[df_vol["collection_point"] == cp_sel]
    monthly_vol = df_vol.sort_values(["year", "month"])
    st.bar_chart(monthly_vol, x="month_name", y="volume_kg", color="collection_point")
    st.subheader("Rejection by Collection Point, Month, and Grade")
    st.dataframe(df_sr, use_container_width=True, hide_index=True)

with tab4:
    st.subheader("12-Month Raw File Reconciliation (BRD R2 & Acceptance §12.1)")
    st.dataframe(recon, use_container_width=True, hide_index=True)
    st.info(
        f"Total Raw Rows: {int(recon['raw_rows'].sum()):,} | "
        f"Loaded w/ Standardization: {int(recon['loaded_with_correction'].sum()):,} | "
        f"Quarantined Duplicates: {int(recon['quarantined'].sum()):,}"
    )
