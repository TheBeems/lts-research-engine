from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from lts_research import project
from lts_research.ledger import canonical
from lts_research.skills.subject_cycle import shadow
from tools.studies.subject_trials import evaluate
from lts_research.skills.subjects import execute
from lts_research.memory.subject_vault import FLAGS


def sample(i, policy):
    return dict(id=f"{policy}-{i}", target=f"{policy}-{i}", subject="math", route="step", method="proof",
                revision="v1", policy=policy, cohort="balanced", wallSeconds=30, agentSeconds=90,
                path="File.lean", round="r1", bucket="coverage", source="synthetic", subfield="geometry",
                verifier="lean", tags=["geometry"], related=[], result="test", **dict.fromkeys(FLAGS, False))


class Evaluation(TestCase):
    def test_replay_rollback_and_scope(self):
        spec = dict(baseline="a", candidate="b", cohort="balanced")
        rows = [sample(i, p) for p in ("a", "b") for i in range(20)]
        rows[-1]["verified"] = True
        self.assertEqual(evaluate(rows[:-1], spec)["changes"], {"math": 0})
        outcome = evaluate(rows, spec)
        self.assertEqual(outcome["changes"], {"math": 5})
        self.assertEqual(evaluate(rows[::-1], spec), outcome)
        self.assertEqual(len(outcome["comparisons"]), 3)
        rows[0]["progress"] = True
        self.assertEqual(evaluate(rows, spec)["changes"], outcome["rollback"])
        with self.assertRaises(ValueError):
            evaluate(rows + rows, spec)

    def test_advice_only(self):
        primary = dict(subject="physics", target="x", revision="v1", author="A", method="model",
                       team="pair", alternative="bound", prospect="low", transfer="none")
        alternative = dict(primary, author="B", method="symmetry", blind=True)
        result = shadow(primary, alternative)
        self.assertEqual(result["changed"], ["method"])
        self.assertIsNone(result["verdict"])
        for edit in (dict(blind=False), dict(author="A"), dict(author="a"), dict(target="y")):
            with self.assertRaises(ValueError):
                shadow(primary, dict(alternative, **edit))

    def test_private_round_trip(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "project"
            project.initialize(root, pilot=True)
            source = root / "obs.json"
            source.write_bytes(canonical(sample(1, "a")))
            def run(action, **kwargs):
                return execute(Namespace(project=root, action=action, **kwargs))
            run("record", input=source)
            self.assertEqual(run("report")["subjects"]["math"]["attempts"], 1)
            self.assertEqual(run("search", tag="geometry")[0]["id"], "a-1")
            self.assertFalse(run("search", tag="different"))
