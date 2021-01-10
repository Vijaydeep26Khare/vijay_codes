#!/usr/bin/env python3
"""Generate deterministic synthetic retail orders for the portfolio examples."""

import argparse
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

FIELDS = [
    "order_id", "customer_id", "order_ts", "region",
    "product_category", "quantity", "unit_price", "order_status",
]
REGIONS = ("West", "East", "Central", "South")
CATEGORIES = ("Electronics", "Books", "Home")
STATUSES = ("paid", "shipped", "cancelled", "refunded")


def generate_orders(rows: int):
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    for index in range(rows):
        yield {
            "order_id": f"O-{index + 1:05d}",
            "customer_id": f"C-{(index % 250) + 1:04d}",
            "order_ts": (start + timedelta(minutes=37 * index)).isoformat().replace("+00:00", "Z"),
            "region": REGIONS[index % len(REGIONS)],
            "product_category": CATEGORIES[index % len(CATEGORIES)],
            "quantity": index % 5 + 1,
            "unit_price": str(Decimal("9.99") + Decimal(index % 120) * Decimal("1.25")),
            "order_status": STATUSES[index % len(STATUSES)],
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rows", type=int, default=100)
    args = parser.parse_args()
    if args.rows < 1:
        parser.error("--rows must be greater than zero")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(generate_orders(args.rows))
    print(f"Wrote {args.rows} synthetic orders to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
