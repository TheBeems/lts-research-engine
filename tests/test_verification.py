from io import BytesIO
import unittest
from zipfile import ZipFile

from lts_research.config import ConfigError, TEMPLATES, resolve_profile
from lts_research.github_evidence import GitHub
from lts_research.ledger import canonical, digest
from lts_research.verification import Outcomes, UPSTREAM
from lts_research.verification_bench import proof, SCOPE, ROLES, verify


class Replay(unittest.TestCase):
    def test_scoped_only(self):
        ledger = Outcomes(SCOPE, **ROLES)
        for k, v in (("path", "other"), ("repository", "fork"), ("head", "b"*40), ("pr", 9)):
            self.assertIsNone(ledger.observe(dict(proof(), scope=vars(SCOPE) | {k:v})))
        for src in ("ci_reader", "local-diagnostic", "reviewer", "github"):
            self.assertIsNone(ledger.observe(dict(proof(), source=src)))
        self.assertEqual(ledger.explain()["acceptedFiles"], 0)
        self.assertFalse(ledger.events)
        with self.assertRaises(ConfigError):
            Outcomes(SCOPE, "x", "x", "y")

    def test_failure_matrix(self):
        for event, expected in [
            (dict(proof(), status="queued"), "pending"),
            (dict(proof(), conclusion="skipped"), "skipped"),
            (dict(proof(), conclusion="runner_shutdown"), "infrastructure"),
            (dict(proof(), conclusion="cancelled"), "cancelled"),
            (proof(verdict="fault"), "checker_fault"),
            (proof(verdict="rejected"), "rejected"),
            (proof(verdict="rejected", message="timeout"), "timed_out"),
            (dict(proof(), files=[]), "unconfirmed"),
            (dict(proof(), files=[dict(file="other", verdict="accepted")]), "unconfirmed"),
            (dict(proof(), files=proof()["files"]*2), "conflict"),
            (dict(proof(), files=[dict(path="other", file=SCOPE.path, verdict="accepted")]), "conflict"),
            (dict(proof(), conclusion="failure"), "conflict")]:
            state = Outcomes(SCOPE)
            self.assertIsNone(state.observe(event))
            state.observe(dict(proof(), source="local-diagnostic"))
            self.assertEqual(state.explain()["verdict"], expected)
            self.assertEqual(state.explain()["acceptedFiles"], 0)

    def test_artifact_arrives_late(self):
        state = Outcomes(SCOPE)
        missing = dict(proof(), files=[])
        state.observe(missing)
        self.assertEqual(state.explain()["verdict"], "unconfirmed")
        state.observe(proof())
        state.observe(missing)
        self.assertEqual(state.explain()["verdict"], "accepted")

    def test_batch_and_separate_outcomes(self):
        state = Outcomes(SCOPE, **ROLES)
        batch = dict(proof(), batch=True, conclusion="failure",
                     files=proof()["files"] + [dict(file="other", verdict="rejected")])
        state.observe(batch)
        self.assertEqual(state.explain()["rootClosure"], "unconfirmed")
        self.assertEqual(state.explain()["acceptedFiles"], 1)
        for kind, source, value in (("independent", "reviewer", "checked"), ("merge","github","merged"),
                                    ("attribution","lts","credited"), ("points","lts",5)):
            event = dict(scope=vars(SCOPE), kind=kind, source=source, value=value,
                         sequence=2, evidence="fixture")
            state.observe(event)
            state.observe(event)
            state.observe(dict(event, sequence=1))
        self.assertEqual(len(state.events), 5)
        self.assertEqual(state.explain()["state"]["points"]["value"], 5)
        state.observe(proof(attempt=2, verdict="rejected"))
        state.observe(batch)
        self.assertEqual(state.explain()["acceptedFiles"], 0)
        state.observe(proof(attempt=2))
        self.assertEqual(state.explain()["verdict"], "conflict")
        state.observe(proof(attempt=3))
        self.assertEqual(state.explain()["acceptedFiles"], 1)
        self.assertEqual(verify()["duplicateCalls"], 0)


class Adapter(unittest.TestCase):
    def setUp(self):
        self.access = resolve_profile(TEMPLATES["profile"]["deep-research"])
        self.calls = []
        self.pr = dict(number=123, base=dict(sha="b"*40, repo=dict(full_name=UPSTREAM), ref="main"),
                       head=dict(sha=SCOPE.head), changed_files=1)
        self.run = dict(id=1, repository=dict(full_name=UPSTREAM), head_sha=SCOPE.head, run_attempt=1,
                        event="pull_request", workflow_id=430825582, path=".github/workflows/check-proof.yml",
                        display_title="check-proof #123", status="completed", conclusion="success",
                        run_started_at="2026-01-01", updated_at="2026-01-03")
        buf = BytesIO()
        with ZipFile(buf, "w") as archive:
            archive.writestr("pr.txt", "123\n")
            archive.writestr("verdict.json", canonical(proof()["files"][0]))
        self.raw = buf.getvalue()
        self.info = dict(name="verdict", id=2, expired=False, workflow_run=dict(id=1, head_sha=SCOPE.head),
                         created_at="2026-01-02", size_in_bytes=len(self.raw), digest="sha256:"+digest(self.raw))

    def get(self, path):
        self.calls.append(path)
        if path == "actions/artifacts/2/zip":
            return self.raw
        return canonical({"pulls/123":self.pr, "pulls/123/files":[dict(filename=SCOPE.path, status="added")],
                          "actions/runs/1":self.run,
                          "actions/runs/1/artifacts?name=verdict":dict(total_count=1, artifacts=[self.info])}[path])

    def test_poll_and_head_cache(self):
        adapter = GitHub(self.access, SCOPE, 1, 1, self.get)
        event, delay = adapter.poll()
        self.assertEqual(delay, 15)
        self.assertEqual(event["files"], proof()["files"])
        self.assertEqual(adapter.poll()[1], 30)
        self.assertEqual(self.calls.count("pulls/123/files"), 1)
        self.pr["head"]["sha"] = "b"*40
        with self.assertRaises(ConfigError):
            adapter.poll()

    def test_wrong_workflow_stale_or_tampered(self):
        for source, field, value in [(self.run, "workflow_id", 9), (self.run, "run_attempt", 2),
                                     (self.info, "digest", "bad"), (self.info, "expired", True),
                                     (self.info, "created_at", "2025-01-01")]:
            original = source[field]
            source[field] = value
            with self.assertRaises(ConfigError):
                GitHub(self.access, SCOPE, 1, 1, self.get).poll()
            source[field] = original

    def test_revocation_between_polls(self):
        adapter = GitHub(self.access, SCOPE, 1, 1, self.get)
        adapter.poll()
        count = len(self.calls)
        self.access["network"] = False
        with self.assertRaises(ConfigError):
            adapter.poll()
        self.assertEqual(len(self.calls), count)

    def test_revocation_mid_poll(self):
        def read(path):
            result = self.get(path)
            self.access["roles"].clear()
            return result
        adapter = GitHub(lambda: self.access, SCOPE, 1, 1, read)
        with self.assertRaises(ConfigError):
            adapter.poll()
        self.assertEqual(self.calls, ["pulls/123"])

    def test_disabled_no_reads(self):
        for access in (dict(self.access, network=False), dict(self.access, roles={})):
            with self.assertRaises(ConfigError):
                GitHub(access, SCOPE, 1, 1, self.get)
        self.assertFalse(self.calls)
