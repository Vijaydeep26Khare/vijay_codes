#!/usr/bin/env python3
"""Profile an orders CSV with Spark and write a JSON quality summary."""

import argparse
import json
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Input orders CSV")
    parser.add_argument("--output", required=True, help="Destination JSON file")
    args = parser.parse_args()

    spark = SparkSession.builder.appName("retail-orders-quality").getOrCreate()
    try:
        orders = spark.read.option("header", True).csv(args.input)
        profile = orders.agg(
            F.count("*").alias("row_count"),
            F.sum(F.when(F.col("order_id").isNull() | (F.trim("order_id") == ""), 1).otherwise(0)).alias("missing_order_id"),
            F.sum(F.when(F.col("customer_id").isNull() | (F.trim("customer_id") == ""), 1).otherwise(0)).alias("missing_customer_id"),
            F.sum(F.when(F.col("order_ts").isNull() | (F.to_timestamp("order_ts").isNull()), 1).otherwise(0)).alias("invalid_order_ts"),
            F.sum(F.when(F.col("quantity").cast("int").isNull() | (F.col("quantity").cast("int") <= 0), 1).otherwise(0)).alias("invalid_quantity"),
            F.sum(F.when(F.col("unit_price").cast("decimal(12,2)").isNull() | (F.col("unit_price").cast("decimal(12,2)") <= 0), 1).otherwise(0)).alias("invalid_unit_price"),
            F.sum(F.when(~F.col("order_status").isin("paid", "shipped", "cancelled", "refunded"), 1).otherwise(0)).alias("invalid_order_status"),
        ).first().asDict()
        duplicate_ids = (
            orders.groupBy("order_id").count().filter(F.col("count") > 1).count()
        )
        profile["duplicate_order_ids"] = duplicate_ids
        profile = {key: int(value or 0) for key, value in profile.items()}
        checks = {
            key: value == 0
            for key, value in profile.items()
            if key != "row_count"
        }
        checks["non_empty_input"] = profile["row_count"] > 0
        report = {"passed": all(checks.values()), "checks": checks, "metrics": profile}

        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2))
        return 0 if report["passed"] else 1
    finally:
        spark.stop()


if __name__ == "__main__":
    raise SystemExit(main())
