"""Synthetic inputs only. No live assignments or model calls."""
from copy import deepcopy
from unittest import TestCase

from lts_research import methods
from lts_research.config import ConfigError


class Registry(TestCase):
    def test_filtered_catalogue_and_protected_checks(self):
        rows = methods.catalogue("reducer", True)
        self.assertIn("lts-symmetry-analysis", {r["name"] for r in rows})
        self.assertTrue(all("reducer" in r["metadata"]["roles"] for r in rows))
        self.assertFalse(any("metadata" in r for r in methods.catalogue()))
        for field, value in (("category", "review"), ("roles", ["unknown"]),
                             ("complements", ["lts-none"]), ("avoid", ["symmetry"])):
            bad = deepcopy(methods.registry())
            bad["lts-symmetry-analysis"][field] = value
            with self.assertRaises(ConfigError):
                methods.validate(bad)

    def test_fit_before_cost_and_abstention(self):
        def choices(*tags, failed=()):
            return [r["name"] for r in methods.select(list(tags), ["reducer"], failed=failed)["reducer"]]
        self.assertEqual(choices("quotient"), ["lts-witness-preservation"])
        self.assertFalse(choices("unknown"))
        self.assertFalse(choices("symmetry", "syntax"))
        self.assertFalse(choices("symmetry", failed=["lts-symmetry-analysis"]))
        self.assertEqual(len(choices("pattern", "quotient", "recurrence", "invariant")), 3)
        self.assertFalse(choices("coverage", "method-choice", "delivery"))


class StrategyProject(TestCase):
    def setUp(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from lts_research import onboarding, native
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve() / "project"
        onboarding.install(self.root, {})
        self.team = native.research_team()

    def test_reserve_is_opt_in_and_leaves_cap_unchanged(self):
        from lts_research import strategy_policy as policy, agent_models
        roster = lambda: agent_models.command(self.root, self.team, [])["agents"]
        self.assertNotIn("strategist", roster())
        policy.configure(self.root, dict(mode="adaptive", effort="light"))
        entry = roster()["strategist"]
        self.assertEqual(entry["roleFile"], policy.GUIDE)
        self.assertEqual(entry["spawn"]["fork_turns"], "none")
        self.assertEqual(entry["spawn"]["reasoning_effort"], "medium")
        self.assertEqual(self.team["maxActiveAgents"], 5)
        self.assertIsNone(policy.specialist(self.root, dict(self.team, maxActiveAgents=1)))
        (self.root/policy.GUIDE).write_text("custom")
        self.assertNotIn("strategist", roster())
        with self.assertRaises(ConfigError):
            policy.configure(self.root, dict(retries=99))

    def test_shadow_waits_for_close_and_omits_choices_and_outcomes(self):
        from unittest.mock import patch
        from lts_research import strategy_policy as policy, strategy_log as log, journey, desk_observer
        from tests.test_desk_skills import turn, MATCH, ACCESS, TRY
        policy.configure(self.root, dict(mode="shadow"))
        key = "20261226-test"
        sid = log.session(key, 1)
        pick = dict(methods={"lead": ["lts-proof-progress"]}, prediction="lemma")
        ctx = {k: TRY[k] for k in ("target", "kind", "route", "revision")}
        ctx.update(gap="invariant", domain="algebra", phase="blocker", budget=900, mix="fixed")
        args = self.root, ACCESS, sid, ctx, pick, ["lead"]
        with self.assertRaises(ConfigError):
            log.start(self.root, dict(ACCESS, learning="off"), *args[2:])
        log.start(*args)
        with self.assertRaises(ConfigError):
            log.start(*args)
        call = lambda op, value=None: log.update(self.root, ACCESS, self.team, sid, op, value)
        call("choose", pick)
        roles = dict(lead=turn("lts-proof-progress"), proof_reviewer=dict(effect="clean", runtime=MATCH))
        desk_observer.record(self.root, ACCESS, key, 1, dict(TRY, observation=dict(roles=roles)))
        with self.assertRaises(ConfigError):
            call("replay")
        (self.root/"vault/chat").mkdir(exist_ok=True)
        journey.write(self.root, f"vault/chat/{key}.json", dict(items=[TRY], closed=True))
        replay = call("replay")
        self.assertEqual(set(replay), {"context", "since", "roles"})
        advice = dict(selection=pick, seconds=8, tokens=None, thread=dict(id="synthetic", since=replay["since"]))
        with self.assertRaises(ConfigError):
            call("advise", advice)
        with patch("lts_research.agent_models.verify", return_value=MATCH):
            call("advise", advice)
            with self.assertRaises(ConfigError):
                call("advise", advice)
        row, = log.reports(self.root, ACCESS)
        self.assertTrue(row["agreement"] and row["reviewed"])
        self.assertNotIn("synthetic", str(row))

    def series(self, mode="lead", test="AB", consult=None):
        from unittest.mock import patch
        from lts_research import desk_observer, strategy_trials, strategy_log as log, strategy_policy as policy
        from tests.test_desk_skills import TRY, EVOLVE, MATCH, PRIMARY, turn
        policy.configure(self.root, dict(mode=mode))
        pick = dict(methods={"lead": [PRIMARY]}, prediction="lemma")
        arms = ""
        for i in range(13):
            key = f"20261226-test{i}"
            sid = log.session(key, 1)
            ctx = {k: TRY[k] for k in ("kind", "route", "revision")}
            ctx.update(target=f"case{i}", gap="invariant", domain="algebra", phase="blocker", budget=900, mix="fixed")
            args = self.root, EVOLVE, sid, ctx, pick, ["lead", "strategist"]
            model = policy.specialist(self.root, self.team)
            with patch("lts_research.agent_models.verify", return_value=MATCH):
                if i < 5:
                    with self.assertRaises(ConfigError):
                        log.start(*args, model=model, test=test)
                result = log.start(*args, model=model, test=test if i >= 5 else None)
            arm = result["arm"] or ""
            arms += arm
            names = [PRIMARY] + (["lts-skill-selection"] if arm in ("B", "C") else [])
            roles = dict(lead=turn(*names), proof_reviewer=dict(effect="clean", runtime=MATCH))
            if arm == "C":
                consult(sid, pick, result)
                roles.update(strategist=dict(effect="useful", runtime=MATCH))
            log.update(self.root, EVOLVE, self.team, sid, "choose", pick)
            item = dict(TRY, target=ctx["target"], tokens=None, observation=dict(roles=roles))
            self.assertTrue(desk_observer.record(self.root, EVOLVE, key, 1, item)["usable"])
        self.assertEqual(arms, (test+test[::-1])*2)
        rows = log.reports(self.root, EVOLVE)
        group, = strategy_trials.summary(rows)
        self.assertTrue(group["readyForReview"])
        self.assertFalse(group["promoted"])
        self.assertIsNone(group["arms"]["B"]["perMillion"])
        for domain, level in (("algebra", "ESTABLISHED"), ("other", "PROMISING")):
            hints = strategy_trials.evidence(rows, "invariant", domain)
            self.assertEqual(hints["lead"][PRIMARY]["level"], level)

    def test_evolve_ab(self):
        self.series()
