CREATE TABLE IF NOT EXISTS dim_symbols (
    symbol VARCHAR PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS fact_trades (
    trade_id VARCHAR PRIMARY KEY,
    symbol VARCHAR NOT NULL,
    trade_date DATE,
    quantity DOUBLE NOT NULL,
    price DOUBLE NOT NULL,
    profit DOUBLE NOT NULL
);
