-- Run after 01_schema.sql and 02_procedures.sql in PostgreSQL.
BEGIN;

DELETE FROM portfolio.stage_orders
WHERE batch_id = '11111111-1111-4111-8111-111111111111';

INSERT INTO portfolio.stage_orders
    (batch_id, source_file, order_id, customer_id, order_ts, region,
     product_category, quantity, unit_price, order_status)
VALUES
    ('11111111-1111-4111-8111-111111111111', 'sample_orders.csv',
     'O-1001', 'C-201', '2021-01-03T09:15:00Z', 'West', 'Electronics', 1, 899.99, 'shipped'),
    ('11111111-1111-4111-8111-111111111111', 'sample_orders.csv',
     'O-1002', 'C-202', '2021-01-03T10:30:00Z', 'East', 'Books', 2, 24.50, 'paid'),
    ('11111111-1111-4111-8111-111111111111', 'sample_orders.csv',
     'O-1003', 'C-203', '2021-01-04T14:05:00Z', 'Central', 'Home', 1, 129.00, 'shipped'),
    ('11111111-1111-4111-8111-111111111111', 'sample_orders.csv',
     'O-1004', 'C-201', '2021-01-05T08:45:00Z', 'West', 'Books', 3, 18.75, 'cancelled');

CALL portfolio.sp_check_batch_quality('11111111-1111-4111-8111-111111111111');
SELECT * FROM portfolio.quality_results
WHERE batch_id = '11111111-1111-4111-8111-111111111111'
ORDER BY check_name;

CALL portfolio.sp_merge_orders('11111111-1111-4111-8111-111111111111');
CALL portfolio.sp_refresh_daily_sales('2021-01-01', '2021-01-31');

SELECT * FROM portfolio.daily_sales
ORDER BY business_date, region, product_category;

COMMIT;
