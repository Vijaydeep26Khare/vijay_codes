CREATE OR REPLACE PROCEDURE portfolio.sp_check_batch_quality(p_batch_id UUID)
LANGUAGE plpgsql
AS $$
DECLARE
    v_rows       BIGINT;
    v_missing    BIGINT;
    v_invalid    BIGINT;
    v_duplicates BIGINT;
BEGIN
    SELECT COUNT(*) INTO v_rows
    FROM portfolio.stage_orders
    WHERE batch_id = p_batch_id;

    SELECT COUNT(*) INTO v_missing
    FROM portfolio.stage_orders
    WHERE batch_id = p_batch_id
      AND (NULLIF(BTRIM(order_id), '') IS NULL
        OR NULLIF(BTRIM(customer_id), '') IS NULL
        OR order_ts IS NULL
        OR NULLIF(BTRIM(region), '') IS NULL
        OR NULLIF(BTRIM(product_category), '') IS NULL);

    SELECT COUNT(*) INTO v_invalid
    FROM portfolio.stage_orders
    WHERE batch_id = p_batch_id
      AND (quantity IS NULL OR quantity <= 0
        OR unit_price IS NULL OR unit_price <= 0
        OR order_status IS NULL
        OR order_status NOT IN ('paid', 'shipped', 'cancelled', 'refunded'));

    SELECT COUNT(*) INTO v_duplicates
    FROM (
        SELECT order_id
        FROM portfolio.stage_orders
        WHERE batch_id = p_batch_id
        GROUP BY order_id
        HAVING COUNT(*) > 1
    ) duplicate_orders;

    DELETE FROM portfolio.quality_results WHERE batch_id = p_batch_id;

    INSERT INTO portfolio.quality_results
        (batch_id, check_name, observed_count, passed)
    VALUES
        (p_batch_id, 'non_empty_batch', v_rows, v_rows > 0),
        (p_batch_id, 'required_fields_present', v_missing, v_missing = 0),
        (p_batch_id, 'valid_quantity_price_status', v_invalid, v_invalid = 0),
        (p_batch_id, 'unique_order_ids', v_duplicates, v_duplicates = 0);
END;
$$;

CREATE OR REPLACE PROCEDURE portfolio.sp_merge_orders(p_batch_id UUID)
LANGUAGE plpgsql
AS $$
DECLARE
    v_rows       BIGINT;
    v_invalid    BIGINT;
    v_duplicates BIGINT;
BEGIN
    SELECT COUNT(*) INTO v_rows
    FROM portfolio.stage_orders
    WHERE batch_id = p_batch_id;

    IF v_rows = 0 THEN
        RAISE EXCEPTION 'No staged rows found for batch %', p_batch_id;
    END IF;

    SELECT COUNT(*) INTO v_invalid
    FROM portfolio.stage_orders
    WHERE batch_id = p_batch_id
      AND (NULLIF(BTRIM(order_id), '') IS NULL
        OR NULLIF(BTRIM(customer_id), '') IS NULL
        OR order_ts IS NULL
        OR NULLIF(BTRIM(region), '') IS NULL
        OR NULLIF(BTRIM(product_category), '') IS NULL
        OR quantity IS NULL OR quantity <= 0
        OR unit_price IS NULL OR unit_price <= 0
        OR order_status IS NULL
        OR order_status NOT IN ('paid', 'shipped', 'cancelled', 'refunded'));

    SELECT COUNT(*) INTO v_duplicates
    FROM (
        SELECT order_id
        FROM portfolio.stage_orders
        WHERE batch_id = p_batch_id
        GROUP BY order_id
        HAVING COUNT(*) > 1
    ) duplicate_orders;

    IF v_invalid > 0 OR v_duplicates > 0 THEN
        RAISE EXCEPTION
            'Batch % failed validation (invalid rows: %, duplicate order IDs: %)',
            p_batch_id, v_invalid, v_duplicates;
    END IF;

    INSERT INTO portfolio.raw_orders AS target
        (order_id, customer_id, order_ts, region, product_category,
         quantity, unit_price, order_status, source_file, batch_id, updated_at)
    SELECT order_id, customer_id, order_ts, region, product_category,
           quantity, unit_price, order_status, source_file, batch_id,
           clock_timestamp()
    FROM portfolio.stage_orders
    WHERE batch_id = p_batch_id
    ON CONFLICT (order_id) DO UPDATE SET
        customer_id = EXCLUDED.customer_id,
        order_ts = EXCLUDED.order_ts,
        region = EXCLUDED.region,
        product_category = EXCLUDED.product_category,
        quantity = EXCLUDED.quantity,
        unit_price = EXCLUDED.unit_price,
        order_status = EXCLUDED.order_status,
        source_file = EXCLUDED.source_file,
        batch_id = EXCLUDED.batch_id,
        updated_at = clock_timestamp()
    WHERE (target.customer_id, target.order_ts, target.region,
           target.product_category, target.quantity, target.unit_price,
           target.order_status, target.source_file)
       IS DISTINCT FROM
          (EXCLUDED.customer_id, EXCLUDED.order_ts, EXCLUDED.region,
           EXCLUDED.product_category, EXCLUDED.quantity, EXCLUDED.unit_price,
           EXCLUDED.order_status, EXCLUDED.source_file);

    GET DIAGNOSTICS v_rows = ROW_COUNT;

    INSERT INTO portfolio.batch_audit (batch_id, merged_rows, merged_at)
    VALUES (p_batch_id, v_rows, clock_timestamp())
    ON CONFLICT (batch_id) DO UPDATE
       SET merged_rows = EXCLUDED.merged_rows,
           merged_at = EXCLUDED.merged_at;
END;
$$;

CREATE OR REPLACE PROCEDURE portfolio.sp_refresh_daily_sales(
    p_start_date DATE,
    p_end_date DATE
)
LANGUAGE plpgsql
AS $$
BEGIN
    IF p_start_date IS NULL OR p_end_date IS NULL OR p_start_date > p_end_date THEN
        RAISE EXCEPTION 'A valid inclusive date range is required';
    END IF;

    DELETE FROM portfolio.daily_sales
    WHERE business_date BETWEEN p_start_date AND p_end_date;

    INSERT INTO portfolio.daily_sales
        (business_date, region, product_category, order_status,
         order_count, units_sold, gross_revenue, refreshed_at)
    SELECT order_ts::DATE,
           region,
           product_category,
           order_status,
           COUNT(*),
           SUM(quantity),
           SUM(quantity * unit_price),
           clock_timestamp()
    FROM portfolio.raw_orders
    WHERE order_ts::DATE BETWEEN p_start_date AND p_end_date
    GROUP BY order_ts::DATE, region, product_category, order_status;
END;
$$;
