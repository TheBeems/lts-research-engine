"""Check the offline workflow in separate CLI processes with disposable settings."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


class Workflow(unittest.TestCase):
    def test_fresh_resume_isolated_review_and_historical_verdict(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = [sys.executable, "-B", "-m", "lts_research", "--config-dir", root/"settings"]

            def run(*command):
                return json.loads(subprocess.check_output([*args, *command]))

            file, db, archive = root/"data.json", root/"search.sqlite", root/"history"
            key = "catalogue/alpha"
            run("run", "select", "--profile", "deep-research", "--team", "balanced")
            src = run("snapshot", "sample", "--output", file)
            run("catalogue", "build", file, "--role", "scout", "--output", db)
            page = run("catalogue", "search", db, "demo", "--provider", "sqlite", "--role", "scout")
            self.assertIn(key, [row[0] for row in page["rows"]])
            row = run("target", "open", file, key, "--pin", src["sha256"])
            detail = run("catalogue", "detail", db, key, "--provider", "sqlite", "--role", "scout")
            self.assertEqual(row, detail["item"]["record"])
            run("vault", "init", archive)
            entry = run("vault", "record", archive, file, key, "examples/attempt.json", file,
                        "--assumptions", "positive n")
            resume = ("vault", "resume", archive, entry["attempt"], file, key, "--assumptions")
            self.assertEqual(run(*resume, "natural n")["status"], "revalidate")
            restored = run(*resume, "positive n")
            self.assertEqual(restored["first"], "prove contradiction from 0 < 0")
            self.assertEqual(restored["artifact"], entry["artifact"])
            review = ("research", "review", file, key, "--author", "author", "--reviewer", "independent")
            original = run(*review)
            self.assertEqual(set(original), {"id", "revision", "pin", "statement", "definitions", "source"})
            self.assertEqual(original["pin"], row["pin"])
            requirements, body, proposal = (root/name for name in ("criteria", "body", "proposal"))
            requirements.write_text("Exclude zero for strictly positive naturals.", encoding="utf-8")
            body.write_text("  exact Nat.ne_of_gt h", encoding="utf-8")
            draft = run("research", "draft", file, key, body)
            proposal.write_text(json.dumps(draft), encoding="utf-8")
            pending = run(*review, "--requirements", requirements, "--proposal", proposal)
            self.assertEqual(pending["digest"], draft["digest"])
            self.assertEqual(pending["independentReview"], "pending")
            # A separate historical scope provides evidence only for its own file.
            verdict = run("verification", "explain", "--replay", "examples/verdict.json", "--brief")
            self.assertEqual(verdict["provenance"], "offline-replay")
            self.assertEqual(verdict["scope"]["path"], "reductions/fixture.R1.lean")
            self.assertEqual(verdict["verdict"], "rejected")
            self.assertEqual(verdict["rootClosure"], "unconfirmed")
            self.assertNotIn("points", verdict["state"])
