# P04 evidence review and reproducibility — 2026-12-02

## Scope and provenance
AI-assisted development and execution at the repository owner's request on 2 December 2026 (Bangkok). Starting commit f5acff4486c4a8fb2b01229b9ce395f9c608583b. Changes developed in a tracked-only archive and tested in an isolated virtual environment (Python 3.12.10, pandas 3.1.2, openpyxl 3.1.5). No private workbook, original database or employer records used. The new PNG is a browser capture of actual local JSON and unittest summary, not a direct terminal/SQL-client capture. Original logs and baseline archive are retained privately.

## Historical evidence (not a new run)
The three prior PNGs were visually inspected. DQ screenshot shows 268 rows and 97 missing post dates. Pipeline screenshot records 268 loaded and 515 rejected rows under the earlier logic; aggregate financial figures are historical, not synthetic. Existing DQ snapshot also records 35 missing payment statuses. The IDE screenshot contains a local user path and is withdrawn from current main; historical Git versions may still be accessible. Historical masked CSVs and aggregate reports were not overwritten.

## Change and verification
- Added a six-row synthetic fixture and an isolated workbook generator matching the existing sheet contract. No private workbook required.
- Found by code inspection that exact duplicate rows were removed silently by drop_duplicates. Changed cleaner to retain the removed rows in rejection output with EXACT_DUPLICATE; invalid name/budget rows receive INVALID_NAME_OR_BUDGET. This is exact-row duplicate handling, not proof of duplicate business payment IDs. Repeated legitimate payments may require a stable transaction key and review.
- First synthetic run exposed a fixture status-label mismatch with existing Thai SQL literals and an unclosed SQLite connection in the demo inspector on Windows. Corrected fixture status mapping and explicitly closed the inspector connection. The business SQL itself was not changed.
- Fresh demo: six input rows = three clean + three rejected (one exact duplicate, two invalid). Clean/SQLite/report total 1,750 THB; paid 1,000, unpaid 500, unspecified 250. One missing post date and one missing status retained and visible; masked export aliases verified.
- Fault injection: temporarily removed only the generated synthetic workbook. Pipeline failed with FileNotFoundError, exit 1. SHA-256 of existing DB and generated clean/staging/report files unchanged. Restored file; full refresh recovery matched baseline metrics. No durable run ID or generalized atomic recovery claim.
- Eight unittest scenarios passed in 6.501 seconds, exit 0: source reconciliation, duplicate quarantine, financial reconciliation, missing fields, masked export, missing-file recovery, invalid staging gate, expected contract.
- Added GitHub Actions workflow; local result is separate from hosted CI.

## Evidence register
- [Actual demo JSON](2026-12-02/verification.json)
- [Actual unittest summary](2026-12-02/test-summary.txt)
- [Screenshot of log viewer](2026-12-02/synthetic-reconciliation-recovery-log-view.png)
- [Reproduction harness](../../scripts/run_synthetic_demo.py)
- [Regression tests](../../tests/test_synthetic_pipeline.py)
- [Synthetic fixture](../../tests/fixtures/payments.csv)

## Reproduction
From repository root in a dedicated Python environment:
    python -m pip install -r requirements.txt
    python scripts/run_synthetic_demo.py
    python -m unittest discover -s tests -v
The harness copies only code/schema into a disposable directory and generates its own workbook. It does not run against the original project database or overwrite committed historical reports.

## Interview focus
HR: explain business purpose, actual contribution and synthetic scope.
DE: explain Excel ingestion, duplicate disposition, staging, full refresh and fail-fast behavior.
DA: explain why unknown payment status is visible and included in total reconciliation.
QA: explain expected vs actual, negative tests, hash verification and regression.
Governance: distinguish alias masking from anonymization; prevent private workbook publication.
Exercise: modify a synthetic fixture, predict effects, run tests, explain a rejected row and reconcile budget.

## Remaining gaps
Stable source/business payment IDs, detailed row-level lineage/rejection reasons, Run ID and persistent audit trail, atomic publication for downstream failures, external monitoring, incremental loads, comprehensive privacy review of historical masked outputs, direct SQL-client/terminal screenshots, larger-volume benchmarks, and independent candidate demonstration remain outstanding. Missing-source hash preservation does not prove recovery from every failure stage. SQLite REAL is not a financial ledger precision guarantee; production money should use fixed-point/decimal design.