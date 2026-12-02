# P04 incremental ledger reliability — 2026-12-02

## Scope
AI-assisted development and local execution at the repository owner's request. Starting commit b6ee0ee68dd918708b1cb76b9f9710b78b98012f. Isolated tracked-only archive, Python 3.12.10, pandas 3.1.2, openpyxl 3.1.5. Synthetic IDs and amounts only; no company data or credentials. The existing Excel/Full Refresh pipeline remains separate and unchanged. New ledger is a reference implementation, not a production financial ledger.

## Implementation and evidence
- Stable payment ID + source revision; identical or older revisions skipped, conflicting same revision blocked, new revision upserted. Decimal validation then integer satang storage; not floating-point money.
- Persistent SQLite runs, ledger, events and outbox tables; actor label (not authenticated identity), UTC timestamps, source name/SHA, counts, error and recovery link. Successful row changes, events and completion update share a transaction. Controlled exception after write rolls back row changes and event history; FAILED run and pending alert recorded separately.
- Actual synthetic run: 1 insert, replay 1 skip, injected failure after write, rollback snapshot 1 row / 1001 satang; linked recovery 1 insert and 1 update; final 2 rows / 1205 satang.
- Regression: 14 passed in 8.085s, including previous 8 and 6 ledger tests. Missing source, invalid precision, duplicate key, conflicting revision and wrong schema tested.
- Alert delivery: separate automated test uses a failing adapter then actual loopback HTTP server, confirming PENDING/1 attempt -> DELIVERED/2 attempts and one received request. Demo JSON intentionally shows PENDING; it is not the delivery-test run.
- Configurable HTTPS webhook adapter exists; no external endpoint configured or contacted. No production scheduler.
- [Actual JSON](2026-12-02/ledger-verification.json), [test log](2026-12-02/ledger-tests.txt), [browser log-view capture](2026-12-02/ledger-log-view.png). Capture is actual local output rendered for readability, not a direct terminal image.

## Reproduce
From repository root: python scripts/run_ledger_demo.py; python -m unittest discover -s tests -v. Original archive and full logs preserved privately.

## Interview
HR: business objective, personal contribution and AI assistance. DE: stable key/revision, transaction boundary, idempotent replay, recovery. DA/QA: fixed-point amounts, expected-vs-actual, invalid precision, fault injection. Ops: outbox, retry, correlation ID and delivery limitations.

## Remaining limits
No migration of historical/private Excel rows, validated stable business IDs, real external alert recipient, authenticated actor, immutable audit storage, concurrent worker claims, crash/kill recovery of orphan RUNNING runs, guaranteed exactly-once webhook delivery, or financial accounting/production signoff. Single-writer lab; source batch should remain immutable during ingestion. Delivery may repeat if a process dies after HTTP success before marking delivered; recipient should deduplicate alert ID. Old image history not rewritten. Independent candidate demonstration outstanding.
