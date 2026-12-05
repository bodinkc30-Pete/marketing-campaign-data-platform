import tempfile, unittest, sqlite3, json, threading
from pathlib import Path
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
from src.reliability.payment_ledger import ingest, deliver_pending, webhook_sender, connect

HEADER = "payment_id,revision,amount,status\n"


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = self.root / "ledger.db"

    def file(self, rows):
        p = self.root / "batch.csv"
        p.write_text(HEADER + rows, encoding="utf-8")
        return p

    def query(self, sql):
        with closing(connect(self.db)) as c:
            return c.execute(sql).fetchall()

    def seed(self):
        return ingest(self.db, self.file("P1,1,10.01,UNPAID\n"))

    def test_incremental_replay_and_fixed_point(self):
        p = self.file("P1,1,10.01,UNPAID\n")
        ingest(self.db, p)
        ingest(self.db, p)
        ingest(self.db, self.file("P1,2,10.02,PAID\nP2,1,2.03,UNKNOWN\n"))
        self.assertEqual(self.query("SELECT count(*),sum(amount_cents) FROM ledger"), [(2, 1205)])
        self.assertEqual(
            self.query("SELECT sum(inserted),sum(updated),sum(skipped) FROM runs"), [(2, 1, 1)]
        )

    def test_rollback_and_linked_recovery(self):
        self.seed()
        p = self.file("P1,2,10.02,PAID\nP2,1,2.03,UNKNOWN\n")
        failed = ingest(self.db, p, inject_failure=True)
        self.assertEqual(self.query("SELECT revision,amount_cents FROM ledger"), [(1, 1001)])
        self.assertEqual(
            self.query(
                "SELECT count(*) FROM events WHERE run_id IN (SELECT run_id FROM runs WHERE status='FAILED')"
            ),
            [(0,)],
        )
        ingest(self.db, p, recovery_of=failed)
        self.assertEqual(
            self.query("SELECT status,recovery_of FROM runs WHERE recovery_of IS NOT NULL"),
            [("SUCCESS", failed)],
        )

    def test_missing_source(self):
        ingest(self.db, self.root / "missing.csv")
        self.assertEqual(
            self.query("SELECT status,error FROM runs"), [("FAILED", "FileNotFoundError")]
        )

    def test_bad_money_and_revision_conflict(self):
        self.seed()
        ingest(self.db, self.file("P1,1,10.02,PAID\n"))
        ingest(self.db, self.file("P2,1,1.001,PAID\n"))
        self.assertEqual(
            self.query("SELECT error FROM runs WHERE status='FAILED' ORDER BY started_at"),
            [("REVISION_CONFLICT",), ("INVALID_AMOUNT",)],
        )
        self.assertEqual(self.query("SELECT count(*),sum(amount_cents) FROM ledger"), [(1, 1001)])

    def test_outbox_retry_and_http_delivery(self):
        ingest(self.db, self.root / "missing.csv")

        def fail(payload):
            raise OSError("offline")

        deliver_pending(self.db, fail)
        self.assertEqual(self.query("SELECT state,attempts FROM outbox"), [("PENDING", 1)])
        received = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.end_headers()

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                deliver_pending(self.db, webhook_sender(f"http://127.0.0.1:{server.server_port}/"))
            finally:
                server.shutdown()
                t.join()
        self.assertEqual(self.query("SELECT state,attempts FROM outbox"), [("DELIVERED", 2)])
        self.assertEqual(len(received), 1)

    def test_schema_and_duplicate_key(self):
        p = self.root / "bad.csv"
        p.write_text("bad\n1\n")
        ingest(self.db, p)
        ingest(self.db, self.file("P1,1,1,PAID\nP1,2,2,PAID\n"))
        self.assertEqual(self.query("SELECT count(*) FROM runs WHERE status='FAILED'"), [(2,)])
        self.assertEqual(self.query("SELECT count(*) FROM ledger"), [(0,)])
