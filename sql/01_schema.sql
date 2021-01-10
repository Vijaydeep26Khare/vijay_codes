CREATE SCHEMA IF NOT EXISTS portfolio;

CREATE TABLE IF NOT EXISTS portfolio.stage_orders (
    batch_id          UUID NOT NULL,
    source_file       TEXT NOT NULL,
    staged_at         TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    order_id          TEXT,
    customer_id       TEXT,
    order_ts          TIMESTAMPTZ,
    region            TEXT,
    product_category  TEXT,
    quantity          INTEGER,
    unit_price        NUMERIC(12, 2),
    order_status      TEXT
);

CREATE INDEX IF NOT EXISTS ix_stage_orders_batch
    ON portfolio.stage_orders (batch_id);

CREATE TABLE IF NOT EXISTS portfolio.raw_orders (
    order_id          TEXT PRIMARY KEY,
    customer_id       TEXT NOT NULL,
    order_ts          TIMESTAMPTZ NOT NULL,
    region            TEXT NOT NULL,
    product_category  TEXT NOT NULL,
    quantity          INTEGER NOT NULL CHECK (quantity > 0),
    unit_price        NUMERIC(12, 2) NOT NULL CHECK (unit_price > 0),
    order_status      TEXT NOT NULL CHECK (
        order_status IN ('paid', 'shipped', 'cancelled', 'refunded')
    ),
    source_file       TEXT NOT NULL,
    batch_id          UUID NOT NULL,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE IF NOT EXISTS portfolio.batch_audit (
    batch_id      UUID PRIMARY KEY,
    merged_rows   BIGINT NOT NULL,
    merged_at     TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE IF NOT EXISTS portfolio.quality_results (
    batch_id        UUID NOT NULL,
    check_name      TEXT NOT NULL,
    observed_count  BIGINT NOT NULL,
    passed          BOOLEAN NOT NULL,
    checked_at      TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (batch_id, check_name)
);

CREATE TABLE IF NOT EXISTS portfolio.daily_sales (
    business_date  DATE NOT NULL,
    region         TEXT NOT NULL,
    product_category TEXT NOT NULL,
    order_status   TEXT NOT NULL,
    order_count    BIGINT NOT NULL,
    units_sold     BIGINT NOT NULL,
    gross_revenue  NUMERIC(18, 2) NOT NULL,
    refreshed_at   TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (business_date, region, product_category, order_status)
);
