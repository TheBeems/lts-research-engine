"""Synthetic inputs only. No live assignments or model calls."""
from copy import deepcopy
import os
from unittest import TestCase

from lts_research.skills import methods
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
        proposal, = methods.select(["quotient"], ["reducer"])["reducer"]
        self.assertEqual(proposal["firstTest"], methods.registry()[proposal["name"]]["firstTest"])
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
        from lts_research.skills import strategy_policy as policy
        from lts_research.research import agent_models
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
        self.shadow_case()

    def test_same_skills_can_mask_different_proof_routes(self):
        self.shadow_case(dict(obstacle="Unknown sign", method="Pair terms", reason="Opposite terms cancel",
                              lemma="Each pair sums to zero", test="Try an odd length",
                              remaining="Bound the middle term"))

    def shadow_case(self, route=None):
        from unittest.mock import patch
        from lts_research.skills import strategy_policy as policy
        from lts_research.evaluation import strategy_log as log, desk_observer
        from lts_research import journey
        from tests.test_desk_skills import turn, MATCH, ACCESS, TRY
        policy.configure(self.root, dict(mode="shadow"))
        key = "20261226-test"
        sid = log.session(key, 1)
        pick = dict(methods={"lead": ["lts-proof-progress"]}, prediction="lemma")
        ctx = {k: TRY[k] for k in ("target", "kind", "route", "revision")}
        ctx.update(gap="invariant", domain="algebra", phase="blocker", budget=900, mix="fixed")
        args = self.root, ACCESS, sid, ctx, pick, ["lead"]
        if route:
            with self.assertRaises(ConfigError):
                log.start(self.root, ACCESS, sid, dict(ctx, theoremDigest="draft"), pick, ["lead"])
            ctx["theoremDigest"] = "a" * 64
        with self.assertRaises(ConfigError):
            log.start(self.root, dict(ACCESS, learning="off"), *args[2:])
        if route:
            policy.configure(self.root, dict(mode="lead"))
            with self.assertRaises(ConfigError):
                log.start(*args, proof_route=route)
            policy.configure(self.root, dict(mode="shadow"))
            for bad in (None, {}, dict(route, hidden="draft"), dict(route, lemma=" "),
                        dict(route, test="x"*241), dict(route, reason="a\nb"), dict(route, method=3),
                        dict(route, obstacle="https://example.invalid"),
                        dict(route, remaining="00000000-1111-2222-3333-444444444444")):
                with self.assertRaises(ConfigError):
                    log.start(*args, proof_route=bad)
        with patch("lts_research.research.agent_models.verify", return_value=MATCH):
            log.start(*args, **({"proof_route": route} if route else {}))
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
        from tests.test_agent_models import PARENT
        self.enterContext(patch("os.environ", dict(os.environ, CODEX_THREAD_ID=PARENT)))
        replay = call("replay")
        self.assertEqual(call("replay"), replay)
        self.assertEqual(set(replay), {"context", "since", "roles", "instance", "spawn", "roleFile", "role"})
        self.assertEqual(replay["spawn"]["task_name"], replay["instance"])
        self.assertEqual(replay["context"], ctx)
        assessment = dict(relation="alternative", rationale="partial", testOutcome="refuted",
                          evidence="The two-term example has equal adjacent terms.")
        with self.assertRaises(ConfigError):
            call("assess", assessment)
        advice = dict(selection=pick, seconds=8, tokens=None, thread=dict(id="synthetic", since=replay["since"]))
        with self.assertRaises(ConfigError):
            call("advise", advice)
        pair = dict(model=replay["spawn"]["model"], reasoningEffort=replay["spawn"]["reasoning_effort"])
        with patch("lts_research.research.agent_models.observed", return_value=(pair, "verified")):
            if route:
                with self.assertRaises(ConfigError):
                    call("advise", dict(advice, proofRoute=dict(route, test=None)))
                advice["proofRoute"] = dict(route, method="Compare neighbors", reason="Differences telescope",
                                            lemma="Adjacent terms differ", test="Try a constant pair",
                                            remaining="Control endpoints")
            call("advise", advice)
            with self.assertRaises(ConfigError):
                call("advise", advice)
        row, = log.reports(self.root, ACCESS)
        self.assertTrue(row["agreement"] and row["reviewed"])
        self.assertNotIn("synthetic", str(row))
        from tools.studies.strategy_trials import dashboard
        summary = dashboard([row])["proofRoutes"]
        if not route:
            self.assertEqual((summary["missing"], summary["assessed"]), (1, 0))
            with self.assertRaises(ConfigError):
                call("assess", assessment)
            return
        self.assertEqual(row["leadRoute"], route)
        self.assertEqual(row["strategistRoute"], advice["proofRoute"])
        self.assertEqual(summary["pending"], 1)
        for bad in (dict(assessment, evidence=""), dict(assessment, relation="won"),
                    dict(assessment, rationale=""), dict(assessment, testOutcome="proved")):
            with self.assertRaises(ConfigError):
                call("assess", bad)
        call("assess", assessment)
        with self.assertRaises(ConfigError):
            call("assess", assessment)
        row, = log.reports(self.root, ACCESS)
        self.assertEqual(row["routeAssessment"], assessment)
        result = dashboard([row, dict(row, experiment=True),
                            dict(row, agreement=None, routeComparable=False)])
        self.assertEqual(result["agreements"], 1)
        self.assertEqual(result["proofRoutes"], dict(eligible=2, withoutAdvice=1, pairs=1,
                         missing=0, assessed=1, pending=0,
                         relation={"alternative": 1}, rationale={"partial": 1}, testOutcome={"refuted": 1}))
        self.assertNotIn(assessment["evidence"], str(result))

    def test_shadow_comparability_has_independent_gates(self):
        from lts_research.config import fingerprint
        from lts_research.evaluation.strategy_log import comparability
        plan = dict(mode="shadow", context={"target": "demo"}, isolation="verified",
                    leadRoute={}, strategistRoute={}, advisor=dict(seconds=3, tokens=10))
        sample = dict(methodPlan=fingerprint(plan["context"]), methodScopeMatched=True, leadMatched=True,
                      teamMatched=True, costMeasured=True, reviewMatched=True)
        def flags(row, verdict="accepted"):
            result = comparability(plan, row, dict(verdict=verdict))
            return tuple(result[k+"Comparable"] for k in ("route", "team", "cost", "outcome"))
        self.assertEqual(flags(sample), (True, True, True, True))
        self.assertEqual(flags(dict(sample, costMeasured=False)), (True, True, False, True))
        self.assertEqual(flags(dict(sample, teamMatched=False)), (True, False, False, True))
        self.assertEqual(flags(dict(sample, leadMatched=False)), (False, False, False, False))
        self.assertEqual(flags(sample, "pending"), (True, True, True, False))
        del plan["leadRoute"]
        self.assertEqual(flags(sample), (False, True, True, True))

    def test_changed_effort_keeps_observer_sample_out_of_method_evidence(self):
        from unittest.mock import patch
        from lts_research.evaluation import desk_observer, observer_store
        from tools.studies import strategy_trials
        from lts_research import journey
        from lts_research.evaluation import strategy_log as log
        from lts_research.skills import strategy_policy as policy
        from tests.test_desk_skills import EVOLVE, MATCH, PAIR, PRIMARY, TRY, turn
        policy.configure(self.root, dict(mode="lead"))
        key = "20261226-drift"
        sid = log.session(key, 1)
        pick = dict(methods={"lead": [PRIMARY]}, prediction="lemma")
        ctx = {k: TRY[k] for k in ("target", "kind", "route", "revision")}
        ctx.update(gap="stall", domain="algebra", phase="opening", budget=900, mix="fixed")
        with patch("lts_research.research.agent_models.verify", return_value=MATCH):
            log.start(self.root, EVOLVE, sid, ctx, pick, ["lead"])
        log.update(self.root, EVOLVE, self.team, sid, "choose", pick)
        override = dict(expected=PAIR, actual=dict(PAIR, reasoningEffort="medium"), status="override")
        roles = dict(lead=dict(turn(PRIMARY), runtime=override), proof_reviewer=dict(effect="clean", runtime=MATCH))
        item = dict(TRY, observation=dict(roles=roles))
        desk_observer.validate_assignment(item)
        self.assertTrue(desk_observer.record(self.root, EVOLVE, key, 1, item)["usable"])
        with observer_store.database(self.root) as db:
            sample, = observer_store.load(db, "samples")
        self.assertTrue(sample["usable"])
        self.assertFalse(sample["methodScopeMatched"])
        rows = log.reports(self.root, EVOLVE)
        self.assertFalse(rows[0]["usable"])
        self.assertTrue(rows[0]["reviewed"])
        self.assertFalse(strategy_trials.evidence(rows, "stall", "algebra"))
        self.assertEqual(strategy_trials.dashboard(rows)["usable"], 0)
        self.assertEqual(strategy_trials.evaluate(rows, 100)["roots"], 0)
        (self.root/"vault/chat").mkdir(exist_ok=True)
        journey.write(self.root, f"vault/chat/{key}.json", dict(items=[item], closed=True))
        with self.assertRaises(ConfigError):
            log.signal(self.root, EVOLVE, sid, dict(kind="harm", skills=[PRIMARY]))

    def series(self, mode="lead", test="AB", consult=None):
        from unittest.mock import patch
        from lts_research.evaluation import desk_observer, strategy_log as log
        from tools.studies import strategy_trials
        from lts_research.skills import strategy_policy as policy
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
            with patch("lts_research.research.agent_models.verify", return_value=MATCH):
                if i < 5:
                    with self.assertRaises(ConfigError):
                        strategy_trials.freeze(*args, model=model, test=test)
                result = strategy_trials.freeze(*args, model=model, test=test if i >= 5 else None)
            if i == 5:
                from lts_research.evaluation import observer_store
                with observer_store.database(self.root) as db:
                    self.assertEqual(log.get(db, sid)["test"], test)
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

    def test_evolve_bc(self):
        from unittest.mock import patch
        from lts_research.evaluation import strategy_log as log
        from tests.test_desk_skills import EVOLVE, MATCH

        def consult(sid, pick, result):
            self.assertEqual(result["seconds"], 45)
            advice = dict(selection=pick, revised=pick, seconds=46, tokens=100,
                          thread=dict(id="synthetic", since=result["since"]))
            with patch("lts_research.research.agent_models.verify", return_value=MATCH):
                args = self.root, EVOLVE, self.team, sid, "advise"
                with self.assertRaises(ConfigError):
                    log.update(*args, advice)
                log.update(*args, dict(advice, seconds=2))
        self.series("adaptive", "BC", consult)

    def test_milestones(self):
        from lts_research.skills import strategy_policy as policy
        self.assertEqual(list(map(policy.allowance, (300, 900, 1800, 3600))), [0, 45, 144, 360])
        plan = dict(model=True, context=dict(budget=900), policy=policy.DEFAULT, capacity=5, mode="adaptive")

        def event(i, name="conflict", active=1):
            return policy.monitor(plan, dict(evidence=str(i)*64, event=name, active=active, remaining=330), 123)
        self.assertEqual(event(0, active=5)["decision"], "PIVOT")
        self.assertEqual(event(1)["decision"], "ESCALATE")
        with self.assertRaises(ConfigError):
            event(1)
        self.assertEqual(event(2)["decision"], "ESCALATE")
        self.assertEqual(event(3)["decision"], "PIVOT")
        self.assertEqual(event(4, "missing")["decision"], "SKILL_GAP")

    def test_stall_and_opening_gate(self):
        from lts_research.skills import strategy_policy as policy
        plan = dict(model=dict(allowOpeningPlan=False), context=dict(budget=900, phase="opening"),
                    trigger="ambiguous", policy=policy.DEFAULT, capacity=5, mode="adaptive")
        self.assertFalse(policy.eligible(plan))
        plan["model"]["allowOpeningPlan"] = True
        self.assertTrue(policy.eligible(plan))
        event = dict(evidence="a"*64, event="partial", active=1, remaining=330, stall="refresh")
        self.assertEqual(policy.monitor(plan, event, 12)["decision"], "ESCALATE")
        self.assertEqual(policy.monitor(plan, dict(event, remaining=0, evidence="b"*64), 13)["decision"],
                         "STOP_ROUTE")

    def test_discovery(self):
        from tools.studies import strategy_discovery as gaps
        from lts_research.evaluation import strategy_log as log
        from lts_research import journey
        from tests.test_desk_skills import EVOLVE, PRIMARY
        self.series()
        for i in range(3):
            key = f"20261226-test{i}"
            sid = log.session(key, 1)
            entry = dict(kind="unrecorded-method", skills=[])
            with self.assertRaises(ConfigError):
                log.signal(self.root, EVOLVE, sid, entry)
            (self.root/"vault/chat").mkdir(exist_ok=True)
            journey.write(self.root, f"vault/chat/{key}.json", dict(items=[{}], closed=True))
            log.signal(self.root, EVOLVE, sid, entry)
            with self.assertRaises(ConfigError):
                log.signal(self.root, EVOLVE, sid, entry)
        rows = log.reports(self.root, EVOLVE)
        self.assertEqual(gaps.proposals(rows[:2]*3)["proposals"], [])
        candidate, = gaps.proposals(rows)["proposals"]
        self.assertEqual(candidate["independentRoots"], 3)
        self.assertFalse(candidate["applied"])
        log.signal(self.root, EVOLVE, sid, dict(kind="harm", skills=[PRIMARY]))
        self.assertEqual(len(gaps.proposals(log.reports(self.root, EVOLVE))["proposals"]), 2)

    def test_proof_progress_advisory_is_measured_and_native_only(self):
        from lts_research.skills import strategy_policy as policy
        from lts_research.evaluation import strategy_log as log, desk_observer
        from lts_research import journey
        from lts_research.research import chat, proof_progress
        from lts_research.config import fingerprint
        from tests.test_desk_skills import turn, MATCH, ACCESS, TRY
        from unittest.mock import patch
        policy.configure(self.root, dict(mode="lead"))
        pick = dict(methods={"lead": ["lts-proof-progress"]}, prediction="lemma")
        ctx = {k: TRY[k] for k in ("target", "kind", "route", "revision")}
        ctx.update(gap="stall", domain="algebra", phase="blocker", budget=900, mix="fixed")
        item = deepcopy(TRY)
        item.update(stage="incomplete", lemma=False, reason="bounded example only")
        item.pop("receipt")
        evidence = dict(routeSha256="1"*64, firstMissingBefore="2"*64, firstMissingAfter="2"*64,
                        closed=[], evidenceClass="bounded-example", scopeSha256="3"*64,
                        evidenceSha256=fingerprint(item["report"]["work"]), researchSeconds=4)
        item["observation"] = dict(roles=dict(lead=turn("lts-proof-progress")), proofProgress=evidence)
        chat.validate(item)
        for bad in (dict(evidence, evidenceSha256="f"*64), dict(evidence, researchSeconds=6),
                    dict(evidence, firstMissingAfter=None), dict(evidence, closed=["2"*64])):
            with self.assertRaises(ConfigError):
                chat.validate(dict(item, observation=dict(item["observation"], proofProgress=bad)))
        (self.root/"vault/chat").mkdir(exist_ok=True)
        with patch("lts_research.research.agent_models.verify", return_value=MATCH):
            for i in (1, 2):
                key = f"20261226-progress{i}"
                sid = log.session(key, 1)
                log.start(self.root, ACCESS, sid, ctx, pick, ["lead"])
                log.update(self.root, ACCESS, self.team, sid, "choose", pick)
                desk_observer.record(self.root, ACCESS, key, 1, item)
                journey.write(self.root, f"vault/chat/{key}.json", dict(items=[dict(item, end=10*i)], closed=True))
        samples = log.progress_samples(log.reports(self.root, ACCESS))
        self.assertEqual(proof_progress.switch_advice(samples, ctx["target"], ctx["revision"])["action"],
                         "consider-method-switch")
        for changed in (dict(samples[-1], progress=None), dict(samples[-1], researchSeconds=None),
                        dict(samples[-1], round=samples[0]["round"]), dict(samples[-1], started=9),
                        dict(samples[-1], progress=dict(evidence, scopeSha256="4"*64)),
                        dict(samples[-1], progress=dict(evidence, evidenceClass="counterexample")),
                        dict(samples[-1], progress=dict(evidence, firstMissingAfter="4"*64, closed=["2"*64]))):
            self.assertIsNone(proof_progress.switch_advice([samples[0], changed], ctx["target"], ctx["revision"]))
        self.assertFalse(log.reports(self.root, ACCESS)[-1]["usable"], "Repeated root remains excluded from Evolve trials.")
        self.assertIsNotNone(log.progress_advice(self.root, log.reports(self.root, ACCESS), ctx["target"], ctx["revision"]))
        # Same observed work under a different frozen budget is not comparable.
        for i in (3, 4):
            key = f"20261226-differentbudget{i}"
            sid = log.session(key, 1)
            with patch("lts_research.research.agent_models.verify", return_value=MATCH):
                log.start(self.root, ACCESS, sid, dict(ctx, budget=3600), pick, ["lead"])
                log.update(self.root, ACCESS, self.team, sid, "choose", pick)
                desk_observer.record(self.root, ACCESS, key, 1, item)
                journey.write(self.root, f"vault/chat/{key}.json", dict(items=[dict(item, end=10*i)], closed=True))
            advice = log.progress_advice(self.root, log.reports(self.root, ACCESS), ctx["target"], ctx["revision"])
            self.assertEqual(advice is not None, i == 4)
        # New observed work without a frozen plan must not hide behind an old streak.
        key = "20261226-newwork"
        bare = dict(item, observation=dict(roles=dict(lead=turn("lts-proof-progress"))))
        with patch("lts_research.research.agent_models.verify", return_value=MATCH):
            desk_observer.record(self.root, ACCESS, key, 1, bare)
        journey.write(self.root, f"vault/chat/{key}.json", dict(items=[dict(bare, end=50)], closed=True))
        self.assertIsNone(log.progress_advice(self.root, log.reports(self.root, ACCESS), ctx["target"], ctx["revision"]))

    def test_cli_project_workflow(self):
        from argparse import Namespace
        from contextlib import redirect_stdout
        from io import BytesIO, StringIO
        import json
        from unittest.mock import patch
        from lts_research.cli import main
        from tests.test_desk_skills import TRY, PRIMARY, MATCH

        def cli(command, payload=None):
            buf = StringIO()
            stream = Namespace(buffer=BytesIO(json.dumps(payload).encode()))
            with redirect_stdout(buf), patch("sys.stdin", stream):
                self.assertEqual(main(["--project", str(self.root), *command.split()]), 0, command)
            return json.loads(buf.getvalue())

        self.assertEqual(cli("strategy status")["settings"]["mode"], "off")
        self.assertFalse(cli("strategy preview b")["advice"])
        self.assertFalse(cli("configure --methods adaptive")["started"])
        self.assertEqual(cli("strategy status")["capacity"], 5)
        self.assertIn("strategist", cli("chat models")["agents"])
        self.assertIn("metadata", cli("chat skills --details --role reducer")["skills"][0])
        self.assertFalse(cli("observer evolve").get("started"))
        key = "20261226-native"
        ctx = {k: TRY[k] for k in ("target", "kind", "route", "revision")}
        ctx.update(gap="invariant", domain="algebra", phase="opening", budget=300, mix="fixed")
        output = dict(lead={PRIMARY: methods.registry()[PRIMARY]["outcomes"][0]})
        pick = dict(methods={"lead": [PRIMARY]}, prediction="reduction", methodPredictions=output)
        roles = dict(lead=dict(effect="continue", skills=[dict(name=PRIMARY, value="helped")]), proof_reviewer=dict(effect="clean"))
        obs = dict(roles=roles, contribution="reduction")
        with patch("lts_research.research.agent_models.verify", return_value=MATCH):
            self.assertFalse(cli(f"strategy start {key} 1", dict(context=ctx, initial=pick))["seconds"])
            cli(f"strategy choose {key} 1", pick)
            item = dict(TRY, observation=obs)
            self.assertTrue(cli(f"chat record {key} 1", item)["measurement"]["usable"])
        cli(f"chat close {key}")
        self.assertEqual(cli("strategy history b")["selections"][0]["result"], "reduction")
        cli(f"strategy result {key} 1", dict(result="reduction", overclaim=False, repeated=None,
                                             methodOutputs=output))
        from tools.studies import strategy_trials, strategy_discovery
        rows = cli(f"strategy compare {key}")["selections"]
        dashboard = strategy_trials.dashboard(rows)
        stats = dashboard["modes"]["adaptive"]["methodPredictions"]
        self.assertEqual(stats, dict(predicted=1, known=1, matches=1))
        diagnostics = dashboard["modes"]["adaptive"]["diagnostics"]
        self.assertIsNone(diagnostics["repeated"]["rate"])
        self.assertEqual(diagnostics["overclaim"]["rate"], 0)
        self.assertEqual(strategy_trials.evaluate(rows, 100)["roots"], 1)
        self.assertEqual(dashboard["modes"]["adaptive"]["predictionMatches"], 1)
        self.assertFalse(strategy_discovery.proposals(rows)["proposals"])
        self.assertTrue(cli("strategy preview b")["advice"]["lead"])
        cli("configure --methods off")
        self.assertNotIn("strategist", cli("chat models")["agents"])


