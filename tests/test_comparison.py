import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from tools.studies.comparison import compare, register
from lts_research.config import ConfigError, fingerprint
from lts_research.ledger import canonical
from tools.studies.outcomes import outcomes
from lts_research.store import Store
from lts_research.lts.verification import Scope


def design(strategy=False):
    cases = 2 if strategy else 4
    return dict(experiment="synthetic", engine="candidate-2", axis="strategy" if strategy else "team",
                strategies=["quick-wins", "counterexample"] if strategy else ["one-proof-away"],
                baseline="quick-wins" if strategy else "old-build-1", seed=7, start=100, cutoff=5000,
                tokenCap=50000, secondsCap=600, blocks=[
                    dict(family="family-"+str(i%2), cases=[
                        dict(root=f"catalogue/task{i}_{j}", revision="r1", construction=f"shape{i}_{j}")
                        for j in range(cases)]) for i in range(10)])


def observation(a, reduction=False):
    root = a["root"].split("/")[1]
    path = f"reductions/{root}.R1.lean" if reduction else f"proofs/{root}.lean"
    scope = vars(Scope(7, "a"*40, path))
    def event(kind, source, **kw):
        return dict(at=400, event=dict(kind=kind, source=source, scope=scope, evidence="fixture", **kw))
    return dict(root=a["root"], configuration=a["configuration"], revision=a["revision"], arm=a["arm"], started=200, seconds=100,
                allowance=0.25, minimumBalance=72, tokens=3000, firstUseful=10, duplicate=False,
                corrections=0, scope=scope, receipts=[
                    event("proof", "official_ci", run=1, attempt=1, status="completed",
                          conclusion="success", files=[dict(path=path, verdict="accepted")]),
                    event("merge", "github", sequence=1, value="merged"),
                    event("branch" if reduction else "closure", "lts", active=True, revision="r1"),
                    event("points", "lts", sequence=1, value=2)])


