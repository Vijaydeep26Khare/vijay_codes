# Data Engineering Portfolio

A runnable sample project exploring a retail-orders batch pipeline with Python,
PostgreSQL, and PySpark. It demonstrates implementation choices and trade-offs
using synthetic data; it is not a claim of production deployment or employer
experience.

## Project overview

There are two related, independently runnable paths over a shared CSV schema:

```text
Relational path: CSV -> Python validation -> PostgreSQL staging
                 -> quality checks -> idempotent upsert -> daily sales mart

Spark path:      CSV -> Spark parsing and validation -> deduplication
                 -> cleaned orders + daily sales in Parquet
                 -> rejected rows in Parquet
```

The paths are examples, not a connected production orchestration. The Spark
jobs read the CSV directly; they do not currently read from PostgreSQL.

Both use `order_id`, `customer_id`, `order_ts`, `region`, `product_category`,
`quantity`, `unit_price`, and `order_status`. `gross_revenue` means booked
quantity times unit price. It does not subtract refunds or account for taxes,
discounts, or currency conversion. All included records are synthetic.

## Engineering decisions

- **Stage before merging:** the Python loader writes each file to
  `portfolio.stage_orders` with a batch ID. SQL procedures can validate and
  process a batch separately, making the staging boundary visible and
  repeatable.
- **Protect the target table:** `sp_merge_orders` checks for missing or invalid
  values and duplicate order IDs before the upsert. Invalid batches raise an
  error rather than silently entering `raw_orders`. Re-running an unchanged
  batch leaves unchanged target records alone.
- **Make quality observable:** `sp_check_batch_quality` records per-batch
  check results in `portfolio.quality_results`. The merge procedure independently
  enforces its required checks, so callers cannot merge a bad batch just by
  skipping the report procedure.
- **Keep aggregates reproducible:** `sp_refresh_daily_sales` replaces a
  requested inclusive date range from `raw_orders`, making that range safe to
  rebuild after source corrections.
- **Make Spark outputs inspectable:** the Spark transform separates valid and
  rejected records, chooses a deterministic ordering for duplicate order IDs,
  then writes typed Parquet datasets for clean orders and daily sales.
- **Validate at the edges:** the CSV validator uses only the Python standard
  library; the PostgreSQL loader runs it before connecting and inserting.

## Repository map

| Path | Purpose |
| --- | --- |
| `sql/01_schema.sql` | Staging, raw, audit, quality, and mart tables |
| `sql/02_procedures.sql` | Batch-quality, guarded upsert, and aggregate refresh procedures |
| `sql/03_demo.sql` | Repeatable SQL-only sample batch |
| `python/generate_sample_data.py` | Deterministic synthetic CSV generator |
| `python/validate_orders.py` | CSV schema and row validation |
| `python/load_postgres.py` | Validated CSV load into PostgreSQL staging |
| `spark/transform_orders.py` | PySpark validation, deduplication, and Parquet outputs |
| `spark/data_quality_report.py` | Spark-based quality metrics and pass/fail report |
| `data/sample_orders.csv` | Small shared sample input |
| `tests/` | Unit tests for CSV validation |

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
procedure or refresh the mart. Review the batch ID printed by the loader, then
run `CALL portfolio.sp_check_batch_quality('<batch-id>');` and
`CALL portfolio.sp_merge_orders('<batch-id>');` in PostgreSQL. Review the
results in `portfolio.quality_results` and `portfolio.batch_audit`, then run
`CALL portfolio.sp_refresh_daily_sales('2025-01-01', '2025-01-31');` with the
date range you want to rebuild. Use `sql/03_demo.sql` for a self-contained
SQL-only example.

## Run the Spark examples

Install PySpark from `requirements.txt` and use a compatible Java runtime:

```bash
spark-submit spark/transform_orders.py \
  --input data/sample_orders.csv --output output/retail
spark-submit spark/data_quality_report.py \
  --input data/sample_orders.csv --output output/quality.json
```

The transform writes cleaned, deduplicated Parquet orders and daily sales under
the output directory, and writes invalid input rows with rejection reasons to
`rejected/`. It uses overwrite mode for these output paths. The quality job
writes a JSON summary and exits non-zero when its checks fail. A duplicate ID
is treated as a quality failure in the report job; the transform itself keeps
one deterministic winner, ordered by timestamp and then by the remaining
fields.

## Skills demonstrated

Batch ingestion, schema and data-quality checks, idempotent upserts, SQL
aggregation, PySpark DataFrame transformations, Parquet output, command-line
interfaces, and lightweight automated tests.

## Retrospective roadmap

This is a present-day summary of what is implemented and what could be built
next—not a backdated work history. The repository and commit history retain
their actual dates.

| Phase | Status | Scope |
| --- | --- | --- |
| Reproducible portfolio baseline | Implemented | Shared sample schema, synthetic data, Python validation, SQL procedures, Spark batch jobs, and focused unit tests |
| Stronger automated verification | Planned | Add integration tests against PostgreSQL and Spark, including reruns, malformed batches, duplicates, and aggregate rebuilds |
| Production-style ingestion | Planned | Add configurable input manifests, structured logs, retry policy, and explicit batch lifecycle states |
| Scale and operations | Planned | Add partitioning strategy, incremental processing, orchestration, data freshness metrics, and deployment/runbook documentation |

The planned items are ideas for future iterations, not completed features.
