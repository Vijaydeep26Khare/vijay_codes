#!/usr/bin/env python3
"""Load a validated orders CSV into the PostgreSQL portfolio staging table."""

import argparse
import csv
import os
import uuid
from pathlib import Path

import psycopg

from validate_orders import validate_file


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--batch-id", type=uuid.UUID, default=uuid.uuid4())
    parser.add_argument("--dsn", default=os.environ.get("DATABASE_URL"))
    args = parser.parse_args()
    if not args.dsn:
        parser.error("provide --dsn or set DATABASE_URL")

    row_count, issues = validate_file(args.csv_path)
    if issues:
        for issue in issues:
            print(f"ERROR: {issue}")
        return 1

    with args.csv_path.open(newline="", encoding="utf-8") as csv_file:
        rows = [
            (
                args.batch_id, args.csv_path.name, row["order_id"], row["customer_id"],
                row["order_ts"], row["region"], row["product_category"],
                int(row["quantity"]), row["unit_price"], row["order_status"],
            )
            for row in csv.DictReader(csv_file)
        ]

    insert_sql = """
        INSERT INTO portfolio.stage_orders
            (batch_id, source_file, order_id, customer_id, order_ts, region,
             product_category, quantity, unit_price, order_status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    with psycopg.connect(args.dsn) as connection:
        with connection.cursor() as cursor:
            cursor.executemany(insert_sql, rows)

    print(f"Loaded {row_count} row(s) into portfolio.stage_orders; batch_id={args.batch_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
