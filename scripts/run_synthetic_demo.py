"""Run existing payment pipeline on a disposable synthetic workbook."""

from pathlib import Path
import ast
import csv
from contextlib import closing
import json
import hashlib
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import os

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
INPUT = Path("data/raw/pawchoice/pawchoice_payments.xlsx")


def run(root, script, *, check=True):
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, script],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=check,
    )


def create_lab(root):
    for name in ("src", "schema"):
        shutil.copytree(ROOT / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(ROOT / "run_pipeline.py", root)
    tree = ast.parse((root / "src/transform/clean_payments.py").read_text(encoding="utf-8"))
    sheet = next(
        ast.literal_eval(k.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "read_excel"
        for k in node.keywords
        if k.arg == "sheet_name"
    )
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    ws.append(["SYNTHETIC FIXTURE ONLY"])
    ws.append(["unused1", "name", "budget", "date", "unused2", "round", "status"])
    statuses = {
        "PAID": "\u0e17\u0e33\u0e08\u0e48\u0e32\u0e22\u0e41\u0e25\u0e49\u0e27",
        "UNPAID": "\u0e22\u0e31\u0e07\u0e44\u0e21\u0e48\u0e17\u0e33\u0e08\u0e48\u0e32\u0e22",
    }
    with (ROOT / "tests/fixtures/payments.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for i, r in enumerate(rows, 1):
        ws.append(
            [
                i,
                r["influencer_name"] or None,
                float(r["budget"]),
                r["post_date"] or None,
                None,
                r["payment_round"],
                statuses.get(r["payment_status"], r["payment_status"] or None),
            ]
        )
    path = root / INPUT
    path.parent.mkdir(parents=True)
    wb.save(path)
    return len(rows)


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def inspect(root, source_count):
    clean = records(root / "data/processed/payments_clean.csv")
    rejected = records(root / "data/staging/payments_rejected.csv")
    with closing(sqlite3.connect(root / "database/marketing_analytics.db")) as conn:
        count, total = conn.execute("SELECT COUNT(*), SUM(budget) FROM payments").fetchone()
        missing_date, missing_status = conn.execute(
            "SELECT SUM(post_date IS NULL), SUM(payment_status IS NULL) FROM payments"
        ).fetchone()
    summary = records(root / "reports/payment_summary.csv")
    dq = records(root / "reports/portfolio_outputs/sample_data_quality_summary.csv")[0]
    masked = records(root / "reports/portfolio_outputs/sample_masked_payment_records.csv")
    round_summary = records(root / "reports/portfolio_outputs/sample_payment_round_summary.csv")
    return dict(
        source_rows=source_count,
        clean_rows=len(clean),
        rejected_rows=len(rejected),
        duplicate_rejections=sum(x.get("rejection_reason") == "EXACT_DUPLICATE" for x in rejected),
        invalid_rejections=sum(
            x.get("rejection_reason") == "INVALID_NAME_OR_BUDGET" for x in rejected
        ),
        db_rows=count,
        db_budget=total,
        clean_budget=sum(float(r["budget"]) for r in clean),
        report_budget=sum(float(r["total_budget"]) for r in summary),
        paid_budget=sum(float(r["paid_budget"]) for r in round_summary),
        unpaid_budget=sum(float(r["unpaid_budget"]) for r in round_summary),
        unspecified_budget=sum(float(r["unspecified_status_budget"]) for r in round_summary),
        missing_post_dates=missing_date,
        missing_payment_status=missing_status,
        dq_missing_status=int(dq["missing_payment_status_records"]),
        masked_aliases=all(
            r["influencer_alias"].startswith("influencer_") and "influencer_name" not in r
            for r in masked
        )
        and not any("Synthetic " in str(r) for r in masked),
    )


def output_hashes(root):
    paths = [root / "database/marketing_analytics.db"]
    for folder in ("data/processed", "data/staging", "reports"):
        paths.extend(p for p in (root / folder).rglob("*") if p.is_file())
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths
    }


def execute(root, n):
    run(root, "run_pipeline.py")
    run(root, "src/export/export_portfolio_outputs.py")
    return inspect(root, n)


def verify(result):
    expected = dict(
        source_rows=6,
        clean_rows=3,
        rejected_rows=3,
        duplicate_rejections=1,
        invalid_rejections=2,
        db_rows=3,
        db_budget=1750,
        clean_budget=1750,
        report_budget=1750,
        paid_budget=1000,
        unpaid_budget=500,
        unspecified_budget=250,
        missing_post_dates=1,
        missing_payment_status=1,
        dq_missing_status=1,
        masked_aliases=True,
    )
    if result != expected:
        raise AssertionError(f"Unexpected result: {result!r}")
    assert result["source_rows"] == result["clean_rows"] + result["rejected_rows"]
    assert (
        result["db_budget"]
        == result["paid_budget"] + result["unpaid_budget"] + result["unspecified_budget"]
    )


def main():
    with tempfile.TemporaryDirectory(prefix="p04-synthetic-") as tmp:
        root = Path(tmp)
        n = create_lab(root)
        baseline = execute(root, n)
        verify(baseline)
        before_failure = output_hashes(root)
        source = root / INPUT
        held = source.with_suffix(".held")
        source.rename(held)
        try:
            failure = run(root, "run_pipeline.py", check=False)
            assert failure.returncode != 0 and "FileNotFoundError" in failure.stderr
            assert inspect(root, n) == baseline
            assert output_hashes(root) == before_failure
        finally:
            held.rename(source)
        recovery = execute(root, n)
        verify(recovery)
        assert recovery == baseline
        print(
            json.dumps(
                {
                    "mode": "SYNTHETIC_ONLY",
                    "baseline": baseline,
                    "missing_source_exit": failure.returncode,
                    "missing_source_error": "FileNotFoundError",
                    "last_good_outputs_unchanged": True,
                    "recovery_matches_baseline": True,
                    "load_strategy": "FULL_REFRESH_NOT_INCREMENTAL",
                    "status": "PASS",
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
