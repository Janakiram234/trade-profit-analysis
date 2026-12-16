"""Each business metric is defined in one place as a warehouse query."""

METRICS = {
    "trade_count": "SELECT COUNT(*) FROM fact_trades",
    "total_profit": "SELECT COALESCE(SUM(profit), 0) FROM fact_trades",
    "win_rate_percent": """
        SELECT COALESCE(
            100.0 * COUNT(*) FILTER (WHERE profit > 0) / NULLIF(COUNT(*), 0),
            0
        )
        FROM fact_trades
    """,
    "average_profit": "SELECT COALESCE(AVG(profit), 0) FROM fact_trades",
}
