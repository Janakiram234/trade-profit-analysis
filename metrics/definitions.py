"""Each HarvestIQ business metric is defined once as a canonical warehouse query (BRD R10)."""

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

ANALYTICAL_QUERIES = {
    # R12 & Rule 3: Daily purchase price vs Kolar APMC grade benchmark
    "daily_purchase_vs_kolar": """
        WITH kolar_daily AS (
            SELECT
                price_date,
                MAX(max_price_kg) AS kolar_max_kg,
                MAX(modal_price_kg) AS kolar_modal_kg,
                MAX(min_price_kg) AS kolar_min_kg
            FROM fact_market_prices
            WHERE market_name = 'Kolar APMC'
            GROUP BY price_date
        )
        SELECT
            t.txn_date,
            t.grade,
            SUM(t.qty_kg) AS purchase_kg,
            ROUND(SUM(t.gross_amount) / NULLIF(SUM(t.qty_kg), 0), 2) AS avg_purchase_kg,
            ROUND(
                CASE t.grade
                    WHEN 'GRADE_1' THEN k.kolar_max_kg
                    WHEN 'GRADE_2' THEN k.kolar_modal_kg
                    ELSE k.kolar_min_kg
                END, 2
            ) AS kolar_benchmark_kg,
            c.is_kolar_glut_day
        FROM fact_transactions t
        LEFT JOIN kolar_daily k ON t.txn_date = k.price_date
        LEFT JOIN dim_calendar c ON t.txn_date = c.cal_date
        WHERE t.txn_type = 'PURCHASE'
        GROUP BY t.txn_date, t.grade, k.kolar_max_kg, k.kolar_modal_kg, k.kolar_min_kg, c.is_kolar_glut_day
        ORDER BY t.txn_date, t.grade
    """,
    # Client Answer #1: Modern Trade (Direct-MT) sales benchmarked vs Kolar APMC max price
    "modern_trade_vs_kolar_max": """
        WITH kolar_daily AS (
            SELECT price_date, MAX(max_price_kg) AS kolar_max_kg
            FROM fact_market_prices
            WHERE market_name = 'Kolar APMC'
            GROUP BY price_date
        )
        SELECT
            s.txn_date,
            SUM(s.qty_kg) AS mt_sold_kg,
            ROUND(SUM(s.gross_amount) / NULLIF(SUM(s.qty_kg), 0), 2) AS mt_avg_sale_kg,
            ROUND(k.kolar_max_kg, 2) AS kolar_max_benchmark_kg,
            ROUND((SUM(s.gross_amount) / NULLIF(SUM(s.qty_kg), 0)) - k.kolar_max_kg, 2) AS spread_vs_kolar_max
        FROM fact_transactions s
        LEFT JOIN kolar_daily k ON s.txn_date = k.price_date
        WHERE s.txn_type = 'SALE' AND s.destination_market = 'Direct-MT'
        GROUP BY s.txn_date, k.kolar_max_kg
        ORDER BY s.txn_date
    """,
    # Client Answer #3: Mixed-grade truck sales split by same-day collection point purchase grade shares
    "truck_sales_grade_split": """
        WITH daily_cp_purchases AS (
            SELECT
                txn_date,
                COALESCE(collection_point, 'UNSPECIFIED') AS cp,
                grade,
                SUM(qty_kg) AS grade_pur_kg
            FROM fact_transactions
            WHERE txn_type = 'PURCHASE'
            GROUP BY txn_date, COALESCE(collection_point, 'UNSPECIFIED'), grade
        ),
        daily_purchase_shares AS (
            SELECT
                txn_date,
                grade,
                SUM(grade_pur_kg) / NULLIF(SUM(SUM(grade_pur_kg)) OVER (PARTITION BY txn_date), 0) AS grade_share
            FROM daily_cp_purchases
            GROUP BY txn_date, grade
        ),
        multi_grade_trucks AS (
            SELECT truck_no, txn_date
            FROM fact_transactions
            WHERE txn_type = 'SALE' AND truck_no IS NOT NULL
            GROUP BY truck_no, txn_date
            HAVING COUNT(DISTINCT grade) > 1
        )
        SELECT
            s.truck_no,
            s.txn_date,
            s.destination_market,
            COALESCE(dps.grade, s.grade) AS allocated_grade,
            ROUND(SUM(s.qty_kg) * COALESCE(dps.grade_share, 1.0), 2) AS allocated_qty_kg,
            ROUND(SUM(s.gross_amount) * COALESCE(dps.grade_share, 1.0), 2) AS allocated_revenue
        FROM fact_transactions s
        JOIN multi_grade_trucks m ON s.truck_no = m.truck_no AND s.txn_date = m.txn_date
        LEFT JOIN daily_purchase_shares dps ON s.txn_date = dps.txn_date
        WHERE s.txn_type = 'SALE'
        GROUP BY s.truck_no, s.txn_date, s.destination_market, COALESCE(dps.grade, s.grade), dps.grade_share
        ORDER BY s.txn_date, s.truck_no, allocated_grade
    """,
    # R13 & R17: Buyer margin sheet (reconciles to Finance Weekly Margin Sheet)
    "buyer_margin_summary": """
        WITH overall_cost AS (
            SELECT
                SUM(gross_amount) / NULLIF(SUM(qty_kg), 0) AS avg_pur_kg,
                SUM(rejected_qty_kg) / NULLIF(SUM(qty_kg), 0) AS rej_share
            FROM fact_transactions
            WHERE txn_type = 'PURCHASE'
        ),
        sauce_recovery AS (
            SELECT COALESCE(SUM(gross_amount) / NULLIF(SUM(qty_kg), 0), 0) AS recovery_kg
            FROM fact_transactions
            WHERE txn_type = 'SALE' AND destination_market = 'Hosur'
        )
        SELECT
            COALESCE(NULLIF(s.party_code, 'nan'), 'UNSPECIFIED') AS buyer_code,
            COALESCE(b.buyer_channel, 'Unspecified') AS buyer_channel,
            ROUND(SUM(s.qty_kg), 1) AS kg_sold,
            ROUND(SUM(s.gross_amount) / NULLIF(SUM(s.qty_kg), 0), 2) AS avg_sale_kg,
            ROUND(oc.avg_pur_kg, 2) AS avg_purchase_kg,
            ROUND(oc.rej_share * 100.0, 2) AS rejection_pct,
            ROUND(AVG(s.freight_rate_kg), 2) AS avg_freight_kg,
            ROUND(
                (SUM(s.gross_amount) / NULLIF(SUM(s.qty_kg), 0))
                - ((oc.avg_pur_kg - (oc.rej_share * sr.recovery_kg)) / NULLIF(1.0 - oc.rej_share, 0))
                - AVG(s.freight_rate_kg),
                2
            ) AS net_margin_per_kg
        FROM fact_transactions s
        LEFT JOIN dim_buyers b ON s.party_code = b.party_code
        CROSS JOIN overall_cost oc
        CROSS JOIN sauce_recovery sr
        WHERE s.txn_type = 'SALE'
        GROUP BY COALESCE(NULLIF(s.party_code, 'nan'), 'UNSPECIFIED'), COALESCE(b.buyer_channel, 'Unspecified'), oc.avg_pur_kg, oc.rej_share, sr.recovery_kg
        ORDER BY kg_sold DESC
    """,
    # R14: Buyer payment delays
    "buyer_payment_delays": """
        SELECT
            COALESCE(NULLIF(party_code, 'nan'), 'UNSPECIFIED') AS buyer_code,
            COUNT(*) AS total_invoices,
            COUNT(pay_date) AS paid_invoices,
            COUNT(*) - COUNT(pay_date) AS unpaid_invoices,
            ROUND(AVG(days_to_pay), 1) AS avg_days_to_pay,
            MAX(days_to_pay) AS max_days_to_pay
        FROM fact_transactions
        WHERE txn_type = 'SALE'
        GROUP BY COALESCE(NULLIF(party_code, 'nan'), 'UNSPECIFIED')
        ORDER BY avg_days_to_pay DESC NULLS FIRST
    """,
    # R15 & R16: Sourcing volume & rejection % by collection point and month
    "sourcing_and_rejection": """
        SELECT
            c.year,
            c.month,
            c.month_name,
            t.collection_point,
            t.grade,
            ROUND(SUM(t.qty_kg), 1) AS volume_kg,
            ROUND(100.0 * SUM(t.rejected_qty_kg) / NULLIF(SUM(t.qty_kg), 0), 2) AS rejection_pct
        FROM fact_transactions t
        JOIN dim_calendar c ON t.txn_date = c.cal_date
        WHERE t.txn_type = 'PURCHASE'
        GROUP BY c.year, c.month, c.month_name, t.collection_point, t.grade
        ORDER BY c.year, c.month, t.collection_point, t.grade
    """,
}