class OfflineEvaluation(TestCase):
    def test_gap_suitability_scenarios(self):
        fixtures = [
            ("reducer", "quotient", "witness-preservation"),
            ("reducer", "derivative", "differential-reconstruction"),
            ("lead", "invariant", "symmetry-analysis"),
            ("lead", "impossibility", "structural-obstruction"),
            ("lean_formalizer", "syntax", "lean-formalization"),
            ("reducer", "correlation", "earlier-together-inside"),
            ("wiki_scout", "existing-lemma", "lemma-transfer"),
            ("lead", "missing-branch", "proof-architecture"),
            ("lead", "novelty", "research-triage"),
            ("search_engineer", "pattern", "pattern-to-proof"),
            ("lead", "finite-search", "certificate-design"),
            ("lead", "analytic-tail", "certificate-design"),
            ("strategist", "remainder-bound", "certificate-design"),
            ("lead", "finite-jet-reconstruction", "differential-reconstruction"),
            ("strategist", "discrete-recurrence", "differential-reconstruction"),
            ("lead", "exact-dimension-reduction", "symmetry-analysis"),
            ("strategist", "rational-symmetry-breaker", "symmetry-analysis"),
            ("lead", "stall", "proof-progress")]
        for role, gap, skill in fixtures:
            name = "lts-" + skill
            veto = {"syntax": "exploratory", "finite-search": "unbounded", "analytic-tail": "unbounded", "remainder-bound": "unbounded"}.get(gap, "syntax")
            for tags, actor, failures, expected in [
                    ([gap], role, [], True), ([gap, "unknown"], role, [], True),
                    ([gap], role, [name], False), ([gap, veto], role, [], False),
                    ([gap], "ci_reader", [], False), (["unknown"], role, [], False)]:
                with self.subTest(tags=tags, role=actor, failed=failures):
                    picks = methods.select(tags, [actor], failed=failures)[actor]
                    self.assertEqual(name in [p["name"] for p in picks], expected)

    def test_synthetic_history_replay_excludes_repeats_and_outcomes(self):
        from tools.studies import strategy_trials
        rows = [dict(usable=True, root=str(i), context=dict(gap="quotient"), roles=["reducer"],
                     actual=dict(reducer={"lts-witness-preservation": "helped"}), policy=dict(extras=1))
                for i in range(60)]
        report = strategy_trials.evaluate(rows * 2, 100)
        self.assertEqual(report["roots"], 60)
        self.assertEqual(report["overlap"], 60)
        self.assertEqual(strategy_trials.evaluate(rows, 50)["roots"], 50)
