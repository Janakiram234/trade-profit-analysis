SELECT
    c.year,
    c.month,
    c.month_name,
    COALESCE(NULLIF(trim(t.collection_point), ''), 'UNSPECIFIED') AS collection_point,
    COUNT(*) AS source_transaction_count,
    SUM(t.qty_kg) AS volume_kg
FROM fact_transactions AS t
JOIN dim_calendar AS c ON c.cal_date = t.txn_date
WHERE t.txn_type = 'PURCHASE'
GROUP BY
    c.year,
    c.month,
    c.month_name,
    COALESCE(NULLIF(trim(t.collection_point), ''), 'UNSPECIFIED')
ORDER BY c.year, c.month, collection_point
