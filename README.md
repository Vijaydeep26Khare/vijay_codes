# Data Engineering Portfolio

An example retail orders pipeline demonstrating PostgreSQL stored procedures,
Python ingestion and validation, and PySpark batch processing. The repository
is a hands-on code sample, not a claim about a particular production system.

## Pipeline

```text
CSV orders -> Python validation/load -> PostgreSQL staging -> stored procedures
           -> PySpark validation/deduplication -> Parquet orders and daily sales
```

The scripts use the same order fields: `order_id`, `customer_id`, `order_ts`,
`region`, `product_category`, `quantity`, `unit_price`, and `order_status`.
`gross_revenue` is booked value (quantity x unit price); it does not subtract
refunds or account for taxes, discounts, or currency conversion.

## Repository layout

- `sql/01_schema.sql` creates staging, raw, audit, quality, and mart tables.
- `sql/02_procedures.sql` defines batch-quality, idempotent merge, and daily
  aggregate refresh procedures.
- `sql/03_demo.sql` loads a small repeatable example batch and calls the
  procedures.
- `python/` contains a deterministic sample-data generator, CSV validator,
  and PostgreSQL staging loader.
- `spark/` contains a PySpark batch transform and a data-quality report job.
- `data/sample_orders.csv` is the shared sample input.
- `tests/` contains standard-library unit tests for CSV validation.

## Run the Python examples

Python 3.10+ is recommended. From the repository root:

```bash
python python/generate_sample_data.py --output data/generated_orders.csv --rows 100
python python/validate_orders.py data/sample_orders.csv
python -m unittest discover -s tests -v
```

To load into PostgreSQL, first run `sql/01_schema.sql` and
`sql/02_procedures.sql` in a PostgreSQL database. Install
`psycopg[binary]` from `requirements.txt`, then:

```bash
export DATABASE_URL='postgresql://user:password@localhost:5432/database'
python python/load_postgres.py data/sample_orders.csv
```

The loader writes to `portfolio.stage_orders`; it does not run the merge
procedure. Review the batch ID printed by the loader, then run
`CALL portfolio.sp_check_batch_quality('<batch-id>');` and
`CALL portfolio.sp_merge_orders('<batch-id>');` in PostgreSQL. Use
`sql/03_demo.sql` for a self-contained SQL-only example.

## Run the Spark examples

Install PySpark from `requirements.txt` and use a compatible Java runtime:

```bash
spark-submit spark/transform_orders.py \
  --input data/sample_orders.csv --output output/retail
spark-submit spark/data_quality_report.py \
  --input data/sample_orders.csv --output output/quality.json
```

The transform writes cleaned, deduplicated Parquet orders and daily sales under
the output directory, and writes invalid input rows to `rejected/`. The quality
job writes a JSON summary and exits non-zero when its checks fail.

## Skills demonstrated

Batch ingestion, schema and data-quality checks, idempotent upserts, SQL
aggregation, PySpark DataFrame transformations, Parquet output, CLI design,
and lightweight automated tests.
