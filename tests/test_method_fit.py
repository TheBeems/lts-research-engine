from unittest import TestCase

from lts_research.skills.methods import ROLES, select
from tools.skill_baseline import observe


def names(*tags, role="strategist", failed=()):
    return [p["name"] for p in select(list(tags), [role], failed=failed)[role]]


class MethodFit(TestCase):
    def test_panel_and_disambiguation(self):
        self.assertEqual(observe()["differences"], {})
        for tag in ("rank", "matrix-rank", "certificate"):
            self.assertFalse(any(select([tag], ROLES).values()))
        self.assertEqual(names("rank", "tensor-rank"), ["lts-arithmetic-tensor"])
        self.assertEqual(names("rank-drop"), ["lts-symmetry-analysis"])
        self.assertEqual(names("certificate", "certificate-review", role="lead"), ["lts-countercheck"])
        self.assertEqual(names("certificate-design"), ["lts-certificate-design"])
        self.assertFalse(names("certificate-design", "unbounded"))
        for role in ("lead", "strategist", "lean_formalizer"):
            self.assertEqual(names("compact-certificate", role=role), ["lts-certificate-design"])
            self.assertEqual(names("packed-recurrence", role=role), ["lts-certificate-design"])
            self.assertFalse(names("packed-recurrence", "unbounded", role=role))
        self.assertEqual(names("exact-obstruction-certificate"), ["lts-structural-obstruction"])
        self.assertEqual(names("checked-assembler", role="lean_formalizer"), ["lts-lean-formalization"])
        self.assertFalse(names("collatz-periodic", "syntax"))

    def test_specific_gap_beats_generic_label_and_respects_vetoes(self):
        wst, atg = "lts-witness-preservation", "lts-arithmetic-tensor"
        general = "lts-mathematical-research"
        for role in ("lead", "reducer", "strategist"):
            for gap in ("shared-witness", "witness-multiplicity"):
                self.assertEqual(names("missing-lemma", gap, role=role), [wst])
                self.assertEqual(names("missing-lemma", gap, role=role, failed=[wst]), [general])
            self.assertEqual(names("shared-index-bound", "missing-lemma", role=role), [atg])
            for veto in ("no-tensor-model", "incompatible-field"):
                self.assertEqual(names("shared-witness", "shared-index-bound", veto, role=role), [wst])
        self.assertEqual(names("lost information", "shared witness"), [wst])
        self.assertFalse(names("no shared witness"))
        self.assertFalse(names("counting", "greedy", "shared-index"))
        self.assertFalse(names("shared-witness", role="ci_reader"))
        self.assertEqual(names("witness-multiplicity", "estimate", role="lead").count(general), 1)

    def test_targeted_operator_and_rank_fit(self):
        from lts_research.skills.desk_skills import OPTIONAL
        op, rank, ret = ("lts-graded-operator-method", "lts-symbolic-rank-certificates",
                         "lts-witness-preservation")
        for role in ("lead", "strategist"):
            self.assertEqual(names("commutator-energy", role=role), [op])
            self.assertEqual(names("simultaneous-nonvanishing", role=role), [rank])
            self.assertEqual(names("boundary-transport", role=role), [ret])
            self.assertFalse(names("graded-operator", "invalid-action", role=role))
            self.assertFalse(names("symbolic-rank", "unrealized-parameterization", role=role))
            self.assertEqual(names("nonzero-minor", "residual-return", role=role,
                                   failed=[rank]), [ret])
        self.assertIn(op, OPTIONAL)
        self.assertIn(rank, OPTIONAL)
        # Test the installed, enabled Strategist and lead through the actual
        # local CLI; off mode must not imply an active strategist.
        from contextlib import redirect_stdout
        from io import StringIO
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from lts_research import onboarding
        from lts_research.skills import strategy_policy
        from lts_research.cli import main
        from lts_research.config import parse
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "project"
            onboarding.install(root, {})
            def preview(role, gap):
                out = StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main(["--project", str(root), "strategy", "preview",
                                           "synthetic-target", "--domain", "algebra", "--role",
                                           role, "--gap", gap]), 0)
                result = parse(out.getvalue())
                self.assertFalse(result["applied"])
                return result["advice"]
            self.assertEqual(preview("strategist", "graded-operator"), {})
            strategy_policy.configure(root, dict(mode="shadow"))
            for role in ("lead", "strategist"):
                for gap, skill in (("graded-operator", op), ("symbolic-rank", rank),
                                   ("return-section", ret), ("witness-multiplicity", ret),
                                   ("shared-index-bound", "lts-arithmetic-tensor")):
                    self.assertEqual(preview(role, gap)[role][0]["name"], skill)

    def test_method_predictions_are_distinct(self):
        from lts_research.skills import methods
        from lts_research.evaluation import strategy_log
        from tools.studies import strategy_trials
        from lts_research.config import ConfigError
        for rule in methods.registry().values():
            self.assertLessEqual(set(methods.contributions(rule["outcomes"])), set(strategy_log.RESULTS))
        data = dict(methods=dict(lead=["lts-proof-progress"]), prediction="lemma")
        for outputs in (dict(lead={"lts-proof-progress": "lemma"}),
                        dict(lead={"lts-witness-preservation": "preservation"})):
            with self.assertRaises(ConfigError):
                strategy_log.selection(dict(data, methodPredictions=outputs), ["lead"], 0)
        data["methodPredictions"] = dict(lead={"lts-proof-progress": "next-test"})
        self.assertEqual(strategy_trials.output_accuracy([{}, dict(chosen=data)]),
                         dict(predicted=1, known=0, matches=0))

    def test_distinct_routes_respect_vetoes(self):
        primary, alternate = "lts-structural-obstruction", "lts-sylow-hall-analysis"
        self.assertEqual(names("odd-group-order"), [primary, alternate])
        self.assertEqual(names("odd-group-order", failed=[primary]), [alternate])
        self.assertEqual(names("odd-group-order", "arithmetic-only"), [primary])
        self.assertEqual(names("odd-group-order", role="proof_reviewer"), [alternate])
        self.assertEqual(names("odd-group-order", "sylow-kernel")[0], alternate)
        self.assertFalse(names("odd-group-order", role="ci_reader"))
