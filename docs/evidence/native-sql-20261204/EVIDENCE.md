# P04 — Fresh native SQL evidence, 4 December 2026

## Result and scope

Fresh isolated payment ledger exercise. After controlled INJECTED_AFTER_WRITE failure, rollback snapshot retained one row and 1001 integer minor units. Linked recovery inserted one and updated one, producing two rows totaling 1205. The same original payment revision was skipped on replay. The selected SQL client screenshots show the actual database snapshot and recovery. This is the incremental reference ledger, not the original full-refresh pipeline or real financial settlement.

Runtime: isolated local synthetic lab, Windows, Python SQLite CLI or actual PostgreSQL psql. Captured the dedicated native console window itself; no reconstructed log viewer. AI-assisted execution and collection at the repository owner's request; not an independently completed candidate test.

Source commit: 1fa4c33dafed2158aee67353bdfce7de5659b880. No raw company data, private database or secret keys published. No new paid cloud resource.

## Reproduce

Run python scripts/run_ledger_demo.py for the existing disposable ledger demonstration. To retain snapshots for SQL verification, use src.reliability.payment_ledger.ingest() on a new SQLite database: P1 revision 1 10.01 UNPAID; replay; submit P1 revision 2 10.02 PAID and P2 revision 1 2.03 UNKNOWN with inject_failure=True; save the rollback snapshot; call ingest with recovery_of=failed run ID; query ledger and runs. Never use business payments.

[Machine-readable run result](result.json)

## Actual SQL: failed transaction rolled back

![Actual SQL: failed transaction rolled back](rollback.png)

## Actual SQL: linked recovery and reconciled ledger

![Actual SQL: linked recovery and reconciled ledger](recovery.png)

## Integrity

| File | SHA-256 |
|---|---|
| rollback.png | a8100037b84ca9da91a5dba7a4a718ff934d4d543bf7d7144fd28228737ac806 |
| recovery.png | 2099b56dfd11200d50a0cd1a38b604616d95ea8fdd5480f22e230e732909d37c |
| result.json | 969858faf114e4892e0f5a85f1a3df0af5a5d4ca1f215e641701bcd86f229630 |
