import csv
from pathlib import Path
import tempfile
import unittest
from scripts.run_synthetic_demo import (
    create_lab,
    execute,
    inspect,
    run,
    verify,
    output_hashes,
    INPUT,
)


class SyntheticPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="p04-test-")
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.n = create_lab(cls.root)
        cls.result = execute(cls.root, cls.n)

    def test_source_row_reconciliation(self):
        self.assertEqual(
            self.result["source_rows"], self.result["clean_rows"] + self.result["rejected_rows"]
        )

    def test_duplicate_quarantine(self):
        self.assertEqual(self.result["duplicate_rejections"], 1)
        self.assertEqual(self.result["invalid_rejections"], 2)

    def test_financial_reconciliation(self):
        r = self.result
        self.assertEqual(r["db_budget"], 1750)
        self.assertEqual(r["db_budget"], r["clean_budget"])
        self.assertEqual(r["db_budget"], r["report_budget"])
        self.assertEqual(
            (r["paid_budget"], r["unpaid_budget"], r["unspecified_budget"]), (1000, 500, 250)
        )

    def test_missing_fields_remain_visible(self):
        self.assertEqual(self.result["missing_post_dates"], 1)
        self.assertEqual(self.result["missing_payment_status"], 1)
        self.assertEqual(self.result["dq_missing_status"], 1)

    def test_public_export_masks_names(self):
        self.assertTrue(self.result["masked_aliases"])

    def test_missing_source_and_recovery(self):
        before = output_hashes(self.root)
        source = self.root / INPUT
        held = source.with_suffix(".held")
        source.rename(held)
        try:
            result = run(self.root, "run_pipeline.py", check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("FileNotFoundError", result.stderr)
            self.assertEqual(inspect(self.root, self.n), self.result)
            self.assertEqual(output_hashes(self.root), before)
        finally:
            held.rename(source)
        self.assertEqual(execute(self.root, self.n), self.result)

    def test_invalid_staging_blocks_validation(self):
        path = self.root / "data/processed/payments_clean.csv"
        original = path.read_bytes()
        try:
            with path.open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            rows[0]["budget"] = "-1"
            with path.open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            failure = run(self.root, "src/validation/validate_payments.py", check=False)
            self.assertNotEqual(failure.returncode, 0)
            self.assertIn("Data quality validation failed", failure.stderr)
        finally:
            path.write_bytes(original)

    def test_expected_contract(self):
        verify(self.result)


if __name__ == "__main__":
    unittest.main()
