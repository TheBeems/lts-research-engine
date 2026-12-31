"""Offline retention of unresolved submissions."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from tools.studies.receipts import inspect, SCHEMA, ZERO
from lts_research.config import ConfigError
from lts_research.ledger import canonical, digest


class Receipts(TestCase):
    def test_pending_stays_private_and_cannot_be_replayed(self):
        """LTS risk: an unclear receipt becomes a second submission."""
        file = Path(self.enterContext(TemporaryDirectory()))/"attempt.sqlite"
        raw = canonical(dict(attemptId="demo", revision=1, previous=ZERO, operation="observe_pr_unknown",
                             arguments=dict(private="never export"), stateHash="a"*64, payloadHash=None))
        with closing(sqlite3.connect(file)) as db, db:
            for sql in SCHEMA.values():
                db.execute(sql)
            db.execute("INSERT INTO events VALUES(1,'demo',?,?,?)", (ZERO, digest(raw), raw))
            db.execute("INSERT INTO head VALUES(1,'demo',1,?,?)", (digest(raw), "a"*64))
        before = file.read_bytes()
        result = inspect(file)
        self.assertEqual(result, inspect(file))
        self.assertFalse(result["authority"])
        self.assertNotIn("never export", str(result))
        self.assertEqual(file.read_bytes(), before)
        with closing(sqlite3.connect(file)) as db, db:
            db.execute("UPDATE events SET attempt_id='other'")
        with self.assertRaises(ConfigError):
            inspect(file)
