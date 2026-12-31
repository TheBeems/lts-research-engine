"""Observable public literature contracts; no real network or research rounds."""
import base64
from hashlib import sha1
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from lts_research.skills import math_sources as math, strategy
from lts_research import onboarding
from lts_research.config import ConfigError
from lts_research.cli import parser

ACCESS = dict(network=True, providers={"github-evidence": "eligible"},
              roles={"lead": {"operations": {"verification.read": {"primary": "github-evidence"}}}})
FIRST, SECOND = "a"*40, "b"*40
PAPER = "preprints/Group-action(0)/results.pdf"
WITHDRAWN = "preprints/False-claim/paper.pdf"
CONTENTS = """# Mathematics manuscript collection

**001. Group actions.** A finite quotient argument. ([Lean](lean/docs/001.md))
&emsp;[Group action lemma](preprints/Group-action(0)/results.pdf) — secondary writeup

A graph orbit criterion.
</td>
**002. False claim.** Arithmetic.
&emsp;[False claim](preprints/False-claim/paper.pdf)

Failed integer factorization.
</td>
"""
HISTORY = "# History\n\n## December 25, 2026\n\n**New Results Added**\n\nGroup action lemma.\n"
FORMAL = "sources:\n    id: ../" + PAPER + "\nreview:\n  status: unchecked\n"
README = "# Readme\n\n| 001 | [Group action reasoning](reasoning_traces/graph.pdf) |\n"


class PublicFixture:
    def __init__(self, pin=FIRST, withdrawn=False, broken=None):
        self.pin, self.calls, self.broken = pin, [], broken
        self.data = dict(zip(math.FILES, (CONTENTS, HISTORY + (
            "\n## December 27, 2026\n\n**Withdrawals**\n\n- False claim\n"
            if withdrawn else ""), FORMAL, README)))

    def __call__(self, path):
        self.calls.append(path)
        if path == "git/ref/heads/main":
            return dict(ref="refs/heads/main", object=dict(type="commit", sha=self.pin))
        name, pin = path.removeprefix("contents/").split("?ref=")
        assert pin == self.pin and name in self.data
        raw = self.data[name].encode()
        blob = sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        if name == self.broken:
            blob = "c"*40
        return dict(type="file", path=name, size=len(raw), encoding="base64",
                    sha=blob, content=base64.b64encode(raw).decode())


