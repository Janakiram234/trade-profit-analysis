WITH scopes AS (
    SELECT 'Full 12 months' AS reporting_scope, 1 AS include_july
    UNION ALL
    SELECT 'Excluding July glut weeks', 0
),
purchase_costs AS (
    SELECT
        c.year,
        c.month,
        t.grade,
        SUM(t.gross_amount) AS purchase_spend,
        SUM(t.rejected_qty_kg) AS rejected_kg,
        SUM(t.good_qty_kg) AS good_purchase_kg,
        SUM(t.qty_kg) AS purchased_kg,
        SUM(t.rejected_qty_kg) / NULLIF(SUM(t.qty_kg), 0) AS rejection_share
    FROM fact_transactions AS t
    JOIN dim_calendar AS c ON c.cal_date = t.txn_date
    WHERE t.txn_type = 'PURCHASE'
    GROUP BY c.year, c.month, t.grade
),
sauce_recovery AS (
    SELECT
        c.year,
        c.month,
        SUM(t.gross_amount) / NULLIF(SUM(t.qty_kg), 0) AS recovery_price_per_kg
    FROM fact_transactions AS t
    JOIN dim_calendar AS c ON c.cal_date = t.txn_date
    WHERE t.txn_type = 'SALE'
      AND t.destination_market = 'Hosur'
    GROUP BY c.year, c.month
),
calendar_months AS (
    SELECT DISTINCT year, month, month_name
    FROM dim_calendar
),
sales AS (
    SELECT
        c.year,
        c.month,
        t.grade,
        COALESCE(NULLIF(trim(t.party_code), ''), 'UNSPECIFIED') AS buyer_code,
        COUNT(*) AS source_transaction_count,
        SUM(t.qty_kg) AS sold_kg,
        SUM(t.gross_amount) AS sale_revenue,
        SUM(t.freight_cost) AS freight_cost
    FROM fact_transactions AS t
    JOIN dim_calendar AS c ON c.cal_date = t.txn_date
    WHERE t.txn_type = 'SALE'
    GROUP BY
        c.year,
        c.month,
        t.grade,
        COALESCE(NULLIF(trim(t.party_code), ''), 'UNSPECIFIED')
),
margin_rows AS (
    SELECT
        s.reporting_scope,
        x.year,
        x.month,
        c.month_name,
        x.buyer_code,
        x.grade,
        x.source_transaction_count,
        x.sold_kg,
        x.sale_revenue / NULLIF(x.sold_kg, 0) AS average_sale_price_per_kg,
        p.purchased_kg,
        p.rejection_share * 100.0 AS rejection_pct,
        COALESCE(r.recovery_price_per_kg, 0.0) AS sauce_recovery_price_per_kg,
        (
            p.purchase_spend
            - p.rejected_kg * COALESCE(r.recovery_price_per_kg, 0.0)
        ) / NULLIF(p.good_purchase_kg, 0) AS net_purchase_cost_per_good_kg,
        x.freight_cost / NULLIF(x.sold_kg, 0) AS freight_cost_per_sold_kg,
        x.sale_revenue / NULLIF(x.sold_kg, 0)
            - (
                p.purchase_spend
                - p.rejected_kg * COALESCE(r.recovery_price_per_kg, 0.0)
              ) / NULLIF(p.good_purchase_kg, 0)
            - x.freight_cost / NULLIF(x.sold_kg, 0) AS margin_per_kg_sold
    FROM sales AS x
    JOIN purchase_costs AS p
      ON p.year = x.year AND p.month = x.month AND p.grade = x.grade
    CROSS JOIN scopes AS s
    JOIN calendar_months AS c
      ON c.year = x.year AND c.month = x.month
    LEFT JOIN sauce_recovery AS r ON r.year = x.year AND r.month = x.month
    WHERE s.include_july = 1 OR x.month <> 7
)
SELECT
    reporting_scope,
    year,
    month,
    month_name,
    buyer_code,
    grade,
    source_transaction_count,
    sold_kg,
    average_sale_price_per_kg,
    purchased_kg,
    rejection_pct,
    sauce_recovery_price_per_kg,
    net_purchase_cost_per_good_kg,
    freight_cost_per_sold_kg,
    margin_per_kg_sold
FROM margin_rows
ORDER BY reporting_scope, year, month, buyer_code, grade
