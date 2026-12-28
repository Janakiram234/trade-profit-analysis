SELECT
    CASE txn_type
        WHEN 'SALE' THEN 'BUYER'
        WHEN 'PURCHASE' THEN 'FARMER'
    END AS counterparty_type,
    COALESCE(NULLIF(trim(party_code), ''), 'UNSPECIFIED') AS counterparty_code,
    COUNT(*) AS paid_invoice_count,
    AVG(days_to_pay) AS average_days_to_payment,
    median(days_to_pay) AS median_days_to_payment,
    MAX(days_to_pay) AS maximum_days_to_payment,
    MIN(days_to_pay) AS minimum_days_to_payment
FROM fact_transactions
WHERE txn_type IN ('SALE', 'PURCHASE')
  AND days_to_pay IS NOT NULL
GROUP BY counterparty_type, COALESCE(NULLIF(trim(party_code), ''), 'UNSPECIFIED')
ORDER BY counterparty_type, counterparty_code
