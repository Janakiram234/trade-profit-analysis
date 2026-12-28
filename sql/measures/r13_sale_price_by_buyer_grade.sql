SELECT
    COALESCE(NULLIF(trim(party_code), ''), 'UNSPECIFIED') AS buyer_code,
    grade,
    COUNT(*) AS source_transaction_count,
    SUM(qty_kg) AS sold_kg,
    SUM(gross_amount) / NULLIF(SUM(qty_kg), 0) AS average_price_received_per_kg,
    SUM(gross_amount) AS gross_revenue
FROM fact_transactions
WHERE txn_type = 'SALE'
GROUP BY COALESCE(NULLIF(trim(party_code), ''), 'UNSPECIFIED'), grade
ORDER BY buyer_code, grade
