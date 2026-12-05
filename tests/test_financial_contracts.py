"""Financial contracts for the separate synthetic payment ledger."""

from contextlib import closing

import pytest

from src.reliability.payment_ledger import connect, deliver_pending, ingest


def batch(tmp_path, rows):
    path = tmp_path / "batch.csv"
    path.write_text("payment_id,revision,amount,status\n" + rows, encoding="utf-8")
    return path


def query(db, sql, params=()):
    with closing(connect(db)) as conn:
        return conn.execute(sql, params).fetchall()


@pytest.mark.parametrize("amount", ["0", "-0.01", "1.001", "NaN", "Infinity", "10000000000"])
def test_invalid_money_rejected_without_ledger_mutation(tmp_path, amount):
    db = tmp_path / "ledger.db"
    ingest(db, batch(tmp_path, "P1,1,0.01,PAID\n"))
    failed = ingest(db, batch(tmp_path, f"P2,1,{amount},PAID\n"))
    assert query(db, "SELECT status,error FROM runs WHERE run_id=?", (failed,)) == [
        ("FAILED", "INVALID_AMOUNT")
    ]
    assert query(db, "SELECT payment_id,amount_cents FROM ledger") == [("P1", 1)]
    assert query(db, "SELECT count(*) FROM events WHERE run_id=?", (failed,)) == [(0,)]
    assert query(db, "SELECT state FROM outbox WHERE run_id=?", (failed,)) == [("PENDING",)]


def test_exact_minor_units_and_upper_bound(tmp_path):
    db = tmp_path / "ledger.db"
    ingest(db, batch(tmp_path, "P1,1,0.10,PAID\nP2,1,0.20,PAID\nP3,1,9999999999,UNKNOWN\n"))
    assert query(db, "SELECT sum(amount_cents),typeof(sum(amount_cents)) FROM ledger") == [
        (999999999930, "integer")
    ]
    assert query(db, "SELECT sum(amount_cents) FROM ledger WHERE status='PAID'") == [(30,)]
    assert query(db, "PRAGMA integrity_check") == [("ok",)]
    assert query(db, "PRAGMA foreign_key_check") == []


def test_stale_revision_does_not_overwrite_current_payment(tmp_path):
    db = tmp_path / "ledger.db"
    first = ingest(db, batch(tmp_path, "P1,3,10.03,PAID\n"))
    stale = ingest(db, batch(tmp_path, "P1,2,10.02,UNPAID\n"))
    assert query(db, "SELECT revision,amount_cents,status,run_id FROM ledger") == [
        (3, 1003, "PAID", first)
    ]
    assert query(
        db, "SELECT status,inserted,updated,skipped FROM runs WHERE run_id=?", (stale,)
    ) == [("SUCCESS", 0, 0, 1)]


def test_late_revision_conflict_rolls_back_entire_batch_and_recovers(tmp_path):
    db = tmp_path / "ledger.db"
    ingest(db, batch(tmp_path, "P1,1,10.01,UNPAID\n"))
    failed = ingest(db, batch(tmp_path, "P2,1,2.03,UNKNOWN\nP1,1,10.02,PAID\n"))
    assert query(db, "SELECT payment_id,revision,amount_cents FROM ledger") == [("P1", 1, 1001)]
    assert query(db, "SELECT count(*) FROM events WHERE run_id=?", (failed,)) == [(0,)]
    assert query(db, "SELECT status,error FROM runs WHERE run_id=?", (failed,)) == [
        ("FAILED", "REVISION_CONFLICT")
    ]
    recovered = ingest(
        db, batch(tmp_path, "P2,1,2.03,UNKNOWN\nP1,2,10.02,PAID\n"), recovery_of=failed
    )
    assert query(db, "SELECT count(*),sum(amount_cents) FROM ledger") == [(2, 1205)]
    assert query(db, "SELECT status,recovery_of FROM runs WHERE run_id=?", (recovered,)) == [
        ("SUCCESS", failed)
    ]


def test_alert_retry_keeps_same_id_and_stops_after_delivery(tmp_path):
    db = tmp_path / "ledger.db"
    failed = ingest(db, tmp_path / "missing.csv")
    attempted = []

    def offline(payload):
        attempted.append(payload)
        raise OSError("offline")

    deliver_pending(db, offline)
    deliver_pending(db, attempted.append)
    deliver_pending(db, attempted.append)
    assert len(attempted) == 2 and attempted[0] == attempted[1]
    assert attempted[0]["run_id"] == failed
    assert query(db, "SELECT state,attempts FROM outbox") == [("DELIVERED", 2)]