class Comparison(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.db = self.enterContext(Store(self.directory))
        self.db.bind(dict(profileId="deep-research"), action="select")
        self.plan = register(self.db, design(), 1)
        self.pin = fingerprint(self.plan)
        self.rows = [observation(a, i >= 20) for i, a in enumerate(self.plan["assignments"])]
        self.first = self.rows[0]

    def report(self, when=5000):
        return compare(self.db, self.plan, self.pin, dict(plan=self.pin, rows=self.rows), when)

    def arm(self, when=5000):
        return self.report(when)["byArm"][self.first["arm"]]

    def test_matched_comparison_has_no_policy_effect(self):
        self.assertEqual(self.plan, register(self.db, design(), 1))
        self.assertEqual(len(register(self.db, design(True), 1)["assignments"]), 20)
        result = self.report()
        self.assertIsNone(result["recommendation"])
        self.assertFalse(result["liveChanges"])
        self.assertEqual(set(result["byArm"]), {"legacy", "solo", "balanced", "advanced"})
        for group in result["byArm"].values():
            self.assertEqual((group["closures"], group["reductions"]), (5, 5))
            self.assertEqual(group["tokensPerResult"], 3000)
            self.assertEqual(group["perAllowance"]["closures"], 2)
            self.assertEqual(group["perAllowance"]["points"], 8)
            self.assertEqual(group["meanFirstSeconds"], 10)
        self.assertIsNone(self.arm(4999)["tokensPerResult"])

    def test_late_missing_conflicting_and_retracted_receipts(self):
        receipts = self.first["receipts"]
        closure = receipts.pop(2)
        self.assertEqual(self.arm()["accepted"], 10)
        self.assertEqual(self.arm()["unknown"], 1)
        self.assertIsNone(self.arm()["tokensPerResult"])
        receipts.append(dict(closure, at=5001))
        self.assertEqual(self.arm(5001)["closures"], 4)
        receipts.pop()
        receipts.append(dict(closure, event=closure["event"] | dict(active=False)))
        receipts.append(closure)
        self.assertEqual(self.arm()["closures"], 4)
        receipts.append(dict(closure, at=401))
        self.assertEqual(self.arm()["closures"], 5)
        receipts.append(dict(receipts[1], event=receipts[1]["event"] | dict(value="reverted")))
        self.assertEqual(self.arm()["closures"], 4)
        self.first.update(scope=None, receipts=[dict(at=300, event="no-progress")])
        self.assertEqual(self.arm()["unknown"], 0)
        self.assertIsNone(self.arm()["points"])

    def test_incomplete_costs_violations_and_retained_duplicates(self):
        self.first.update(tokens=None, allowance=None, corrections=None, firstUseful=None)
        a = self.arm()
        self.assertIsNone(a["tokens"])
        self.assertIsNone(a["perAllowance"]["closures"])
        self.assertEqual(a["timedFindings"], 9)
        self.first.update(tokens=60000, minimumBalance=29, allowance=1, duplicate=True, scope=None, receipts=[])
        a = self.arm()
        self.assertEqual((a["overruns"], a["duplicates"], a["closures"]), (1, 1, 4))
        self.assertIsNone(a["tokensPerResult"])
        self.rows.remove(self.first)
        self.assertEqual(self.arm()["missing"], 1)
        self.assertFalse(self.report()["comparable"])
        for group in self.report()["byArm"].values():
            self.assertIsNone(group["tokensPerResult"])

    def test_invalid_assignments_and_leakage(self):
        for key in ("root", "construction"):
            s = design()
            s["blocks"][1]["cases"][0][key] = s["blocks"][0]["cases"][0][key]
            with self.assertRaises(ConfigError):
                register(self.db, s, 1)
        for override in (dict(blocks=design()["blocks"][:9]), dict(start=1),
                         dict(secondsCap=3601), dict(strategies=["unknown"])):
            with self.assertRaises(ConfigError):
                register(self.db, design() | override, 1)
        for bad in (dict(revision="other"), dict(arm="changed"), dict(configuration={}), dict(tokens=True),
                    dict(allowance=-1), dict(seconds=float("nan")), dict(firstUseful=101),
                    dict(scope=self.first["scope"] | dict(path="proofs/task0_0.Repeat.lean"))):
            self.rows[0] = self.first | bad
            with self.assertRaises(ConfigError):
                self.report()
        self.rows[0] = self.first
        self.rows.append(self.first)
        with self.assertRaises(ConfigError):
            self.report()

    def test_scope_and_caps(self):
        for change in (dict(minimumBalance=29), dict(seconds=601), dict(tokens=50001)):
            self.rows[0] = self.first | change
            self.assertFalse(self.report()["comparable"])
            self.assertEqual(self.arm()["overruns"], 1)
        self.rows[0] = self.first
        self.first["receipts"][2]["event"]["revision"] = "stale"
        with self.assertRaises(ConfigError):
            self.report()
        self.first["receipts"][2]["event"]["revision"] = "r1"
        self.first["receipts"][0]["event"]["scope"] = self.first["scope"] | dict(head="b"*40)
        with self.assertRaises(ConfigError):
            self.report()

    def test_delayed_branch_and_double_count(self):
        row = self.rows[-1]
        event = row["receipts"][2]
        row["receipts"].remove(event)
        self.assertFalse(self.report()["comparable"])
        row["receipts"].append(event)
        row["receipts"].append(dict(event, event=event["event"] | dict(kind="closure")))
        arm = self.report()["byArm"][row["arm"]]
        self.assertEqual((arm["closures"], arm["reductions"]), (6, 5))
        self.assertEqual(arm["tokensPerResult"], 3000)

    def test_change_and_revocation(self):
        self.db.bind(dict(profileId="quick-research"), action="select")
        with self.assertRaises(ConfigError):
            self.report()
        self.db.bind(dict(profileId="deep-research"), action="select")
        self.plan["spec"]["seed"] += 1
        with self.assertRaises(ConfigError):
            self.report()

    def test_cli_register_and_replay(self):
        now = int(time.time())
        source, plan, data = (self.directory/name for name in ("source", "plan", "data"))
        source.write_bytes(canonical(design(True) | dict(start=now+1000, cutoff=now+10000)))
        def run(*args):
            reply = subprocess.run([sys.executable, "-B", "-m", "tools.studies.learning_cli", "--config-dir",
                                    self.directory, "learning", *args], capture_output=True)
            self.assertEqual(reply.returncode, 0, reply.stderr)
            return json.loads(reply.stdout)
        digest = run("register", source, "--output", plan)["plan"]
        data.write_bytes(canonical(dict(plan=digest, rows=[])))
        result = run("compare", plan, data, "--digest", digest)
        self.assertEqual(result["pending"], 20)
        self.assertFalse(result["windowClosed"])
        data.write_bytes(canonical(history()))
        self.assertEqual(run("outcomes", data)["confirmedPoints"], 2)


def history():
    row = observation(dict(root="extra/sample", configuration={}, revision="r1", arm="test"))
    entry = {k: row[k] for k in ("root", "revision", "scope", "receipts")}
    entry["receipts"].append(dict(at=450, event=dict(kind="attribution", source="lts", sequence=1,
        scope=row["scope"], evidence="credit", value="credited")))
    return dict(cutoff=500, rounds=[
        dict(id="first", started=200, ended=300, allowance=0.25, tokens=3000, contributions=[entry]),
        dict(id="empty", started=300, ended=350, allowance=0.25, tokens=1000, contributions=[])])


class OutcomeReplay(unittest.TestCase):
    def test_yield_and_unknown_costs_are_distinct(self):
        spec = history()
        result = outcomes(spec, 500)
        self.assertEqual(result["acceptedPerPercentagePoint"], 2)
        self.assertEqual(result["acceptedPer100kTokens"], 25)
        self.assertIsNone(result["duplicates"])
        for row in spec["rounds"]:
            row.update(duplicates=1, corrections=2, discardedTokens=10)
        result = outcomes(spec, 500)
        self.assertEqual((result["duplicates"], result["corrections"], result["discardedTokens"]), (2, 4, 20))
        self.assertFalse(result["changedSettings"])
        spec["rounds"][0]["tokens"] = None
        self.assertIsNone(outcomes(spec, 500)["acceptedPer100kTokens"])
        spec["rounds"][1]["discardedTokens"] = 1001
        with self.assertRaises(ConfigError):
            outcomes(spec, 500)

    def test_denominators_include_unsuccessful_work(self):
        result = outcomes(history(), 500)
        self.assertEqual(result["perPercentagePoint"], dict(confirmedClosures=2, confirmedPoints=4, points=4))
        self.assertEqual(result["per100kTokens"]["points"], 50)
        for cost in (None, 0):
            spec = history()
            for item in spec["rounds"]:
                item.update(allowance=cost, tokens=cost)
            result = outcomes(spec, 500)
            self.assertIsNone(result["perPercentagePoint"]["points"])
            self.assertIsNone(result["per100kTokens"]["confirmedClosures"])

    def test_credit_lag_withdrawal_and_explicit_zero(self):
        spec = history()
        entry = spec["rounds"][0]["contributions"][0]
        result = outcomes(dict(spec, cutoff=420), 500)
        self.assertEqual((result["confirmedClosures"], result["credited"], result["points"]), (1, 0, None))
        receipts = entry["receipts"]
        receipts.append(dict(at=490, event=dict(receipts[2]["event"], active=False)))
        receipts.append(dict(at=490, event=dict(receipts[4]["event"], sequence=2, value="withdrawn")))
        result = outcomes(spec, 500)
        self.assertEqual((result["confirmedClosures"], result["pendingAwards"]), (0, 1))
        receipts[3]["event"]["value"] = 0
        self.assertEqual(outcomes(spec, 500)["points"], 0)

    def test_single_root_multiple_contributions(self):
        spec = history()
        entries = spec["rounds"][0]["contributions"]
        other = history()["rounds"][0]["contributions"][0]
        entries.append(other)
        with self.assertRaises(ConfigError):
            outcomes(spec, 500)
        other["scope"].update(pr=8, path="reductions/sample.R1.lean")
        other["receipts"][0]["event"]["files"][0]["path"] = other["scope"]["path"]
        with self.assertRaises(ConfigError):
            outcomes(spec, 500)
        other["receipts"][3]["event"]["evidence"] = "distinct"
        result = outcomes(spec, 500)
        self.assertEqual((result["confirmedClosures"], result["points"]), (1, 4))
        other["receipts"].clear()
        result = outcomes(spec, 500)
        self.assertEqual((result["confirmedPoints"], result["points"]), (2, None))

    def test_reject_incomplete_scope_or_costs(self):
        for change in (dict(id="first"), dict(started=299), dict(allowance=True), dict(tokens=-1)):
            spec = history()
            spec["rounds"][1].update(change)
            with self.assertRaises(ConfigError):
                outcomes(spec, 500)
        spec = history()
        spec["rounds"][0]["contributions"][0]["root"] = "extra/other"
        with self.assertRaises(ConfigError):
            outcomes(spec, 500)
