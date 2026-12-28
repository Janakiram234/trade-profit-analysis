"""Each HarvestIQ business metric is defined once as a canonical warehouse query (BRD R10)."""

from pathlib import Path

METRICS = {
    "total_transactions": "SELECT COUNT(*) FROM fact_transactions",
    "purchase_volume_kg": """
        SELECT COALESCE(SUM(qty_kg), 0)
        FROM fact_transactions
        WHERE txn_type = 'PURCHASE'
    """,
    "sale_volume_kg": """
        SELECT COALESCE(SUM(qty_kg), 0)
        FROM fact_transactions
        WHERE txn_type = 'SALE'
    """,
    "avg_purchase_rate_kg": """
        SELECT COALESCE(SUM(gross_amount) / NULLIF(SUM(qty_kg), 0), 0)
        FROM fact_transactions
        WHERE txn_type = 'PURCHASE'
    """,
    "avg_sale_rate_kg": """
        SELECT COALESCE(SUM(gross_amount) / NULLIF(SUM(qty_kg), 0), 0)
        FROM fact_transactions
        WHERE txn_type = 'SALE'
    """,
    "overall_rejection_pct": """
        SELECT COALESCE(100.0 * SUM(rejected_qty_kg) / NULLIF(SUM(qty_kg), 0), 0)
        FROM fact_transactions
        WHERE txn_type = 'PURCHASE'
    """,
    "avg_buyer_payment_delay_days": """
        SELECT COALESCE(AVG(days_to_pay), 0)
        FROM fact_transactions
        WHERE txn_type = 'SALE' AND days_to_pay IS NOT NULL
    """,
    "unpaid_sale_invoices": """
        SELECT COUNT(*)
        FROM fact_transactions
        WHERE txn_type = 'SALE' AND pay_date IS NULL
    """,
    "kolar_glut_days_count": """
        SELECT COUNT(*)
        FROM dim_calendar
        WHERE is_kolar_glut_day = TRUE
    """,
}

MEASURE_SQL_DIR = Path(__file__).resolve().parents[1] / "sql" / "measures"
MEASURE_SQL_FILES = {
    "daily_purchase_vs_kolar": "r12_purchase_price_vs_market.sql",
    "daily_sale_vs_kolar": "r12_sale_price_vs_market.sql",
    "sale_price_by_buyer_grade": "r13_sale_price_by_buyer_grade.sql",
    "payment_delays": "r14_payment_delays.sql",
    "sourcing_volume_by_month": "r15_sourcing_volume.sql",
    "rejection_by_collection_month_grade": "r16_rejection_by_collection_month_grade.sql",
    "buyer_margin_by_month_grade": "r17_margin_by_buyer_month_grade.sql",
    "glut_day_purchase_vs_kolar": "r18_glut_day_analysis.sql",
}

# SQL files are the single source for both persisted results and dashboard queries.
ANALYTICAL_QUERIES = {
    key: (MEASURE_SQL_DIR / filename).read_text(encoding="utf-8").strip().rstrip(";")
    for key, filename in MEASURE_SQL_FILES.items()
}
ANALYTICAL_QUERIES.update(
    {
        "buyer_margin_summary": ANALYTICAL_QUERIES["buyer_margin_by_month_grade"],
        "buyer_payment_delays": ANALYTICAL_QUERIES["payment_delays"],
        "sourcing_and_rejection": ANALYTICAL_QUERIES[
            "rejection_by_collection_month_grade"
        ],
    }
)
