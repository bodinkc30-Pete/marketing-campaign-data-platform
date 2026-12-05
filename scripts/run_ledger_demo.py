import json, sys, tempfile
from pathlib import Path
from contextlib import closing

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.reliability.payment_ledger import ingest, connect, deliver_pending

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    db = root / "lab.db"
    p = root / "payments.csv"

    def batch(rows):
        p.write_text("payment_id,revision,amount,status\n" + rows, encoding="utf-8")

    batch("P1,1,10.01,UNPAID\n")
    ingest(db, p)
    ingest(db, p)
    batch("P1,2,10.02,PAID\nP2,1,2.03,UNKNOWN\n")
    failed = ingest(db, p, inject_failure=True)
    with closing(connect(db)) as c:
        before = c.execute("SELECT count(*),sum(amount_cents) FROM ledger").fetchone()
    assert before == (1, 1001)
    recovery = ingest(db, p, recovery_of=failed)
    with closing(connect(db)) as c:
        c.row_factory = __import__("sqlite3").Row
        result = {
            "mode": "SYNTHETIC_LEDGER",
            "rollback_snapshot": before,
            "failed_run": failed,
            "recovery_run": recovery,
            "runs": [
                dict(r)
                for r in c.execute(
                    "SELECT run_id,started_at,finished_at,status,recovery_of,inserted,updated,skipped,error FROM runs ORDER BY started_at"
                )
            ],
            "final": [
                dict(r)
                for r in c.execute(
                    "SELECT status,count(*) AS rows,sum(amount_cents) AS amount_cents FROM ledger GROUP BY status"
                )
            ],
            "outbox": [dict(r) for r in c.execute("SELECT run_id,state FROM outbox")],
        }
    assert sum(r["amount_cents"] for r in result["final"]) == 1205
    assert result["runs"][-1]["status"] == "SUCCESS"
    print(json.dumps(result, indent=2))
