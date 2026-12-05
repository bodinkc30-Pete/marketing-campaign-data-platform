# P04 engineering upgrade — 5 December 2026

## Scope and verification
Baseline 212030162edf79983f6f4c2b03efb644b22f9dfb; isolated Git worktree, synthetic inputs only, AI-assisted execution. Existing Excel/Pandas/SQLite full-refresh pipeline and separate incremental Decimal/integer-satang reference ledger retained. No employer data, paid resources or database migration. No engine replacement.

| Check | Before | After |
|---|---:|---:|
| Lint E7/E9/F | 33 findings | PASS (two documented F401 file exceptions) |
| Original Python files | 12 | 12 AST-equivalent |
| Automated tests | 14 unittest | 24 pytest (14 original + 10 new) |
| Dependency management | unpinned requirements | uv.lock |
| Full-refresh source / clean / rejected rows | 6 / 3 / 3 | 6 / 3 / 3 |
| DB / clean / report budget | 1750 each | 1750 each |
| Paid / unpaid / unspecified | 1000 / 500 / 250 | same |
| Missing date / missing status | 1 / 1 | same |
| Missing-source recovery | PASS | PASS |
| Ledger rollback snapshot | 1 row / 1001 satang | same |
| Ledger final total | 2 rows / 1205 satang | same |
| Alert outbox retry | PASS | PASS |

Python 3.12.10, pandas 3.1.2, NumPy 2.5.5, openpyxl 3.1.5, pypdf 7.2.0. Existing requirements.txt retained, including unused pypdf. Format-only change preserves AST; two existing unused imports retained via per-file F401 exceptions rather than changing source. Future cleanup should remove the exceptions after review.

Single observed baseline demo wall time 9.304 s vs locked demo 10.267 s (includes uv launcher), not a controlled speed comparison. Ledger demo 0.143 vs 0.189 s. No RAM/CPU benchmark or claim of speedup. Original daily Excel transform uses numeric floating-point budget and is not certified for arbitrary fractional financial precision. Exact satang tests apply to the separate ledger only. Polars deferred: no demonstrated bottleneck for the workbook workload, and changing monetary semantics would be unjustified.

## Additional tests
Six invalid amount cases (zero, negative, >2 decimals, NaN, Infinity, above max), exact 0.10+0.20 and maximum amount, stale revision, late conflict rollback with linked recovery, stable alert ID/retry and no send after delivery. These are regression tests for existing behavior, not a new production ledger. Alert delivery remains at-least-once, not exactly-once under crash/concurrency. New tests use pytest; original CI job retains unittest discovery and now installs pytest to import new test module. Hosted CI is a separate check.

## Reproduce
```bash
uv sync --locked --python 3.12
uv run --locked ruff check src scripts tests run_pipeline.py
uv run --locked ruff format --check src scripts tests run_pipeline.py
uv run --locked pytest -q
uv run --locked python scripts/run_synthetic_demo.py
uv run --locked python scripts/run_ledger_demo.py
```

Run only disposable synthetic demos. Legacy requirements and runner retained; rollback via revert of the scoped upgrade commit. No private source data.

## Evidence
Browser screenshots of actual selected logs, not native terminal captures.

![Before](before-log-view.png)

![After](after-log-view.png)

[Baseline](baseline.json) | [Phase 1](phase1.json) | [24 tests](final-pytest.txt) | [Financial contract tests](financial-tests.txt) | [Ledger result](after-ledger.txt)

## SHA-256
- after-demo.txt: 29baf5b58e5b8ce24255fd68a2b66d1500e637085b4563d57a766da2e1a7a283
- after-format.txt: f4df356f54142a2e3c946c1edb9bd298eeb51c147d1b924fc3e1364102cb2c2d
- after-ledger.txt: d07061595b47fde160f4f9761990418a5c5f0c403068b3eb85694d688554b42e
- after-log-view.png: a6494bb0dd27e0e9acf0d1aec45bd35d48f56b9907e7cc074610a5019e241f96
- after-ruff.txt: a4443afdcfb6d7363adb285762515ccf7cf50473b1a05c20c1a50f6bed4d26b0
- baseline.json: 3c5561b7409551921953856c56a74d37a2d43ae521c0328e0bd8c8139db4d209
- before-format.txt: e3cb3ed0838bad4afce3c3352c2e8935124561a66511504456fbf8c973f903bb
- before-log-view.png: 2f878cf5c8dabcb640dfcbc362ebde6ff8314ddb225ab7d9f6fe54c3314b3f62
- before-ruff.txt: df5d881d8fd5bac4e656f37b7080024911b9b61f68ca0312fa40910a4843bf73
- before-unittest.txt: bfad53f926c835375cef39927759f479a13613481bd3994801962641ecd781de
- final-pytest.txt: 298fcc5e128dbeed7b46b08ec3a6b2d91a75c845df5adf5beeea038db8c5657a
- financial-tests.txt: b678fb571003c51f95a96ce464d95c83b29264cfb991cf814cc229ed8c73001a
- new-format-check.txt: 689ce80a1676de4e0ad2502483bf02ffa7a507b60a05443f2d580753716ea2e1
- new-lint.txt: a4443afdcfb6d7363adb285762515ccf7cf50473b1a05c20c1a50f6bed4d26b0
- phase1.json: 115024e375f56591112f411e08c705bb469a3991efc806f7385c6f93388ca15d
