"""Synthetic role and outcome evidence only."""
from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from lts_research.research import chat
from lts_research.evaluation import desk_observer as desk, observer_store
from tools.studies import skill_trials
from lts_research.skills import desk_skills as methods
from lts_research import onboarding
from lts_research.config import ConfigError
from tests.test_chat import ACCESS, SKIP, TRY

PRIMARY = "lts-proof-progress"
EXTRA = "lts-pattern-to-proof"
EVOLVE = dict(ACCESS, learning="evolve")
PAIR = dict(model="gpt-6.2-sol", reasoningEffort="high")
MATCH = dict(expected=PAIR, actual=PAIR, status="matched")
SYMMETRY = "lts-symmetry-analysis"
OBSTRUCTION = "lts-structural-obstruction"


def turn(*names, effect="continue"):
    return dict(effect=effect, skills=[dict(name=n, value="helped") for n in names], runtime=MATCH)


class SkillEvidence(TestCase):
    def test_accepted_scope_is_independent_of_local_closure_and_lean(self):
        from lts_research.config import fingerprint
        root = dict(TRY, route="open", kind="open", target="T",
                    observation=dict(roles=dict(lead=turn(PRIMARY)), contribution="proof"))
        reduction = dict(root, receipt="reduction", observation=dict(root["observation"], contribution="reduction"))
        accepted = dict(verdict="accepted")
        pairs = [(root, accepted), (dict(root, target="T.R1.H2.R3.H1"), dict(merge="merged")),
                 (reduction, accepted), (dict(root, receipt="waiting"), dict(verdict="pending", lean="passed")),
                 (dict(root, receipt="failed"), dict(verdict="rejected")), (SKIP, {})]
        result = desk.breakdown(pairs, [])
        group, = result["skillCombinations"]
        expected = dict(rootProof=1, reduction=1)
        self.assertEqual(group["acceptedByScope"], expected)
        self.assertEqual(result["total"]["acceptedByScope"], expected)
        self.assertIsNone(group["proofProgress"]["withClosure"])
        self.assertEqual(group["proofProgress"]["missing"], 5)
        self.assertEqual(desk.stats([(TRY, accepted), (dict(root, route="formalize"), accepted)])
                         ["acceptedByScope"], {"unknown": 2})
        p = dict(routeSha256="1"*64, firstMissingBefore="2"*64, firstMissingAfter=None,
                 closed=["2"*64], evidenceClass="ruled-out-approach", scopeSha256="3"*64,
                 evidenceSha256=fingerprint(root["report"]["work"]))
        row = dict(root, observation=dict(roles=dict(lead=turn(PRIMARY)), proofProgress=p))
        chat.validate(row)
        stats = desk.stats([(row, {}), (SKIP, {})])
        self.assertFalse(stats["acceptedByScope"])
        self.assertEqual(stats["proofProgress"], dict(observed=1, missing=0, withClosure=1,
                                                      byEvidenceClass={"ruled-out-approach": 1}))

    def test_exit_needs_a_real_decision_within_assignment_time(self):
        def attempt(event, role="lead", effect="pivot", item=TRY):
            return dict(item, observation=dict(roles={role: dict(effect=effect, routeExit=event)}))
        event = dict(kind="route", seconds=2)
        for item in (attempt(event, role="strategist"), attempt(event, effect="continue"),
                     attempt(event, item=SKIP), attempt(event, item=dict(TRY, seconds=None)),
                     attempt(dict(event, kind="none")),
                     attempt(dict(event, kind="timeout")), attempt(dict(event, text="notes")),
                     *(attempt(dict(event, seconds=t)) for t in (-1, True, 6, 1.5))):
            with self.subTest(item=item), self.assertRaises(ConfigError):
                chat.validate(item)

    def test_exit_clock_distinguishes_missing_data_and_measured_zero(self):
        pairs = []
        for event in (None, dict(kind="none"), dict(kind="family"), dict(kind="route", seconds=0),
                      dict(kind="route", seconds=4), dict(kind="target", seconds=5)):
            lead = turn(SYMMETRY, OBSTRUCTION, effect="pivot")
            if event:
                lead["routeExit"] = event
            attempt = dict(TRY, observation=dict(roles=dict(lead=lead)))
            chat.validate(attempt)
            pairs.append((attempt, {}))
        group, = desk.breakdown(pairs, [])["skillCombinations"]
        self.assertEqual(group["seconds"], len(pairs) * TRY["seconds"])
        self.assertEqual(group["routeExits"], dict(
            counts={"none": 1, "unknown": 1, "family": 1, "route": 2, "target": 1},
            timed={"route": 2, "target": 1}, meanSeconds={"route": 2, "target": 5}))

    def test_single_legacy_and_invalid_lists(self):
        with self.assertRaises(ConfigError):
            methods.uses(dict(skill=PRIMARY, value="neutral"))
        self.assertEqual(methods.uses({}), {})
        self.assertEqual(methods.uses(dict(skills=[dict(name=PRIMARY)])), {PRIMARY: "unknown"})
        for bad in (turn(), turn("invented"), turn(PRIMARY, PRIMARY), dict(turn(PRIMARY), value="helped"),
                    dict(skills={}), dict(skills=[dict(name=PRIMARY, value="unknown", text="free")]),
                    dict(skills=[dict(name=PRIMARY, value="maybe")])):
            with self.subTest(bad=bad), self.assertRaises(ConfigError):
                methods.uses(bad)

    def test_nonfinal_and_unknown_verdicts_withhold_group_rate(self):
        item = dict(TRY, observation=dict(roles=dict(lead=turn(PRIMARY))))
        for state in ("pending", *chat.NO_VERDICT, "unrecognized", None):
            with self.subTest(state=state):
                group, = methods.combinations([(item, {"verdict": "merged"}),
                                               (item, {"verdict": state})])
                self.assertIsNone(group["acceptedPerMillion"])
        group, = methods.combinations([(item, {"verdict": "rejected"})])
        self.assertIsNone(group["acceptedPerMillion"])

    def test_exact_sets_ignore_order_and_keep_costs_separate(self):
        def attempt(*names):
            obs = dict(roles=dict(lead=dict(turn(*names), tokens=17, seconds=4),
                                  reducer=dict(turn(EXTRA, effect="useful"), tokens=4, seconds=3)))
            desk.validate(obs)
            return dict(TRY, observation=obs)
        a, b = attempt(PRIMARY, EXTRA), attempt(EXTRA, PRIMARY)
        b["receipt"] = "second"
        pairs = [(a, dict(verdict="accepted")), (b, dict(verdict="pending"))]
        report = desk.breakdown(pairs + [(dict(a, route="step"), {}), (dict(a, kind="open"), {}),
                                         (dict(SKIP, observation=a["observation"]), {})], [])
        teams = [c for c in report["skillCombinations"] if c["level"] == "team"]
        self.assertEqual(len(teams), 3)
        both, = [c for c in teams if c["attempts"] == 2]
        self.assertEqual(both["tokens"], 42)
        self.assertEqual(both["values"]["reducer"][EXTRA], {"helped": 2})
        self.assertIsNone(both["acceptedPerMillion"])
        self.assertEqual(both["verdicts"], {"accepted": 1, "pending": 1})
        self.assertTrue(both["matched"])
        pairs[1][1]["merge"] = "merged"
        current = desk.breakdown(pairs, [])
        self.assertEqual(current["total"]["measuredTokens"], 42)
        self.assertEqual(sum(r["tokens"] or 0 for r in current["skills"]), 8)
        self.assertEqual(sum(r["tokensUnknown"] for r in current["skills"]), 4)
        self.assertTrue(all(r["acceptedPerMillion"] is None for r in current["skillCombinations"]))
        b["tokens"] = None
        self.assertTrue(all(r["tokens"] is None for r in methods.combinations(pairs)))
        del b["observation"]["roles"]["lead"]["runtime"]
        self.assertEqual(len(methods.combinations(pairs)), 6)


