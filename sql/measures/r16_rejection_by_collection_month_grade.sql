SELECT
    c.year,
    c.month,
    c.month_name,
    COALESCE(NULLIF(trim(t.collection_point), ''), 'UNSPECIFIED') AS collection_point,
    t.grade,
    COUNT(*) AS source_transaction_count,
    SUM(t.qty_kg) AS volume_kg,
    SUM(t.rejected_qty_kg) AS rejected_kg,
    100.0 * SUM(t.rejected_qty_kg) / NULLIF(SUM(t.qty_kg), 0) AS rejection_pct
FROM fact_transactions AS t
JOIN dim_calendar AS c ON c.cal_date = t.txn_date
WHERE t.txn_type = 'PURCHASE'
GROUP BY
    c.year,
    c.month,
    c.month_name,
    COALESCE(NULLIF(trim(t.collection_point), ''), 'UNSPECIFIED'),
    t.grade
ORDER BY c.year, c.month, collection_point, t.grade
