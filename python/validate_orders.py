#!/usr/bin/env python3
"""Validate the shared retail orders CSV format without third-party packages."""

import argparse
import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

REQUIRED_FIELDS = {
    "order_id", "customer_id", "order_ts", "region", "product_category",
    "quantity", "unit_price", "order_status",
}
VALID_STATUSES = {"paid", "shipped", "cancelled", "refunded"}


def _validate_row(row: dict[str, str], line_number: int) -> list[str]:
    issues = []
    for field in ("order_id", "customer_id", "region", "product_category"):
        if not (row.get(field) or "").strip():
            issues.append(f"line {line_number}: {field} is required")

    try:
        timestamp = (row.get("order_ts") or "").strip()
        datetime.fromisoformat(timestamp[:-1] + "+00:00" if timestamp.endswith("Z") else timestamp)
    except ValueError:
        issues.append(f"line {line_number}: order_ts must be an ISO-8601 timestamp")

    try:
        if int(row.get("quantity", "")) <= 0:
            issues.append(f"line {line_number}: quantity must be greater than zero")
    except (ValueError, TypeError):
        issues.append(f"line {line_number}: quantity must be an integer")

    try:
        price = Decimal(row.get("unit_price", ""))
        if not price.is_finite() or price <= 0:
            issues.append(f"line {line_number}: unit_price must be a positive finite number")
    except (InvalidOperation, ValueError, TypeError):
        issues.append(f"line {line_number}: unit_price must be a positive finite number")

    if (row.get("order_status") or "").strip() not in VALID_STATUSES:
        issues.append(f"line {line_number}: order_status must be one of {sorted(VALID_STATUSES)}")
    return issues


def validate_file(path: Path) -> tuple[int, list[str]]:
    issues = []
    seen_order_ids = set()
    with path.open(newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        headers = set(reader.fieldnames or [])
        missing = sorted(REQUIRED_FIELDS - headers)
        if missing:
            return 0, [f"missing required columns: {', '.join(missing)}"]

        row_count = 0
        for line_number, row in enumerate(reader, start=2):
            row_count += 1
            issues.extend(_validate_row(row, line_number))
            order_id = (row.get("order_id") or "").strip()
            if order_id and order_id in seen_order_ids:
                issues.append(f"line {line_number}: duplicate order_id {order_id!r}")
            seen_order_ids.add(order_id)

    if row_count == 0:
        issues.append("input contains no data rows")
    return row_count, issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    args = parser.parse_args()
    row_count, issues = validate_file(args.csv_path)
    if issues:
        for issue in issues:
            print(f"ERROR: {issue}")
        print(f"Validation failed: {len(issues)} issue(s) across {row_count} row(s)")
        return 1
    print(f"Validation passed: {row_count} row(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
