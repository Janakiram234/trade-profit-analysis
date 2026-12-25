-- BRD R9 and R11: Code-only farmer dimension.
CREATE TABLE IF NOT EXISTS dim_farmers (
    party_code VARCHAR PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS dim_buyers (
    party_code VARCHAR PRIMARY KEY,
    buyer_channel VARCHAR,
    default_market VARCHAR
);

CREATE TABLE IF NOT EXISTS dim_collection_points (
    collection_point VARCHAR PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS dim_markets (
    market_name VARCHAR PRIMARY KEY,
    agmarknet_name VARCHAR,
    freight_rate_per_kg DOUBLE NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_calendar (
    cal_date DATE PRIMARY KEY,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_name VARCHAR NOT NULL,
    iso_week INTEGER NOT NULL,
    day_of_week VARCHAR NOT NULL,
    is_kolar_glut_day BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS fact_transactions (
    txn_no VARCHAR PRIMARY KEY,
    source_file VARCHAR NOT NULL,
    txn_date DATE NOT NULL,
    txn_type VARCHAR NOT NULL,
    party_code VARCHAR NOT NULL,
    collection_point VARCHAR,
    destination_market VARCHAR,
    variety VARCHAR NOT NULL,
    grade VARCHAR NOT NULL,
    qty_kg DOUBLE NOT NULL,
    rate_per_kg DOUBLE NOT NULL,
    gross_amount DOUBLE NOT NULL,
    reject_pct DOUBLE NOT NULL,
    good_qty_kg DOUBLE NOT NULL,
    rejected_qty_kg DOUBLE NOT NULL,
    freight_rate_kg DOUBLE NOT NULL,
    freight_cost DOUBLE NOT NULL,
    pay_date DATE,
    days_to_pay INTEGER,
    truck_no VARCHAR,
    row_status VARCHAR NOT NULL,
    correction_reasons VARCHAR
);

CREATE TABLE IF NOT EXISTS fact_market_prices (
    price_date DATE NOT NULL,
    market_name VARCHAR NOT NULL,
    variety VARCHAR NOT NULL,
    min_price_kg DOUBLE NOT NULL,
    max_price_kg DOUBLE NOT NULL,
    modal_price_kg DOUBLE NOT NULL,
    arrivals_tonnes DOUBLE NOT NULL,
    source_file VARCHAR NOT NULL,
    PRIMARY KEY (price_date, market_name, variety)
);

CREATE TABLE IF NOT EXISTS audit_reconciliation (
    source_file VARCHAR NOT NULL,
    raw_rows INTEGER NOT NULL,
    loaded_clean INTEGER NOT NULL,
    loaded_with_correction INTEGER NOT NULL,
    quarantined INTEGER NOT NULL
);
