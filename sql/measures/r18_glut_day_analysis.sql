WITH kolar_daily AS (
    SELECT
        price_date,
        MAX(min_price_kg) AS min_price_kg,
        MAX(modal_price_kg) AS modal_price_kg,
        MAX(max_price_kg) AS max_price_kg,
        SUM(arrivals_tonnes) AS arrivals_tonnes
    FROM fact_market_prices
    WHERE market_name = 'Kolar APMC'
    GROUP BY price_date
),
purchases AS (
    SELECT
        txn_date,
        grade,
        COUNT(*) AS source_transaction_count,
        SUM(qty_kg) AS purchased_kg,
        SUM(gross_amount) / NULLIF(SUM(qty_kg), 0) AS average_price_paid_per_kg
    FROM fact_transactions
    WHERE txn_type = 'PURCHASE'
    GROUP BY txn_date, grade
)
SELECT
    p.txn_date,
    p.grade,
    p.source_transaction_count,
    k.arrivals_tonnes,
    p.purchased_kg,
    p.average_price_paid_per_kg,
    CASE p.grade
        WHEN 'GRADE_1' THEN k.max_price_kg
        WHEN 'GRADE_2' THEN k.modal_price_kg
        WHEN 'GRADE_3' THEN k.min_price_kg
    END AS kolar_grade_benchmark_per_kg,
    p.average_price_paid_per_kg
        - CASE p.grade
            WHEN 'GRADE_1' THEN k.max_price_kg
            WHEN 'GRADE_2' THEN k.modal_price_kg
            WHEN 'GRADE_3' THEN k.min_price_kg
          END AS paid_minus_market_per_kg
FROM purchases AS p
JOIN kolar_daily AS k ON k.price_date = p.txn_date
JOIN dim_calendar AS c ON c.cal_date = p.txn_date AND c.is_kolar_glut_day
WHERE p.grade IN ('GRADE_1', 'GRADE_2', 'GRADE_3')
ORDER BY p.txn_date, p.grade