class MathSources(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        (self.root/"workspace").mkdir()

    def test_tensor_claims_are_scoped_per_paper_and_snapshot(self):
        pin = "d8a83e95f2784780115951f4e26343f0de305676"
        path = "preprints/Arithmetic-tensor-geometry-December-11-2026/paper.pdf"
        source = PublicFixture(pin)
        source.data["CONTENTS.md"] = CONTENTS.replace(PAPER, path).replace("001", "382")
        source.data["lean/formalization.yaml"] = FORMAL.replace(PAPER, path)
        math.refresh(self.root, ACCESS, get=source, now=100)
        result = math.search(self.root, "action", now=101)
        claim = next(r for r in result["candidates"] if r["kind"] == "manuscript")
        scope = claim["formalScope"]
        self.assertTrue(claim["formalizationListed"])
        self.assertFalse(scope["formalizedHere"])
        self.assertEqual(scope["theorem"]["evidenceStatus"], "manuscript")
        self.assertEqual(scope["label"], "thm:geometric-cost")
        self.assertIn("α + β < 1", scope["theorem"]["hypotheses"])
        self.assertTrue(all(r["formalScope"] is None for r in
                            math.search(self.root, "action", now=100 + math.MAX_AGE)["candidates"]))
        row = dict(path="preprints/Simultaneous-adelic-comparison-and-arithmetic-tensor-geometry-December-14-2026/paper.pdf", family="385")
        family = dict(leanScope="lean/docs/385.md")
        self.assertEqual(math.theorem_scope(pin, row, family)["label"], "thm:A3")
        self.assertIsNone(math.theorem_scope(FIRST, row, family))
        self.assertIsNone(math.theorem_scope(pin, row, dict(leanScope="lean/docs/382.md")))
        math.refresh(self.root, ACCESS, get=PublicFixture(SECOND), now=102)
        old = math.search(self.root, "action", pin=pin, now=103)
        self.assertIsNone(old["removed"][0]["formalScope"])

    def test_explicit_fixed_revision_and_offline_local_search(self):
        self.assertEqual(math.status(self.root)["status"], "absent")
        source = PublicFixture()
        with self.assertRaises(ConfigError):
            math.refresh(self.root, dict(ACCESS, network=False), get=source, now=100)
        self.assertEqual(source.calls, [])
        result = math.refresh(self.root, ACCESS, get=source, now=100)
        self.assertEqual(source.calls, ["git/ref/heads/main"] +
                         [f"contents/{f}?ref={FIRST}" for f in math.FILES])
        self.assertEqual(result["papers"], 2)
        with patch.object(math, "public_get", side_effect=AssertionError("unexpected network")):
            matched = math.search(self.root, "group action quotient", now=101)
            hit = matched["candidates"][0]
            self.assertTrue(hit["formalizationListed"])
            self.assertFalse(hit["independentVerification"])
            self.assertIn(FIRST, hit["url"])
            self.assertIn("Group-action%280%29/results.pdf", hit["url"])
            self.assertEqual(hit["catalogueNote"], "secondary writeup")
            self.assertEqual(hit["match"], "all-terms")
            self.assertEqual(hit["matchedTerms"], ["action", "group", "quotient"])
            self.assertTrue(any(r["kind"] == "reasoning-summary" for r in matched["candidates"]))
            self.assertEqual(math.search(self.root, "irrelevant", now=101)["candidates"], [])
            self.assertEqual(math.status(self.root, now=100+math.MAX_AGE)["status"], "stale")
        check = PublicFixture()
        self.assertFalse(math.refresh(self.root, ACCESS, get=check, now=101, if_stale=True)["networkUsed"])
        self.assertEqual(check.calls, [])
        math.refresh(self.root, ACCESS, get=check, now=100+math.MAX_AGE)
        self.assertEqual(check.calls, ["git/ref/heads/main"])

    def test_new_revision_withdrawal_and_history_preserve_old_bytes(self):
        math.refresh(self.root, ACCESS, get=PublicFixture(), now=100)
        old = math.snapshot_path(self.root, FIRST).read_bytes()
        changed = math.refresh(self.root, ACCESS, get=PublicFixture(SECOND, withdrawn=True), now=200)
        self.assertTrue(changed["changes"]["historyChanged"])
        self.assertEqual(changed["withdrawals"], 1)
        self.assertEqual(math.snapshot_path(self.root, FIRST).read_bytes(), old)
        for pin in (None, FIRST):
            found = math.search(self.root, "false claim", pin=pin, now=201)
            self.assertFalse(found["candidates"])
            self.assertEqual(found["withdrawn"][0]["title"], "False claim")
            self.assertEqual(found["status"], "historical" if pin else "cached")

    def test_partial_refresh_corruption_and_redirected_path_fail_closed(self):
        math.refresh(self.root, ACCESS, get=PublicFixture(), now=100)
        with self.assertRaises(ConfigError):
            math.refresh(self.root, ACCESS, get=PublicFixture(SECOND, broken="history.md"), now=200)
        self.assertEqual(math.status(self.root, now=201)["revision"], FIRST)
        self.assertFalse(math.snapshot_path(self.root, SECOND).exists())
        with self.assertRaises(ConfigError):
            math.public_get("search/issues?q=private")
        with self.assertRaises(ConfigError):
            math.read_snapshot(self.root, "../private")
        file = math.snapshot_path(self.root, FIRST)
        file.write_bytes(file.read_bytes().replace(b"Group action lemma", b"Group action lie"))
        with self.assertRaises(ConfigError):
            math.search(self.root, "group")

    def test_explicit_refresh_repairs_missing_or_damaged_snapshot_from_verified_source(self):
        math.refresh(self.root, ACCESS, get=PublicFixture(), now=100)
        file = math.snapshot_path(self.root, FIRST)
        original = file.read_bytes()
        for damaged in (b"{", original.replace(b"Group action lemma", b"Group action lie"), None):
            if damaged is None:
                file.unlink()
            else:
                file.write_bytes(damaged)
            with self.assertRaises(ConfigError):
                math.search(self.root, "group")
            broken = PublicFixture(broken="history.md")
            with self.assertRaises(ConfigError):
                math.refresh(self.root, ACCESS, get=broken, now=200)
            self.assertEqual(file.read_bytes() if file.exists() else None, damaged)
            recovered = PublicFixture()
            result = math.refresh(self.root, ACCESS, get=recovered, now=201)
            self.assertEqual(recovered.calls, ["git/ref/heads/main"] +
                             [f"contents/{f}?ref={FIRST}" for f in math.FILES])
            self.assertTrue(result["networkUsed"])
            self.assertEqual(file.read_bytes(), original)
            self.assertIn(FIRST, math.search(self.root, "group")["candidates"][0]["url"])

    def test_refresh_respects_rate_limit_and_requires_retry_window(self):
        from lts_research.lts.github_backoff import RateLimited
        from time import time
        source = PublicFixture()
        def limited(path):
            raise RateLimited(time()+60)
        with self.assertRaises(RateLimited):
            math.refresh(self.root, ACCESS, get=limited)
        with self.assertRaises(ConfigError):
            math.refresh(self.root, ACCESS, get=source)
        self.assertEqual(source.calls, [])
        self.assertEqual(math.status(self.root)["status"], "absent")


class StrategySources(TestCase):
    def test_optional_source_evidence_stays_separate_from_method_ranking(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()/"project"
            onboarding.install(root, {})
            math.refresh(root, ACCESS, get=PublicFixture())
            base_args = ["--project", str(root), "strategy", "preview", "example", "--gap", "quotient"]
            plain = strategy.execute(parser().parse_args(base_args))
            annotated = strategy.execute(parser().parse_args(base_args + ["--source-query", "group action"]))
            self.assertEqual(plain, {k: v for k, v in annotated.items() if k != "sourceDiscovery"})
            self.assertNotIn("sourceDiscovery", plain)
            self.assertTrue(annotated["sourceDiscovery"]["reviewRequired"])
            self.assertFalse(annotated["sourceDiscovery"]["networkUsed"])
