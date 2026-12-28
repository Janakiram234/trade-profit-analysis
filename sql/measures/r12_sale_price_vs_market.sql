WITH kolar_daily AS (
    SELECT
        price_date,
        MAX(min_price_kg) AS min_price_kg,
        MAX(modal_price_kg) AS modal_price_kg,
        MAX(max_price_kg) AS max_price_kg
    FROM fact_market_prices
    WHERE market_name = 'Kolar APMC'
    GROUP BY price_date
),
sale_daily AS (
    SELECT
        txn_date,
        grade,
        destination_market,
        COUNT(*) AS source_transaction_count,
        SUM(qty_kg) AS sold_kg,
        SUM(gross_amount) / NULLIF(SUM(qty_kg), 0) AS average_price_received_per_kg
    FROM fact_transactions
    WHERE txn_type = 'SALE'
    GROUP BY txn_date, grade, destination_market
),
compared AS (
    SELECT
        s.*,
        CASE
            WHEN s.destination_market = 'Direct-MT' THEN k.max_price_kg
            WHEN s.grade = 'GRADE_1' THEN k.max_price_kg
            WHEN s.grade = 'GRADE_2' THEN k.modal_price_kg
            WHEN s.grade = 'GRADE_3' THEN k.min_price_kg
        END AS kolar_benchmark_price_per_kg,
        CASE
            WHEN s.destination_market = 'Direct-MT' THEN 'KOLAR_MAX_CONFIRMED_D01'
            WHEN s.grade = 'GRADE_1' THEN 'KOLAR_MAX_GRADE_1'
            WHEN s.grade = 'GRADE_2' THEN 'KOLAR_MODAL_GRADE_2'
            WHEN s.grade = 'GRADE_3' THEN 'KOLAR_MIN_GRADE_3'
        END AS benchmark_rule
    FROM sale_daily AS s
    JOIN kolar_daily AS k ON k.price_date = s.txn_date
)
SELECT
    txn_date,
    grade,
    COALESCE(destination_market, 'UNSPECIFIED') AS destination_market,
    source_transaction_count,
    sold_kg,
    average_price_received_per_kg,
    kolar_benchmark_price_per_kg,
    average_price_received_per_kg - kolar_benchmark_price_per_kg
        AS received_minus_market_per_kg,
    benchmark_rule,
    COALESCE(c.is_kolar_glut_day, FALSE) AS is_kolar_glut_day
FROM compared
LEFT JOIN dim_calendar AS c ON c.cal_date = compared.txn_date
WHERE kolar_benchmark_price_per_kg IS NOT NULL
ORDER BY txn_date, grade, destination_market
