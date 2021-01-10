import csv
import tempfile
import unittest
from pathlib import Path

from python.validate_orders import validate_file


class ValidateOrdersTests(unittest.TestCase):
    def test_accepts_sample_dataset(self):
        path = Path(__file__).parents[1] / "data" / "sample_orders.csv"
        row_count, issues = validate_file(path)
        self.assertEqual(row_count, 6)
        self.assertEqual(issues, [])

    def test_reports_invalid_values_and_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "orders.csv"
            fields = [
                "order_id", "customer_id", "order_ts", "region",
                "product_category", "quantity", "unit_price", "order_status",
            ]
            row = {
                "order_id": "O-1", "customer_id": "C-1",
                "order_ts": "not-a-date", "region": "West",
                "product_category": "Books", "quantity": "0",
                "unit_price": "NaN", "order_status": "unknown",
            }
            with path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=fields)
                writer.writeheader()
                writer.writerow(row)
                writer.writerow(row)

            row_count, issues = validate_file(path)
            self.assertEqual(row_count, 2)
            self.assertTrue(any("order_ts" in issue for issue in issues))
            self.assertTrue(any("quantity" in issue for issue in issues))
            self.assertTrue(any("unit_price" in issue for issue in issues))
            self.assertTrue(any("order_status" in issue for issue in issues))
            self.assertTrue(any("duplicate order_id" in issue for issue in issues))

    def test_reports_missing_columns(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "orders.csv"
            path.write_text("order_id,customer_id\nO-1,C-1\n", encoding="utf-8")
            row_count, issues = validate_file(path)
            self.assertEqual(row_count, 0)
            self.assertEqual(len(issues), 1)
            self.assertIn("missing required columns", issues[0])


if __name__ == "__main__":
    unittest.main()