class SkillTests(TestCase):
    def setUp(self):
        self.enterContext(patch("lts_research.research.agent_models.observed", return_value=PAIR))
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()/"project"
        onboarding.install(self.root, {})

    def add(self, i, *names, test=None, key="first", tokens=21, primary=PRIMARY, exit_event=None):
        roles = dict(lead=turn(primary, *names), proof_reviewer=dict(effect="clean", runtime=MATCH))
        if exit_event:
            roles["lead"].update(effect="pivot", routeExit=exit_event)
        obs = dict(roles=roles)
        if test:
            obs["skillTest"] = test
        desk.validate(obs)
        if test:
            self.assert_valid(test, primary, i)
        return desk.record(self.root, EVOLVE, key, i, dict(TRY, target=f"root{i}", tokens=tokens, observation=obs))

    def assert_valid(self, test, primary, i):
        from lts_research.config import check
        expected = self.plan(i, [test["extra"]], primary=primary)
        check(expected.get("skillTest") == test, "Check the frozen offline comparison.")

    def comparisons(self):
        with observer_store.database(self.root) as db:
            return skill_trials.comparisons(observer_store.load(db, "samples"))

    def plan(self, i, fit=(EXTRA,), mode=EVOLVE, route="level-warmup", primary=PRIMARY):
        if not fit or mode["learning"] != "evolve" or mode["storage"] != "vault":
            return {}
        from lts_research.memory.shared import problem
        scope = desk.context(self.root, route, "known", primary)
        return skill_trials.propose(self.root, scope, problem(f"root{i}"), primary, fit)

    def test_catalogue_is_offline_and_does_not_grant_permissions(self):
        with patch.object(observer_store, "database", side_effect=AssertionError):
            report = chat.execute(Namespace(project=self.root, action="skills"))
            self.assertEqual({r["name"] for r in report["skills"]}, set(methods.NAMES))
            self.assertFalse(self.plan(1, mode=ACCESS))
            self.assertFalse(self.plan(1, mode=dict(EVOLVE, storage="off")))
        self.assertFalse(set(methods.OPTIONAL) & {"lts-lean-review", "lts-submit", "lts-install"})

    def test_witness_preservation_requires_nomination_and_records_actual_use(self):
        self.check_optional_method("lts-witness-preservation")

    def test_reconstruction_requires_nomination_and_records_actual_use(self):
        self.check_optional_method("lts-differential-reconstruction")

    def test_symmetry_requires_nomination_and_records_actual_use(self):
        self.check_optional_method(SYMMETRY)

    def test_obstruction_requires_nomination_and_records_actual_use(self):
        self.check_optional_method(OBSTRUCTION)

    def test_structure_pair_reports_exits_without_promoting_or_repricing(self):
        for i in range(5):
            self.add(i, primary=SYMMETRY, key="first" if i < 3 else "second")
        for i, arm in enumerate(skill_trials.ARMS, 5):
            plan = self.plan(i, [OBSTRUCTION], primary=SYMMETRY)
            test = plan["skillTest"]
            if arm == "control":
                self.add(i, primary=SYMMETRY, test=test, exit_event=dict(kind="none"))
            else:
                self.add(i, OBSTRUCTION, primary=SYMMETRY, test=test, exit_event=dict(kind="route", seconds=2))
        row, = self.comparisons()
        self.assertEqual((row["primary"], row["extra"]), (SYMMETRY, OBSTRUCTION))
        self.assertEqual(row["control"]["routeExits"]["counts"], {"none": 4})
        self.assertEqual(row["candidate"]["routeExits"]["meanSeconds"], {"route": 2})
        self.assertEqual(row["candidate"]["seconds"], 4 * TRY["seconds"])
        self.assertEqual(row["candidateMinusControl"]["perHour"], 0)
        self.assertFalse(row["applied"])

    def check_optional_method(self, extra):
        entry, = [item for item in methods.catalogue() if item["name"] == extra]
        self.assertEqual(entry["source"], "engine")
        self.assertTrue(entry["optionalTest"])
        for i in range(5):
            self.add(i, key="first" if i < 3 else "second")
        self.assertFalse(self.plan(5, fit=[]))
        control = self.plan(5, fit=[extra])
        self.assertIsNone(control["adjustment"])
        self.add(5, test=control["skillTest"])
        candidate = self.plan(6, fit=[extra])
        self.assertEqual(candidate["adjustment"], dict(kind="optional-skill", role="lead", skill=extra))
        self.add(6, extra, test=candidate["skillTest"])
        with observer_store.database(self.root) as db:
            baseline, treatment = observer_store.load(db, "samples")[-2:]
        self.assertNotIn(extra, baseline["skillUses"]["lead"])
        self.assertEqual(treatment["skillUses"]["lead"][extra], "helped")

    def test_scoped_comparison_stops_and_suppresses_missing_costs(self):
        for i in range(5):
            self.add(i, "lts-countercheck")
        self.assertFalse(self.plan(5))
        self.add(5, key="second")
        self.assertFalse(self.plan(6, fit=[]))
        self.assertFalse(self.plan(6, fit=["lts-countercheck"]))
        self.assertFalse(self.plan("0.R2.H1"))
        self.assertFalse(self.plan(6, route="next"))
        for i, arm in enumerate(skill_trials.ARMS, 6):
            result = self.plan(i, ["lts-countercheck", EXTRA])
            test = result["skillTest"]
            self.assertEqual((test["extra"], test["arm"]), (EXTRA, arm))
            self.assertEqual(result["adjustment"] is None, arm == "control")
            if i == 6:
                with self.assertRaises(ConfigError):
                    self.add(i, test=dict(test, version="a"*64))
                with self.assertRaises(ConfigError):
                    self.add(i, EXTRA, test=test)
            self.add(i, *([EXTRA] if arm == "candidate" else []), test=test,
                     tokens=None if i == 7 else 21)
            row, = self.comparisons()
            self.assertEqual(row["complete"], i == 13)
            if i < 13:
                self.assertFalse(row["candidateMinusControl"])
        self.assertFalse(self.plan(14))
        self.assertEqual(row["control"]["attempts"], 4)
        self.assertIsNone(row["candidateMinusControl"]["perMillion"])
        self.assertFalse(row["applied"])
        self.assertNotIn("skillTests", observer_store.status(self.root, "observe"))
        with observer_store.database(self.root) as db:
            last = observer_store.load(db, "samples")[-2]
        self.assertEqual(last["skills"]["lead"], PRIMARY)
        self.assertEqual(last["skillUses"]["lead"][EXTRA], "helped")

    def test_existing_instruction_trial_has_priority(self):
        self.add(1)
        with observer_store.database(self.root) as db:
            row, = observer_store.load(db, "samples")
            self.assertFalse(row.get("skillTest"))
            self.assertFalse(row.get("selectionTest"))
