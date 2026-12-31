from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from lts_research.research import proof_map as maps
from lts_research.config import ConfigError

ROOT = dict(target="example", revision="a"*40, statement="All cells have a label")
NODE = dict(id="edge", claim="Boundary cells have a label", assumptions="finite grid",
            author="alice", status="open")


class MapCase(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        (self.root/"vault").mkdir()
        self.v = 0

    def save(self, action, data):
        result = maps.run(self.root, {"storage": "vault"}, action, "grid", self.v or None, data)
        self.v = result["version"]
        return result

    def get(self, action="show", at=None):
        return maps.run(self.root, {"storage": "vault-read"}, action, "grid", at)


class Storage(MapCase):
    def test_reopen_stale_write_and_revise(self):
        self.save("create", ROOT)
        self.save("node", NODE)
        with self.assertRaises(ConfigError):
            maps.run(self.root, {"storage": "vault"}, "node", "grid", 1, NODE)
        self.save("revise", ROOT | dict(revision="b"*40))
        self.assertEqual(self.get()["state"]["nodes"], {})
        self.assertEqual(self.get(at=2)["state"]["nodes"]["edge"], NODE)
        self.assertEqual([r["version"] for r in self.get("history")], [1, 2, 3])

    def test_permissions_and_unverified_closure(self):
        for permission in ("none", "vault-read"):
            with self.assertRaises(ConfigError):
                maps.run(self.root, {"storage": permission}, "create", "grid", data=ROOT)
        self.assertEqual(list((self.root/"vault").iterdir()), [])
        self.save("create", ROOT)
        with self.assertRaises(ConfigError):
            self.save("node", NODE | dict(status="proved"))
        self.assertEqual(self.get()["version"], 1)


class Graph(MapCase):
    def setUp(self):
        super().setUp()
        self.save("create", ROOT)
        for k in ("edge", "inner"):
            self.save("node", NODE | dict(id=k, claim=k, status="candidate", reason="draft"))
        self.b = self.get("graph")["bindings"]

    def route(self, op, parent="root", children=("edge", "inner"), **kw):
        self.save("route", dict(id=parent, op=op, parent=parent, output=self.b[parent],
                                inputs={k: self.b[k] for k in children},
                                author="bob", bridge="join cases", **kw))

    def review(self, kind, key, reviewer="eve", decision="accept"):
        self.save("review", dict(graph=self.get("graph")["graph"], kind=kind, id=key,
                                 evidence="b"*64, reviewer=reviewer, decision=decision,
                                 rationale="checked all hypotheses"))

    def test_operators(self):
        for op in ("AND", "OR", "DEPENDS", "CASES"):
            self.route(op, **({"coverage": "boundary or interior"} if op == "CASES" else {}))
            self.review("node", "edge")
            self.assertFalse(self.get("graph")["rootReviewed"])
            self.review("route", "root")
            self.assertEqual(self.get("graph")["rootReviewed"], op == "OR")
            self.review("node", "inner")
            self.assertEqual(self.get("graph")["rootReviewed"], op != "DEPENDS")
            self.review("route", "root", decision="reject")
            self.assertFalse(self.get("graph")["rootReviewed"])

    def test_scope_and_cycle(self):
        with self.assertRaises(ConfigError):
            self.route("CASES")
        self.route("IMPLIES", "edge", ["inner"])
        with self.assertRaises(ConfigError):
            self.route("AND", "inner", ["edge"])
        with self.assertRaises(ConfigError):
            self.review("node", "inner", "alice")
        self.review("node", "inner")
        self.review("route", "edge")
        self.assertIn("edge", self.get("graph")["reviewed"])
        self.save("node", NODE | dict(id="inner", assumptions="smaller domain"))
        self.assertEqual(self.get("graph")["staleRoutes"], ["edge"])
        self.assertEqual(self.get("graph")["reviewed"], [])
        with self.assertRaises(ConfigError):
            self.review("route", "edge")
        with self.assertRaises(ConfigError):
            self.route("AND")


class Links(MapCase):
    def test_old_round_and_measured_zero(self):
        from tests.test_chat import TRY
        from lts_research.config import fingerprint
        from lts_research.ledger import canonical
        self.save("create", ROOT | dict(target=TRY["target"]))
        self.save("node", NODE)
        path = self.root/"vault/chat/20000101-grid.json"
        path.parent.mkdir()
        request = dict(round=path.stem, number=1, id="edge", binding=self.get("graph")["bindings"]["edge"],
                       work=fingerprint(TRY["report"]["work"]))
        progress = dict(routeSha256="a"*64, scopeSha256="b"*64, evidenceSha256=request["work"],
                        firstMissingBefore="e"*64, firstMissingAfter="e"*64, closed=[],
                        evidenceClass="bounded-example")
        second = dict(TRY, observation=dict(roles=dict(lead=dict(effect="continue")), proofProgress=progress))
        record = dict(closed=False, items=[TRY, second])
        path.write_bytes(canonical(record))
        with self.assertRaises(ConfigError):
            self.save("link", request)
        raw = canonical(record | dict(closed=True))
        path.write_bytes(raw)
        for bad in (dict(work="d"*64), dict(number=0), dict(round="../escape")):
            with self.assertRaises(ConfigError):
                self.save("link", request | bad)
        self.save("link", request)
        self.assertIsNone(self.get("progress")["observations"]["reportedClosed"])
        with self.assertRaises(ConfigError):
            self.save("link", request)
        self.save("link", request | dict(number=2))
        metrics = self.get("progress")["observations"]
        self.assertEqual((metrics["reportedClosed"], metrics["missing"]), (0, 1))
        self.assertFalse(self.get("graph")["rootReviewed"])
        self.save("node", NODE | dict(claim="new"))
        self.assertEqual(len(self.get("progress")["stale"]), 2)
        self.assertEqual(path.read_bytes(), raw)


class Costs(MapCase):
    def test_cache_and_unpriced_turn(self):
        from lts_research.evaluation import review_cost
        from unittest.mock import patch
        self.save("create", ROOT)
        turn = dict(turn="b"*64, id="root", binding=self.get("graph")["bindings"]["root"],
                    role="reducer", model="gpt-6.2-sol", effort="high", phase="initial",
                    input=100, cached=60, output=10, reasoning=8, durationMs=12)
        self.assertIsNone(self.get("costs")["total"]["estimatedCredits"])
        self.save("charge", turn)
        with self.assertRaises(ConfigError):
            self.save("charge", turn | dict(role="lead"))
        with self.assertRaises(ValueError):
            self.save("charge", turn | dict(turn="a"*64, cached=101))
        with self.assertRaises(ConfigError):
            self.save("charge", turn | dict(turn="a"*64, reasoning=11))
        expected = review_cost.estimate([turn])
        with patch.dict(review_cost.RATES, {}, clear=True):
            result = self.get("costs")["total"]
            self.assertEqual((result["net"], result["gross"], result["estimatedCredits"]), (50, 110, expected))
        self.save("charge", turn | dict(turn="c"*64, phase="retry", model=None, cached=None))
        result = self.get("costs")
        self.assertEqual(len(result["phase"]), 2)
        self.assertEqual(result["total"]["knownCredits"], expected)
        self.assertEqual(result["total"]["gross"], 220)
        for key in ("estimatedCredits", "net", "cacheRatio", "cached"):
            self.assertIsNone(result["total"][key])


class Dashboard(MapCase):
    def test_only_relevant_gaps_and_separate_checks(self):
        self.save("create", ROOT)
        self.save("node", NODE)
        self.save("node", NODE | dict(id="unrelated"))
        scope = self.get("graph")["bindings"]
        self.save("route", dict(id="main", parent="root", op="AND", inputs={"edge": scope["edge"]},
                                output=scope["root"], author="bob", bridge="transfer"))
        dashboard = self.get("dashboard")
        self.assertEqual(dashboard["gaps"], ["edge"])
        self.assertEqual(dashboard["bridges"], ["main"])
        record = dict(graph=dashboard["graph"], source="local-lean", artifact="a"*64, evidence="e"*64,
                      outcome="pass", scope="root")
        self.save("receipt", record)
        self.save("receipt", record | dict(source="official-ci", outcome="fail"))
        result = self.get("dashboard")
        self.assertEqual(len(result["recordedReceipts"]["a"*64]), 2)
        self.assertFalse(result["rootReviewed"])
        self.assertIsNone(result["official"])
        self.save("node", NODE | dict(claim="updated"))
        self.assertEqual(self.get("dashboard")["gaps"], ["root"])
        self.assertFalse(self.get("dashboard")["recordedReceipts"])


class History(MapCase):
    def test_all_or_nothing_and_disagreement(self):
        from lts_research.config import fingerprint
        self.save("create", ROOT)
        row = dict(root=fingerprint(ROOT), type="wiki", ref="one", revision="v1", id="edge",
                   claim=NODE["claim"], assumptions=NODE["assumptions"], kind="lemma", finding="reported")
        def source(record):
            return dict(sha256=fingerprint(record), extract=record)
        one = source(row)
        two = source(row | dict(type="review", kind="gap", finding="missing hypothesis"))
        route = dict(id="direct", parent="root", op="IMPLIES", children=["edge"], author="archivist",
                     bridge="check remainder")
        manifest = dict(root=ROOT, sources=[one, two], routes=[route])
        for bad in (one, dict(two, sha256="0"*64), source(row | dict(root="f"*64)),
                    source(row | dict(ref="two", assumptions="weaker"))):
            with self.assertRaises(ConfigError):
                self.save("reconstruct", manifest | dict(sources=[one, bad]))
            self.assertEqual(self.get()["state"]["nodes"], {})
        self.save("reconstruct", manifest)
        self.assertCountEqual(self.get("inventory")["byNode"]["edge"]["kinds"], ["lemma", "gap"])
        self.assertEqual(self.get("dashboard")["gaps"], ["edge"])
        self.assertFalse(self.get("graph")["reviewed"])
        self.save("node", NODE | dict(claim="stronger"))
        self.assertTrue(self.get("inventory")["byNode"]["edge"]["stale"])


class Panel(MapCase):
    def test_freeze_before_comparison(self):
        from lts_research.config import fingerprint
        self.save("create", ROOT)
        brief = self.get("brief")
        reports = [dict(role=role, digest=brief["digest"], actor="reader"+str(i), gap="root",
                        approach="route "+str(i), obstruction="missing label", test="boundary",
                        impact="covers all cells", nonce=str(i)*64)
                   for i, role in enumerate(brief["roles"])]
        for report in reports:
            with self.assertRaises(ConfigError):
                self.save("reveal", reports[0])
            seal = dict(role=report["role"], digest=brief["digest"], actor=report["actor"],
                        commitment=fingerprint(report))
            if report != reports[0]:
                with self.assertRaises(ConfigError):
                    self.save("seal", seal | dict(actor=reports[0]["actor"]))
            self.save("seal", seal)
        with self.assertRaises(ConfigError):
            self.save("reveal", reports[0] | dict(test="changed"))
        for report in reports:
            self.assertIsNone(self.get("panel")["assessments"])
            self.assertEqual(self.get("brief"), brief | dict(version=self.v))
            self.save("reveal", report)
        self.assertEqual(self.get("panel")["byGap"]["root"], brief["roles"])
        self.assertIsNone(self.get("panel")["selected"])
        self.save("node", NODE)
        self.assertFalse(self.get("panel")["complete"])
