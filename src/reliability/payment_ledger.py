"""Separate synthetic/reference ledger; never opens the legacy payment database."""

import csv
import hashlib
import json
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat()


SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(run_id TEXT PRIMARY KEY, actor TEXT NOT NULL, started_at TEXT NOT NULL,
 finished_at TEXT, status TEXT NOT NULL, source TEXT NOT NULL, source_sha TEXT, recovery_of TEXT REFERENCES runs(run_id),
 inserted INTEGER NOT NULL DEFAULT 0, updated INTEGER NOT NULL DEFAULT 0, skipped INTEGER NOT NULL DEFAULT 0, error TEXT);
CREATE TABLE IF NOT EXISTS ledger(payment_id TEXT PRIMARY KEY, revision INTEGER NOT NULL, amount_cents INTEGER NOT NULL CHECK(amount_cents>0),
 status TEXT NOT NULL CHECK(status IN ('PAID','UNPAID','UNKNOWN')), run_id TEXT NOT NULL REFERENCES runs(run_id));
CREATE TABLE IF NOT EXISTS events(run_id TEXT REFERENCES runs(run_id), payment_id TEXT NOT NULL, revision INTEGER NOT NULL,
 amount_cents INTEGER NOT NULL, status TEXT NOT NULL, action TEXT NOT NULL, PRIMARY KEY(run_id,payment_id));
CREATE TABLE IF NOT EXISTS outbox(alert_id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(run_id),
 state TEXT NOT NULL, created_at TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, delivered_at TEXT);
"""


def connect(db):
    c = sqlite3.connect(db)
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript(SCHEMA)
    return c


def parse(path):
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ["payment_id", "revision", "amount", "status"]:
            raise ValueError("SCHEMA_MISMATCH")
        rows = []
        seen = set()
        for r in reader:
            key = r["payment_id"]
            rev = int(r["revision"])
            try:
                amount = Decimal(r["amount"])
            except InvalidOperation:
                raise ValueError("INVALID_AMOUNT") from None
            if (
                not amount.is_finite()
                or amount <= 0
                or amount > Decimal("9999999999")
                or amount * 100 != (amount * 100).to_integral_value()
            ):
                raise ValueError("INVALID_AMOUNT")
            if (
                not key
                or key in seen
                or rev < 1
                or r["status"] not in ("PAID", "UNPAID", "UNKNOWN")
            ):
                raise ValueError("INVALID_KEY_REVISION_OR_STATUS")
            seen.add(key)
            rows.append((key, rev, int(amount * 100), r["status"]))
        if not rows:
            raise ValueError("EMPTY_BATCH")
        return rows


def ingest(db, source, *, actor="synthetic-lab", recovery_of=None, inject_failure=False):
    source = Path(source)
    run_id = str(uuid.uuid4())
    with closing(connect(db)) as c:
        if recovery_of and c.execute(
            "SELECT status FROM runs WHERE run_id=?", (recovery_of,)
        ).fetchone() != ("FAILED",):
            raise ValueError("INVALID_RECOVERY_LINK")
        c.execute(
            "INSERT INTO runs(run_id,actor,started_at,status,source,recovery_of) VALUES(?,?,?,?,?,?)",
            (run_id, actor, now(), "RUNNING", source.name, recovery_of),
        )
        c.commit()
        counts = dict(inserted=0, updated=0, skipped=0)
        digest = None
        try:
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            rows = parse(source)
            with c:
                for key, rev, cents, status in rows:
                    old = c.execute(
                        "SELECT revision,amount_cents,status FROM ledger WHERE payment_id=?", (key,)
                    ).fetchone()
                    if old and rev == old[0] and (cents, status) != old[1:]:
                        raise ValueError("REVISION_CONFLICT")
                    if old and rev <= old[0]:
                        action = "skipped"
                    else:
                        action = "updated" if old else "inserted"
                        c.execute(
                            "INSERT INTO ledger VALUES(?,?,?,?,?) ON CONFLICT(payment_id) DO UPDATE SET revision=excluded.revision,amount_cents=excluded.amount_cents,status=excluded.status,run_id=excluded.run_id",
                            (key, rev, cents, status, run_id),
                        )
                    counts[action] += 1
                    c.execute(
                        "INSERT INTO events VALUES(?,?,?,?,?,?)",
                        (run_id, key, rev, cents, status, action),
                    )
                    if inject_failure:
                        raise RuntimeError("INJECTED_AFTER_WRITE")
                c.execute(
                    "UPDATE runs SET status='SUCCESS',finished_at=?,source_sha=?,inserted=?,updated=?,skipped=? WHERE run_id=?",
                    (now(), digest, *counts.values(), run_id),
                )
            return run_id
        except Exception as exc:
            c.rollback()
            # Avoid logging arbitrary source contents or paths.
            error = (
                str(exc)
                if str(exc)
                in {
                    "SCHEMA_MISMATCH",
                    "INVALID_AMOUNT",
                    "INVALID_KEY_REVISION_OR_STATUS",
                    "EMPTY_BATCH",
                    "REVISION_CONFLICT",
                    "INJECTED_AFTER_WRITE",
                }
                else type(exc).__name__
            )
            with c:
                c.execute(
                    "UPDATE runs SET status='FAILED',finished_at=?,source_sha=?,error=? WHERE run_id=?",
                    (now(), digest, error, run_id),
                )
                c.execute(
                    "INSERT INTO outbox(alert_id,run_id,state,created_at) VALUES(?,?,?,?)",
                    (str(uuid.uuid4()), run_id, "PENDING", now()),
                )
            return run_id


def deliver_pending(db, send):
    """Inject a delivery adapter; retry pending alerts on next call; no secrets stored."""
    with closing(connect(db)) as c:
        for aid, rid in c.execute(
            "SELECT alert_id,run_id FROM outbox WHERE state='PENDING'"
        ).fetchall():
            with c:
                c.execute("UPDATE outbox SET attempts=attempts+1 WHERE alert_id=?", (aid,))
            try:
                send({"alert_id": aid, "run_id": rid, "event": "PIPELINE_FAILED"})
            except Exception:
                continue
            with c:
                c.execute(
                    "UPDATE outbox SET state='DELIVERED',delivered_at=? WHERE alert_id=?",
                    (now(), aid),
                )


def webhook_sender(url, token=None):
    from urllib.parse import urlsplit
    from urllib.request import Request, urlopen

    p = urlsplit(url)
    if p.scheme != "https" and not (
        p.scheme == "http" and p.hostname in ("127.0.0.1", "localhost")
    ):
        raise ValueError("HTTPS_REQUIRED")

    def send(payload):
        headers = {"Content-Type": "application/json", "Idempotency-Key": payload["alert_id"]}
        if token:
            headers["Authorization"] = "Bearer " + token
        with urlopen(
            Request(url, data=json.dumps(payload).encode(), headers=headers), timeout=5
        ) as response:
            if not 200 <= response.status < 300:
                raise RuntimeError("DELIVERY_FAILED")

    return send
