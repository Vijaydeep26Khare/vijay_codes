#!/usr/bin/env python3
"""Validate, deduplicate, and aggregate retail orders with PySpark."""

import argparse

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F

STATUSES = ("paid", "shipped", "cancelled", "refunded")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Input orders CSV")
    parser.add_argument("--output", required=True, help="Output directory")
    args = parser.parse_args()

    spark = SparkSession.builder.appName("retail-orders-batch").getOrCreate()
    try:
        source = (
            spark.read.option("header", True)
            .option("mode", "PERMISSIVE")
            .csv(args.input)
        )
        typed = (
            source.withColumn("order_ts", F.to_timestamp("order_ts"))
            .withColumn("quantity", F.col("quantity").cast("int"))
            .withColumn("unit_price", F.col("unit_price").cast("decimal(12,2)"))
        )
        invalid_reason = F.concat_ws(
            "|",
            F.when(F.col("order_id").isNull() | (F.trim("order_id") == ""), "missing_order_id"),
            F.when(F.col("customer_id").isNull() | (F.trim("customer_id") == ""), "missing_customer_id"),
            F.when(F.col("order_ts").isNull(), "invalid_order_ts"),
            F.when(F.col("region").isNull() | (F.trim("region") == ""), "missing_region"),
            F.when(F.col("product_category").isNull() | (F.trim("product_category") == ""), "missing_category"),
            F.when(F.col("quantity").isNull() | (F.col("quantity") <= 0), "invalid_quantity"),
            F.when(F.col("unit_price").isNull() | (F.col("unit_price") <= 0), "invalid_unit_price"),
            F.when(~F.col("order_status").isin(*STATUSES), "invalid_order_status"),
        )
        checked = typed.withColumn("_rejection_reason", invalid_reason)
        rejected = checked.filter(F.col("_rejection_reason") != "")
        accepted = checked.filter(F.col("_rejection_reason") == "").drop("_rejection_reason")

        rank_window = Window.partitionBy("order_id").orderBy(
            F.col("order_ts").desc(),
            F.col("customer_id"),
            F.col("region"),
            F.col("product_category"),
            F.col("quantity"),
            F.col("unit_price"),
            F.col("order_status"),
        )
        clean_orders = (
            accepted.withColumn("_row_number", F.row_number().over(rank_window))
            .filter(F.col("_row_number") == 1)
            .drop("_row_number")
            .withColumn("order_date", F.to_date("order_ts"))
            .withColumn("gross_revenue", F.col("quantity") * F.col("unit_price"))
        )
        daily_sales = clean_orders.groupBy(
            "order_date", "region", "product_category", "order_status"
        ).agg(
            F.countDistinct("order_id").alias("order_count"),
            F.sum("quantity").alias("units_sold"),
            F.sum("gross_revenue").alias("gross_revenue"),
        )

        clean_orders.write.mode("overwrite").parquet(f"{args.output.rstrip('/')}/clean_orders")
        daily_sales.write.mode("overwrite").parquet(f"{args.output.rstrip('/')}/daily_sales")
        rejected.write.mode("overwrite").parquet(f"{args.output.rstrip('/')}/rejected")
        print(f"Pipeline outputs written under {args.output}")
    finally:
        spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
