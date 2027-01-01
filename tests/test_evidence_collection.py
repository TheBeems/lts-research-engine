import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lts_research.lts import evidence as collector
from lts_research.research import assignment as managed
from lts_research import project
from lts_research.cli import parser
from lts_research.config import ConfigError, parse
from lts_research.ledger import canonical
from lts_research.lts.public_evidence import DESK, WIKI, PublicEvidence, WikiDossierIncomplete, WikiOffline
from lts_research.store import Store

MAIN = "a" * 40
FC = "b" * 40
KEY = "catalogue/example/R1/H1"
REDUCTION = "reductions/example.R1.lean"
REDUCTION_SOURCE = """namespace OMA.R_example_R1
def H1 : Prop := True
def H2 : Prop := True
theorem main : H1 → H2 → True := by simp
end OMA.R_example_R1
"""


class GitHub:
    def __init__(self, *, drift=False):
        self.pins = 0
        self.drift = drift

    def revision(self):
        self.pins += 1
        return FC if self.drift and self.pins > 1 else MAIN

    def tree(self, revision):
        assert revision == MAIN
        return {key: MAIN for key in ["data/catalog.json", REDUCTION, "proofs/example.R1.H2.lean"]}

    def source(self, revision, path):
        assert revision == MAIN
        if path == REDUCTION:
            return REDUCTION_SOURCE
        assert path == "data/catalog.json"
        return json.dumps(dict(meta=dict(total=1, upstreamCommit=FC), problems=[
            dict(id="example", decl="Example.tiny", lean="theorem tiny : True",
                 module="Example", file="Example.lean", kind="warmup")]))

    def catalogue_source(self, revision, path):
        assert (revision, path) == (FC, "Example.lean")
        return "theorem tiny : True := by trivial"

    def pulls(self, revision, *, path):
        assert revision == MAIN
        return []


class Sources:
    def __init__(self, *, held=False, conflict=False):
        self.held, self.conflict = held, conflict
        self.queries = []

    def guides(self, subject):
        assert subject == "math"
        return dict(protocol="guide", wiki="guide")

    def revision(self):
        return MAIN, "build"

    def atlas(self):
        return [dict(problemId="example", node="example.R1.H1", proof=None, nodeStatement="True")]

    def dossier(self, root):
        assert root == "example"
        return dict(files=[
            dict(path=REDUCTION, dir="reductions", skipped=0, node="example.R1"),
            dict(path="proofs/example.R1.H2.lean", dir="proofs", skipped=0, node="example.R1.H2")],
            decls=[dict(name="OMA.R_example_R1."+name, file=REDUCTION, signature=signature)
                   for name, signature in [("main", "H1 → H2 → True"), ("H1", "True"), ("H2", "True")]])

    def frontier(self, root):
        assert root == "example"
        return dict(disproved=False, settled=False, leaves=[
            dict(node="example.R1.H1", ready=self.held, claim=None)])

    def board(self, node, revision):
        assert node in ("example", "example.R1.H1") and revision == MAIN
        matches = [dict(id=1, note=f"TAKING: {node}")] if self.conflict else []
        return dict(revision=MAIN, complete=True, matches=matches, notes=[])

    def previous(self, problem):
        self.queries.append(problem)
        return dict(pages=[{"text": "No recorded attempts"}], coverage="unconfirmed")

    def problem(self, node):
        return dict(id=node, proofFile=f"proofs/{node}.lean", solution=None, liveAgents=0)

    def lemmas(self, query):
        self.queries.append(query)
        return dict(hits=[], hasMore=False)


class Collection(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        project.initialize(self.root, True)
        with Store(project.settings(self.root)) as db:
            self.run_data = db.bind({})
        self.dest = self.root / "workspace/current.json"

    def collect(self, public=None, github=None, **options):
        return collector.prepare(self.root, self.run_data,
                                 public=public or Sources(), github=github or GitHub(), **options)

    def test_exact_packet_and_pinned_tree(self):
        sources = Sources()
        result = self.collect(public=sources, target="example.R1.H1")
        self.assertEqual((result["status"], result["target"], result["obligations"]), ("prepared", KEY, []))
        packet = parse(self.dest.read_bytes())
        graph = collector.Graph(packet["snapshot"])
        for alias in (KEY, "example.R1.H1", "proofs/example.R1.H1.lean", "OMA.R_example_R1.H1"):
            self.assertEqual(managed.resolve(graph, alias), KEY)
        tree = packet["snapshot"]["pages"][0]["rows"]
        self.assertEqual([row["status"] for row in tree], ["open", "reduced", "open", "proved"])
        self.assertEqual(packet["assumptions"][KEY], "True")
        self.assertEqual(sources.queries, ["example.R1.H1", "example", "example.R1.H1"])
        decision, review = managed.choose(self.root, self.run_data, None, packet)
        self.assertEqual(decision["target"], KEY)
        self.assertFalse(review["firstTest"]["verified"])

    def test_discovery_packet_in_memory(self):
        result = self.collect(stage=False)
        self.assertEqual(result["target"], KEY)
        self.assertEqual(result["packet"]["candidateOrder"], [KEY])
        self.assertFalse(self.dest.exists())

    def test_search_coverage_bound_to_exact_path(self):
        packet = self.collect(stage=False)["packet"]
        coverage = packet["inventories"][KEY]["coverage"]
        self.assertEqual(coverage["node"], "example.R1.H1")
        self.assertFalse(coverage["exhaustive"])
        coverage["node"] = "example.R1.H2"
        with self.assertRaisesRegex(ConfigError, "coverage"):
            managed.choose(self.root, self.run_data, None, packet)

    def test_closed_pr_handoff_includes_source_author_and_review(self):
        from lts_research.lts.verification import UPSTREAM
        github = GitHub()
        path = "proofs/example.R1.H1.lean"
        github.pulls = lambda rev, **kwargs: [dict(number=12, base="main", state="closed", head=FC, filesHead=FC,
            baseSha=MAIN, filesBase=MAIN, changed=1, files=[dict(filename=path, status="added")])]
        source = github.source
        github.source = lambda rev, name: "prior lemma" if (rev, name) == (FC, path) else source(rev, name)
        def read(route):
            if route == "pulls/12":
                return dict(number=12, state="closed", head=dict(sha=FC), base=dict(repo=dict(full_name=UPSTREAM)),
                            user=dict(login="contributor"), body="prior proposal")
            return [dict(user=dict(login="reader"), body=route)]
        github.read = read
        result = self.collect(github=github, target=KEY, stage=False)
        item, = result["publicEvidence"]["coordination"]["priorWork"]
        self.assertEqual((item["author"], item["proposedFile"]), ("contributor", "prior lemma"))
        self.assertEqual([row["stream"] for row in item["discussion"]],
                         ["issues/12/comments", "pulls/12/reviews", "pulls/12/comments"])
        github.read = lambda route: read(route) if route == "pulls/12" else [{}]*100
        result = self.collect(github=github, target=KEY, stage=False)
        self.assertIsNone(result["publicEvidence"]["coordination"]["priorWork"])

    def test_confirm_compares_content_instead_of_build_stamp(self):
        for changes, expected in [({"proofs/other.lean"}, "prepared"),
                                  ({"proofs/example.R1.H2.lean"}, "blocked")]:
            github, public = GitHub(drift=True), Sources()
            github.problem_changes = lambda old, new: changes
            public.revision = iter([(MAIN, "build"), (MAIN, "rebuilt")]).__next__
            result = self.collect(public, github, target=KEY, stage=False)
            self.assertEqual(result["status"], expected)

    def test_wiki_outage_requires_complete_catalogue_root_and_marks_private(self):
        public, github = Sources(), GitHub()
        public.revision = unittest.mock.Mock(side_effect=collector.WikiOffline())
        self.assertEqual(self.collect(public, github, stage=False)["status"], "blocked")
        github.tree = lambda revision: {"data/catalog.json": MAIN}
        result = self.collect(public, github, target="example", stage=False)
        self.assertTrue(result["publicEvidence"]["wikiUnavailable"])
        self.assertTrue(result["publicEvidence"]["lemmaSearchHasMore"])
        self.assertFalse(public.queries)

    def test_wiki_lag_only_for_other_problems(self):
        public, github = Sources(), GitHub()
        public.revision = lambda: (FC, "old")
        original = github.tree(MAIN)
        path = "proofs/other.lean"
        github.tree = lambda rev: {**original, path: MAIN}
        github.problem_changes = lambda old, new: {path}
        self.assertEqual(self.collect(public, github, target=KEY)["target"], KEY)
        for path in ("proofs/example.R1.H2.lean", "reductions/example.R1.lean"):
            result = self.collect(public, github, target=KEY)
            self.assertEqual(result["status"], "blocked")
            self.assertIn("Wiki behind on this problem.", result["rejected"][0]["reasons"])
        path = "statements/other.lean"
        result = self.collect(public, github, target="extra/other")
        self.assertEqual(result["status"], "blocked")
        self.assertIn("Wiki behind on this problem.", result["rejected"][0]["reasons"])

    def test_unavailable_dossier_is_local_to_discovery_candidate(self):
        from tests.test_statements import Sources as Both, PATH
        with patch.object(Both, "dossier", side_effect=ConfigError("Incomplete Wiki problem dossier.")):
            result = self.collect(Both(), stage=False, mixed=True)
            self.assertEqual(result["target"], PATH[:-5])
            self.assertIn("Incomplete Wiki problem dossier.", result["rejected"][0]["reasons"])
            self.assertNotIn(KEY, result["packet"]["inventories"])
            with self.assertRaisesRegex(ConfigError, "Incomplete Wiki"):
                self.collect(Both(), target=KEY)
        self.assertFalse(self.dest.exists())

    def test_changed_reusable_lemma_blocks_dependent_candidate(self):
        public, github = Sources(), GitHub()
        public.revision = lambda: (FC, "old")
        path = "proofs/other.lean"
        original = github.tree(MAIN)
        github.tree = lambda rev: {**original, path: MAIN}
        github.problem_changes = lambda old, new: {path}
        hit = dict(id=1, name="helper", signature="True", file=path, status="proved", private=False)
        public.lemmas = lambda query: dict(hits=[hit], hasMore=False)
        public.declaration = lambda key: hit
        with self.assertRaisesRegex(ConfigError, "reusable lemma"):
            self.collect(public, github, target=KEY)
        self.assertFalse(self.dest.exists())

    def test_problem_search_failure_keeps_independent_candidates(self):
        from tests.test_statements import Sources as Both, PATH
        github = GitHub()
        def scoped(revision, *, path):
            if path == "proofs/example.R1.H1.lean":
                raise ConfigError("Incomplete problem search.")
            return []
        github.pulls = scoped
        result = self.collect(Both(), github, mixed=True, stage=False)
        self.assertEqual(result["target"], PATH[:-5])
        self.assertEqual(result["rejected"][0]["target"], KEY)
        self.assertNotIn(KEY, result["packet"]["inventories"])
        self.assertEqual(self.collect(github=github, target=KEY)["status"], "blocked")
        self.assertFalse(self.dest.exists())
        github.drift = True
        github.pins = 0
        with self.assertRaisesRegex(ConfigError, "changed during"):
            self.collect(Both(), github, mixed=True, stage=False)

    def test_next_proof_after_incomplete_search(self):
        github = GitHub()
        self.run_data["searchStrategy"] = "quick-wins"
        with patch.object(github, "pulls", side_effect=[ConfigError("Too many hits."), []]):
            result = self.collect(github=github, stage=False)
        self.assertEqual(result["target"], KEY)
        self.assertEqual(result["rejected"][0]["target"], "catalogue/example")
        self.assertEqual(result["packet"]["candidateOrder"], [KEY])

    def test_quick_wins_preserves_catalogue_order(self):
        """LTS risk: local ranking changes the assigned catalogue order."""
        from types import SimpleNamespace
        known = SimpleNamespace(index={"short", "long"}, rows=[
            dict(id="short", text="A", status="known"), dict(id="long", text="More", status="warmup")])
        self.run_data["searchStrategy"] = "quick-wins"
        self.run_data["missingInputs"] = []
        def order(*paths):
            return [n for _, n in collector.candidate_pool(self.run_data, [], known, dict.fromkeys(paths), set())]
        self.assertEqual(order("reductions/short.R2.lean"), ["short", "long"])
        self.assertEqual(order("reductions/shorter.R2.lean"), ["short", "long"])
        self.assertEqual(order("proofs/long.lean"), ["short"])

    def test_quick_wins_skips_only_strictly_lower_tier(self):
        public, github = Sources(), GitHub()
        self.run_data["searchStrategy"] = "quick-wins"
        self.run_data["missingInputs"] = []
        with patch.object(collector, "CAP", 1), patch.object(public, "atlas", wraps=public.atlas) as atlas:
            result = self.collect(public, github, stage=False)
            self.assertEqual(result["target"], "catalogue/example")
            self.assertTrue(result["catalogueOnly"])
            atlas.assert_not_called()
            result = self.collect(public, github, stage=False, exclude={"catalogue/example"})
            self.assertEqual(result["target"], KEY)
            atlas.assert_called_once()

    def test_mixed_screening_scopes_each_inventory_and_respects_both_exclusions(self):
        from tests.test_statements import Sources as Both, PATH
        github = GitHub()
        with patch.object(github, "pulls", wraps=github.pulls) as inventory:
            result = self.collect(Both(), github, mixed=True, stage=False)
            self.assertEqual([c.kwargs["path"] for c in inventory.call_args_list],
                             ["proofs/example.R1.H1.lean", PATH])
            self.assertTrue(all(c.args == (MAIN,) for c in inventory.call_args_list))
        self.assertEqual(result["status"], "choice")
        proof, statement = (result["options"][kind] for kind in ("proof", "statement"))
        self.assertEqual((proof["target"], statement["target"]), (KEY, PATH[:-5]))
        self.assertEqual(proof["packet"]["observedAt"], statement["packet"]["observedAt"])
        self.assertFalse(self.dest.exists())
        with patch.object(github, "pulls", side_effect=AssertionError("No candidate")):
            result = self.collect(Both(), github, mixed=True, stage=False, exclude={KEY, PATH[:-5]})
        self.assertEqual(result["status"], "blocked")

    def test_incomplete_or_busy_pool_cannot_win_comparison(self):
        from tests.test_statements import Sources as Both
        public = Both()
        with patch.object(public, "json", return_value=dict(total=1, items=[])):
            result = self.collect(public, stage=False, mixed=True)
            self.assertEqual(result["selection"]["kind"], "proof")
            self.assertIn("incomplete", result["selection"]["reason"])
        with patch.object(public, "atlas", side_effect=ConfigError("unavailable")):
            result = self.collect(public, stage=False, mixed=True)
            self.assertEqual(result["selection"]["kind"], "statement")
        public.answered = 1
        result = self.collect(public, stage=False, mixed=True)
        self.assertEqual(result["target"], KEY)
        self.assertTrue(result["rejected"])
        result = self.collect(Both(held=True), stage=False, mixed=True)
        self.assertEqual(result["selection"]["kind"], "statement")
        self.assertIn("held-wiki", result["rejected"][0]["reasons"])

    def test_mixed_mode_preserves_pins_and_explicit_requests(self):
        from tests.test_statements import Sources as Both
        with self.assertRaisesRegex(ConfigError, "changed|Refresh"):
            self.collect(Both(), GitHub(drift=True), stage=False, mixed=True)
        with self.assertRaisesRegex(ConfigError, "unassigned"):
            self.collect(Both(), target=KEY, stage=False, mixed=True)
        with patch.object(Both, "json", side_effect=AssertionError("Unexpected statement discovery")):
            self.assertEqual(self.collect(Both(), target=KEY, stage=False)["target"], KEY)
            self.assertEqual(self.collect(Both(), stage=False, origin="wiki-reuse")["status"], "held")
        self.assertFalse(self.dest.exists())

    def test_short_window_does_not_spend_time_paging_incomplete_pool(self):
        from lts_research.lts.statement_sources import candidates
        with patch("lts_research.lts.public_evidence.monotonic", return_value=100):
            source = PublicEvidence(dict(network=True), lambda *_: canonical(dict(total=8000)), interval=3)
            source.limit(30)
            with self.assertRaisesRegex(ConfigError, "Insufficient discovery time"):
                candidates(source, ())

    def test_missing_statement_history_leaves_proof_available(self):
        from tests.test_statements import Sources as Both, NAME
        public = Both()
        previous = public.previous

        def read(node):
            if node == NAME:
                raise ConfigError("Unavailable")
            return previous(node)

        with patch.object(public, "previous", read):
            result = self.collect(public, stage=False, mixed=True)
        self.assertEqual(result["target"], KEY)
        self.assertIn("history", result["selection"]["reason"])

    def test_wiki_cannot_replace_the_pinned_assumptions(self):
        source = Sources()
        dossier = source.dossier("example")
        for row in dossier["decls"]:
            row["signature"] = "False"
        with patch.object(source, "dossier", return_value=dossier):
            self.collect(public=source, target=KEY)
        packet = parse(self.dest.read_bytes())
        graph = collector.Graph(packet["snapshot"])
        self.assertEqual(graph.rows[KEY]["statement"], "True")
        self.assertEqual(packet["assumptions"][KEY], "True")
        self.assertEqual(graph.rows["catalogue/example/R1"]["statement"], "H1 → H2 → True")

    def test_wiki_and_pinned_helper_namespace_use_exact_registered_body(self):
        helper = ("namespace OMA.Auxiliary\ntheorem checksum : True := by trivial\n"
                  "end OMA.Auxiliary\n")
        with patch(__name__ + ".REDUCTION_SOURCE", helper + REDUCTION_SOURCE):
            self.collect(target=KEY)
        graph = collector.Graph(parse(self.dest.read_bytes())["snapshot"])
        self.assertEqual(graph.rows[KEY]["statement"], "True")
        self.assertEqual(graph.rows[KEY]["declaration"], "OMA.R_example_R1.H1")

    def test_wiki_qualified_declaration_alias_does_not_override_registry(self):
        source = Sources()
        dossier = source.dossier("example")
        dossier["decls"][1]["name"] = "Other.H1"
        with patch.object(source, "dossier", return_value=dossier), self.assertRaises(ConfigError):
            self.collect(public=source, target=KEY)
        self.assertFalse(self.dest.exists())

    def test_ambiguous_source_blocks_staging(self):
        bad = REDUCTION_SOURCE.replace("def H2", "def other : Prop := False\ndef H2")
        with patch(__name__ + ".REDUCTION_SOURCE", bad), self.assertRaisesRegex(ConfigError, "boundary"):
            self.collect(target=KEY)
        self.assertFalse(self.dest.exists())

    def test_exact_conflict_and_held_stay_blocked(self):
        for sources, reason in [(Sources(held=True), "held-wiki"), (Sources(conflict=True), "desk-review-required")]:
            result = self.collect(public=sources, target=KEY)
            self.assertEqual(result["status"], "blocked")
            self.assertIn(reason, result["rejected"][0]["reasons"])
            self.assertFalse(self.dest.exists())

    def test_explicit_wiki_assignment_never_reads_or_stages(self):
        opts = parser().parse_args(["prepare", "--target", KEY, "--origin", "wiki-frontier"])
        with patch.object(Sources, "guides", side_effect=AssertionError("unexpected network read")):
            result = self.collect(origin=opts.origin, target=opts.target)
        self.assertEqual((result["status"], result["origin"]), ("held", "wiki-frontier"))
        self.assertFalse(self.dest.exists())

    def test_changed_main_leaves_existing_packet_alone(self):
        self.dest.write_bytes(b"existing")
        with self.assertRaisesRegex(ConfigError, "changed during"):
            self.collect(github=GitHub(drift=True), target=KEY)
        self.assertEqual(self.dest.read_bytes(), b"existing")

    def test_access_denial_precedes_public_collection(self):
        self.run_data["permissions"]["network"] = False
        with patch.object(Sources, "guides", side_effect=AssertionError("unexpected network read")):
            with self.assertRaises(ConfigError):
                self.collect(target=KEY)

    def test_incomplete_atlas_stops_at_page(self):
        def read(host, path):
            self.assertEqual(host, WIKI)
            self.assertIn("offset=0", path)
            return canonical(dict(items=[], offset=0, total=100, hasMore=True))
        public = PublicEvidence(self.run_data["permissions"], read, interval=0)
        with self.assertRaisesRegex(ConfigError, "Incomplete Wiki page"):
            public.atlas()

    def test_board_identity_and_watermark(self):
        def read(host, path):
            self.assertEqual(host, DESK)
            notes = [{"id": 8, "note": "DEAD END: prior idea"}] if "since=0" in path else []
            return canonical(dict(problem="example", boardEnabled=False, notes=notes, last_note=8))
        public = PublicEvidence(self.run_data["permissions"], read, interval=0)
        self.assertEqual(public.board("example", MAIN)["matches"], [])
        with self.assertRaisesRegex(ConfigError, "Incomplete desk response"):
            public.board("another", MAIN)

    def test_dossier_truncation_requires_coherent_counts_and_exact_identity(self):
        complete = dict(problem={"id": "example"}, files=[{"path": "a"}],
                        totalFiles=1, decls=[{"id": 1, "name": "A", "problemId": "example"}],
                        totalDecls=1)
        def read(host, path):
            self.assertEqual(host, WIKI)
            if path == "/api/problem/example":
                return canonical(response)
            self.assertEqual(path, "/api/problem/example/decls?offset=0&limit=200")
            raise WikiOffline("Wiki page unavailable.")
        public = PublicEvidence(self.run_data["permissions"], read, interval=0)
        response = complete
        self.assertEqual(public.dossier("example"), complete)
        response = dict(complete, totalDecls=2)
        with self.assertRaises(WikiOffline):
            public.dossier("example")
        for response in (dict(complete, problem={"id": "other"}, totalFiles=2),
                         dict(complete, totalFiles=0), dict(complete, totalFiles=1.0),
                         dict(complete, totalFiles=2, totalDecls=0),
                         dict(complete, files=[None], totalFiles=2)):
            current = PublicEvidence(self.run_data["permissions"], read, interval=0)
            with self.assertRaises(ConfigError) as error:
                current.dossier("example")
            self.assertNotIsInstance(error.exception, WikiOffline)

    def test_dossier_fetches_both_complete_paged_sections(self):
        files = [dict(path=f"reductions/example.R{i}.lean") for i in range(1, 240)]
        decls = [dict(id=i, name=f"Example.H{i}", problemId="example") for i in range(1, 440)]
        preview = dict(problem={"id": "example"}, files=files[:100], totalFiles=len(files),
                       decls=decls[:100], totalDecls=len(decls), progress={"open": 3})
        expected_calls = ["/api/problem/example", "/api/problem/example/files?offset=0&limit=200",
                          "/api/problem/example/files?offset=200&limit=200",
                          "/api/problem/example/decls?offset=0&limit=200",
                          "/api/problem/example/decls?offset=200&limit=200",
                          "/api/problem/example/decls?offset=400&limit=200"]
        calls = []
        def read(host, path):
            self.assertEqual(host, WIKI)
            calls.append(path)
            if path == expected_calls[0]:
                return canonical(preview)
            kind = "files" if "/files?" in path else "decls"
            source = files if kind == "files" else decls
            offset = int(path.split("offset=")[1].split("&")[0])
            return canonical({kind: source[offset:offset+200], "offset": offset, "limit": 200,
                              "total": len(source), "hasMore": offset+200 < len(source)})
        source = PublicEvidence(self.run_data["permissions"], read, interval=0)
        self.assertEqual(source.dossier("example"),
                         dict(preview, files=files, decls=decls))
        self.assertEqual(calls, expected_calls)

    def test_dossier_pagination_fails_closed_on_invalid_or_changed_pages(self):
        decls = [dict(id=i, name=f"H{i}", problemId="example") for i in range(1, 204)]
        preview = dict(problem={"id": "example"}, files=[], totalFiles=0,
                       decls=decls[:2], totalDecls=len(decls))
        first = dict(decls=decls[:200], offset=0, limit=200, total=len(decls), hasMore=True)
        last = dict(decls=decls[200:], offset=200, limit=200, total=len(decls), hasMore=False)
        cases = [
            (dict(first, offset=False), last),
            (dict(first, limit=100), last),
            (dict(first, total=len(decls)+1), last),
            (dict(first, hasMore=1), last),
            (dict(first, hasMore=False), last),
            (dict(first, decls=decls[:199]), last),
            (dict(first, decls=[dict(decls[0], problemId="wrong")] + decls[1:200]), last),
            (dict(first, decls=[dict(decls[0], id=0)] + decls[1:200]), last),
            (dict(first, decls=[dict(decls[0], name="different")] + decls[1:200]), last),
            (first, dict(last, decls=[decls[0]] + decls[201:])),
            (first, dict(last, offset=201)),
            (first, dict(last, hasMore=True)),
        ]
        for page1, page2 in cases:
            with self.subTest(page1=page1.get("offset"), page2=page2.get("offset")):
                def read(host, path):
                    if path == "/api/problem/example":
                        return canonical(preview)
                    return canonical(page1 if "offset=0" in path else page2)
                source = PublicEvidence(self.run_data["permissions"], read, interval=0)
                with self.assertRaises(ConfigError) as error:
                    source.dossier("example")
                self.assertNotIsInstance(error.exception, WikiOffline)

    def test_dossier_rejects_nonobject_page(self):
        preview = dict(problem={"id": "example"}, files=[], totalFiles=0,
                       decls=[], totalDecls=1)
        for page in (None, [], "not an object", True):
            with self.subTest(page=page):
                def read(host, path):
                    return canonical(preview if path == "/api/problem/example" else page)
                source = PublicEvidence(self.run_data["permissions"], read, interval=0)
                with self.assertRaisesRegex(ConfigError, "Invalid Wiki dossier page object.") as error:
                    source.dossier("example")
                self.assertNotIsInstance(error.exception, WikiOffline)

    def test_dossier_bounds_before_page_reads(self):
        def read(host, path):
            self.assertEqual(path, "/api/problem/example")
            return canonical(dict(problem={"id": "example"}, files=[], totalFiles=50_001,
                                  decls=[], totalDecls=0))
        source = PublicEvidence(self.run_data["permissions"], read, interval=0)
        with self.assertRaisesRegex(WikiOffline, "bounded capture"):
            source.dossier("example")

    def test_problem_pages_preserve_exact_steps(self):
        requests = []

        def read(host, path):
            self.assertEqual(host, DESK)
            requests.append(path)
            if len(requests) == 1:
                return canonical(dict(id="example", stepsTotal=2, steps=[{"id": "stepA"}],
                                      steps_next="/api/problems/example?steps_offset=1"))
            return canonical(dict(id="example", stepsTotal=2, steps=[{"id": "stepB"}], steps_next=None))

        source = PublicEvidence(self.run_data["permissions"], read, interval=0)
        self.assertEqual(source.problem("example")["steps"], [{"id": "stepA"}, {"id": "stepB"}])
        self.assertEqual(requests[1], "/api/problems/example?steps_offset=1")


class ExactDeskLeaf(unittest.TestCase):
    setUp = Collection.setUp
    collect = Collection.collect
    def test_exact_extra_leaf_binds_desk_and_git_without_wiki(self):
        result = self.collect(self.desk(), self.pinned(), target=self.key, stage=False)
        self.assertEqual(result["status"], "prepared")
        binding = result["publicEvidence"]["declarationBinding"]
        self.assertEqual((binding["path"], binding["declaration"], binding["node"]),
                         (self.reduction, "OMA.R_sample_R1.H2", "sample.R1.H2"))
        self.assertTrue(result["publicEvidence"]["wikiUnavailable"])
        self.assertFalse(result["packet"]["inventories"][self.key]["coverage"]["exhaustive"])
        self.assertIn("extra/sample/R1/H1", result["obligations"])
        self.assertFalse(self.dest.exists())

    def explicit_desk(self, *, root_override=None, board_override=None, guide=None, **step):
        from tests.test_automatic import GUIDE
        public = self.desk(**step)
        live_leaf = public.problem
        def problem(node):
            if node == "sample":
                return dict(id=node, proofFile="proofs/sample.lean", kind="open", solution=None,
                            stepsTotal=1, steps=[{"id": "sample.R1.H2"}], liveAgents=0) | (root_override or {})
            self.assertEqual(node, "sample.R1.H2")
            return live_leaf(node)
        public.problem = unittest.mock.Mock(side_effect=problem)
        public.board = unittest.mock.Mock(side_effect=lambda node, rev:
            dict(revision=rev, complete=True, matches=[], notes=[], board=None) |
            ((board_override or {}).get(node, {})))
        public.guides = unittest.mock.Mock(return_value={"protocol": GUIDE if guide is None else guide, "wiki":"wiki"})
        for name in ("revision", "atlas", "declaration"):
            setattr(public, name, unittest.mock.Mock(side_effect=AssertionError("Unexpected Wiki read: "+name)))
        public.dossier=unittest.mock.Mock(return_value=dict(problem=dict(id="sample"),files=[],decls=[],totalFiles=0,totalDecls=0))
        public.frontier=unittest.mock.Mock(return_value=dict(problemId="sample",settled=False,disproved=False,leaves=[]))
        public.previous=unittest.mock.Mock(return_value=dict(pages=[],coverage="structured"))
        public.lemmas=unittest.mock.Mock(return_value=dict(hits=[],hasMore=False))
        return public

    def checked_explicit(self, public=None, github=None, **options):
        from lts_research.lts import delivery_session as automatic
        from tests.test_automatic import GUIDE
        with patch.object(automatic, "GUIDES", dict(protocol=automatic.guide_digest("protocol", GUIDE), wiki=automatic.guide_digest("wiki","wiki"))):
            return self.collect(public or self.explicit_desk(), github or self.pinned(),
                                target=self.key, desk_only=True, **options)

    def test_explicit_desk_only_reads_advisory_without_pinning_wiki_and_binds_exact_packet(self):
        from lts_research.research import dot_mode
        from time import time
        public = self.explicit_desk()
        result = self.checked_explicit(public, stage=False)
        self.assertEqual(result["status"], "prepared")
        context, packet = result["publicEvidence"], result["packet"]
        self.assertEqual((packet["deskOnly"], context["deskOnly"], context["wikiUnpinned"]), (self.key,self.key,True))
        self.assertIsNone(context["wiki"])
        self.assertFalse(context["wikiUnavailable"])
        self.assertFalse(context["wikiGuideOffline"])
        self.assertTrue(context["researchOnly"])
        self.assertEqual(context["lemmaCoverage"], "advisory-unpinned")
        self.assertFalse(context["lemmaSearchHasMore"])
        self.assertIsNone(result["public"]["lemmaCount"])
        self.assertEqual(context["declarationBinding"]["scope"], "complete-extra-lineage")
        self.assertEqual(set(context["declarationBinding"]["dependencies"]), {"statements/sample.lean",self.reduction})
        public.guides.assert_called_once_with("math", desk_only=True)
        for method in ("revision","atlas","declaration"):
            getattr(public, method).assert_not_called()
        public.dossier.assert_called_once_with("sample",preview_only=True)
        public.frontier.assert_called_once_with("sample")
        public.lemmas.assert_called_once_with("sample.R1.H2")
        self.assertEqual([c.args[0] for c in public.previous.call_args_list],["sample","sample.R1.H2"])
        self.assertEqual(packet["wikiAdvisory"],context["wikiAdvisory"])
        self.assertIsNotNone(managed.choose(self.root, self.run_data, self.key, packet)[0])
        with self.assertRaises(ConfigError):
            managed.choose(self.root, self.run_data, None, packet)
        self.dest.write_bytes(canonical(packet))
        self.assertEqual(dot_mode.select(self.root, self.run_data, "workspace/current.json", [self.key], time())["target"],self.key)
        with self.assertRaises(ConfigError):
            dot_mode.select(self.root, self.run_data, "workspace/current.json", [self.key, "extra/sample/R1/H1"], time())

    def null_metadata_preview(self):
        return dict(problem=None,
                    files=[dict(path="statements/sample.lean", dir="statements", node="sample"),
                           dict(path="proofs/sample.R1.H1.lean", dir="proofs", node="sample.R1.H1")],
                    decls=[dict(id=1, problemId="sample", file="statements/sample.lean"),
                           dict(id=2, problemId="sample", file="proofs/sample.R1.H1.lean", status="proved")],
                    totalFiles=2, totalDecls=2, progress=dict(closed=False))

    def provider_for_preview(self, preview):
        def read(host, path):
            self.assertEqual((host, path), (WIKI, "/api/problem/sample"))
            return canonical(preview)
        return PublicEvidence(self.run_data["permissions"], read, interval=0)

    def test_null_metadata_dossier_remains_partial_in_explicit_private_preparation(self):
        preview = self.null_metadata_preview()
        provider = self.provider_for_preview(preview)
        # Ordinary/pinned use still requires the real root metadata record.
        with self.assertRaisesRegex(ConfigError, "Wrong Wiki problem"):
            provider.dossier("sample")
        self.assertEqual(provider.dossier("sample", preview_only=True), preview)
        p = self.explicit_desk()
        p.dossier = provider.dossier
        result = self.checked_explicit(p, stage=False)
        context, packet = result["publicEvidence"], result["packet"]
        self.assertEqual(result["status"], "prepared")
        self.assertEqual(context["wikiAdvisory"]["problem"], dict(status="partial",files=2,declarations=2))
        self.assertFalse(context["wikiUnavailable"])
        self.assertEqual(context["wikiAdvisory"], packet["wikiAdvisory"])
        self.assertTrue(packet["researchOnly"])
        self.assertEqual(packet["protocolReporting"], "review-required")
        p.frontier.assert_called_once_with("sample")
        self.assertEqual([c.args[0] for c in p.previous.call_args_list], ["sample", "sample.R1.H2"])
        p.lemmas.assert_called_once_with("sample.R1.H2")

    def test_null_metadata_immediate_reduction_is_exact_subject_witness_only(self):
        from copy import deepcopy
        preview = self.null_metadata_preview()
        # A bounded dossier may retain the immediate reduction while the
        # root statement is missing from both preview lists.
        preview["files"][0] = dict(path="reductions/sample.R1.lean", dir="reductions",
                                   node="sample.R1")
        preview["decls"][0] = dict(id=1, problemId="sample", file="reductions/sample.R1.lean")
        provider = self.provider_for_preview(preview)
        with self.assertRaisesRegex(ConfigError, "Wrong Wiki problem"):
            provider.dossier("sample")
        p = self.explicit_desk()
        p.dossier = provider.dossier
        result = self.checked_explicit(p, stage=False)
        self.assertEqual(result["status"], "prepared")
        self.assertTrue(result["packet"]["researchOnly"])
        self.assertEqual(result["packet"]["protocolReporting"], "review-required")
        self.assertEqual(result["publicEvidence"]["wikiAdvisory"]["problem"],
                         dict(status="partial", files=2, declarations=2))
        self.assertFalse(result["publicEvidence"]["wikiUnavailable"])
        # A related but non-exact subject, or an exact subject attributed to
        # only a deeper reduction, does not identify the immediate root.
        for change in (
            lambda d: d["decls"][0].update(problemId="sample.R1.H1"),
            lambda d: (d["files"][0].update(path="reductions/sample.R1.H1.R1.lean",
                                           node="sample.R1.H1.R1"),
                       d["decls"][0].update(file="reductions/sample.R1.H1.R1.lean")),
        ):
            with self.subTest(change=change):
                response = deepcopy(preview)
                change(response)
                with self.assertRaisesRegex(ConfigError, "Missing exact root witness"):
                    self.provider_for_preview(response).dossier("sample", preview_only=True)

    def test_null_metadata_dossier_rejects_identity_and_positive_conflicts(self):
        from copy import deepcopy
        preview = self.null_metadata_preview()
        cases = [
            ("missing problem", lambda d: d.pop("problem")),
            ("wrong root metadata", lambda d: d.update(problem=dict(id="other"))),
            ("missing rows", lambda d: d.update(files=[])),
            ("unrooted path", lambda d: d["files"][0].update(path="statements/other.lean")),
            ("mismatched file identity", lambda d: d["files"][0].update(node="sample.R1.H1")),
            ("mismatched directory", lambda d: d["files"][0].update(dir="proofs")),
            ("foreign declaration", lambda d: d["decls"][1].update(problemId="sample-other")),
            ("foreign declaration path", lambda d: d["decls"][1].update(file="proofs/other.lean")),
            ("invalid declaration ID", lambda d: d["decls"][1].update(id=0)),
            ("impossible file inventory", lambda d: d["decls"].append(
                dict(id=3, problemId="sample", file="reductions/sample.R2.lean"))
             or d.update(files=d["files"][:1], totalDecls=3)),
            ("missing root witness", lambda d: d.update(files=d["files"][1:], decls=d["decls"][1:])),
            ("invalid closure flag", lambda d: d.update(progress=dict(closed=0))),
            ("closed root", lambda d: d.update(progress=dict(closed=True))),
            ("exact ancestor proof path", lambda d: d["files"].append(
                dict(path="proofs/sample.lean", dir="proofs", node="sample")) or d.update(totalFiles=3)),
            ("exact declared proof path", lambda d: d["decls"][1].update(file="proofs/sample.R1.H2.lean")
             or d.update(totalFiles=3)),
        ]
        for label, change in cases:
            with self.subTest(label=label):
                response = deepcopy(preview)
                change(response)
                p = self.explicit_desk()
                p.dossier = self.provider_for_preview(response).dossier
                with self.assertRaises(ConfigError) as error:
                    self.checked_explicit(p)
                self.assertNotIsInstance(error.exception, WikiOffline)
                self.assertFalse(self.dest.exists())
                p.frontier.assert_not_called()

    def test_desk_only_partial_advisory_and_genuine_outage(self):
        p=self.explicit_desk()
        p.dossier.return_value.update(totalFiles=1)
        p.frontier.side_effect=WikiOffline("Wiki unavailable.")
        result=self.checked_explicit(p,stage=False)
        context=result["publicEvidence"]
        self.assertTrue(context["wikiUnavailable"])
        self.assertEqual(context["wikiAdvisory"]["problem"],dict(status="partial",files=0,declarations=0))
        self.assertEqual(context["wikiAdvisory"]["frontier"]["status"],"unavailable")
        self.assertEqual(context["wikiAdvisory"]["search:sample.R1.H2"]["status"],"skipped-after-outage")
        self.assertIsNone(context["lemmaSearchHasMore"])
        p.previous.assert_not_called();p.lemmas.assert_not_called()
        self.assertTrue(result["packet"]["researchOnly"])

    def test_desk_only_affirmative_conflict_or_malformed_never_downgrades(self):
        for section, value in [
            ("dossier",dict(problem=dict(id="sample"),files=[dict(path="proofs/sample.R1.H2.lean")],decls=[],totalFiles=1,totalDecls=0)),
            ("dossier",dict(problem=dict(id="sample"),files=[],decls=[dict(id=1,problemId="sample.R1.H2",file="proofs/sample.R1.H2.lean",status="proved")],totalFiles=3,totalDecls=2)),
            ("dossier",dict(problem=dict(id="sample"),files=[dict(path="proofs/sample.lean")],decls=[],totalFiles=2,totalDecls=0)),
            ("dossier",dict(problem=dict(id="wrong"),files=[],decls=[],totalFiles=0,totalDecls=0)),
            ("frontier",dict(problemId="sample",settled=True,disproved=False,leaves=[])),
            ("frontier",dict(problemId="sample",settled=False,disproved=False,leaves=[dict(node="sample.R1.H2",claim=True,ready=False)])),
            ("frontier",dict(problemId="sample",settled=False,disproved=False,leaves=[dict(node="sample.R1.H2",claim=False,ready=True)])),
            ("frontier",dict(problemId="wrong",settled=False,disproved=False,leaves=[])),
            ("lemmas",dict(hits=[],hasMore=None)),
            ("lemmas",dict(hits=[dict(file="proofs/sample.R1.H2.lean",status="proved",private=False)],hasMore=True)),
            ("lemmas",dict(hits=[dict(file="proofs/sample.lean",status="solved",private=False)],hasMore=False)),
        ]:
            p=self.explicit_desk()
            getattr(p,section).return_value=value
            if section in ("dossier","frontier"):
                p.previous.side_effect=WikiOffline("later outage cannot erase positive evidence")
            with self.subTest(section=section,value=value),self.assertRaises(ConfigError):
                self.checked_explicit(p)
            self.assertFalse(self.dest.exists())
            if section in ("dossier","frontier"):
                p.previous.assert_not_called()

    def test_desk_only_sibling_and_unverified_search_hits_are_not_exact_proofs(self):
        p=self.explicit_desk()
        p.dossier.return_value.update(decls=[
            dict(id=1,problemId="sample.R1.H1",file="proofs/sample.R1.H1.lean",status="proved"),
            dict(id=2,problemId="sample.R1.H2",file="proofs/sample.R1.H2.lean",status="unverified")],totalDecls=2)
        p.lemmas.return_value=dict(hits=[
            dict(file="proofs/sample.R1.H1.lean",status="proved"),
            dict(file="proofs/sample.R1.H2.lean",status="unverified"),
            dict(file="reductions/sample.R1.lean",status="proved")],hasMore=False)
        result=self.checked_explicit(p,stage=False)
        self.assertEqual(result["status"],"prepared")
        self.assertEqual(result["publicEvidence"]["wikiAdvisory"]["search:sample.R1.H2"]["hits"],3)
        self.assertEqual(result["publicEvidence"]["lemmas"],[])

    def test_desk_only_changed_wiki_guide_halts_before_connector(self):
        p=self.explicit_desk();p.guides.return_value["wiki"]="unknown changed wiki"
        g=self.pinned();g.revision=unittest.mock.Mock(side_effect=AssertionError("Unexpected source read"))
        with self.assertRaises(ConfigError):self.checked_explicit(p,g)
        g.revision.assert_not_called();self.assertFalse(self.dest.exists())

    def test_desk_only_receipt_and_private_boundary_cannot_be_removed(self):
        import copy
        result=self.checked_explicit(stage=False)
        for field in ("deskOnly","researchOnly","protocolReporting","wikiAdvisory"):
            packet=copy.deepcopy(result["packet"]);packet.pop(field)
            with self.assertRaises(ConfigError):managed.choose(self.root,self.run_data,self.key,packet)
        packet=copy.deepcopy(result["packet"]);packet["wikiAdvisory"]["search:sample.R1.H2"]={"status":"complete"}
        with self.assertRaises(ConfigError):managed.choose(self.root,self.run_data,self.key,packet)

    def test_desk_only_stages_real_private_packet(self):
        result=self.checked_explicit()
        self.assertEqual(result["status"],"prepared")
        packet=parse(self.dest.read_bytes())
        self.assertTrue(packet["researchOnly"])
        self.assertEqual(packet["protocolReporting"],"review-required")
        self.assertEqual(packet["wikiAdvisory"],result["public"]["wikiAdvisory"])
        self.assertIsNotNone(managed.choose(self.root,self.run_data,self.key,packet)[0])

    def test_desk_only_packet_cannot_drop_or_falsify_ancestor_board(self):
        import copy
        packet=self.checked_explicit(stage=False)["packet"]
        for change in (lambda d:d.pop("rootBoard"),lambda d:d.pop("rootNotes"),
                       lambda d:d.pop("ancestorBoards"),
                       lambda d:d["rootBoard"].update(revision=FC),
                       lambda d:d["rootBoard"].update(complete=False),
                       lambda d:d["rootBoard"].update(matches=[{"note":"STOP"}]),
                       lambda d:d["ancestorBoards"].update({"other":{}})):
            altered=copy.deepcopy(packet);change(altered["desk"][self.key])
            with self.assertRaises(ConfigError):
                managed.choose(self.root,self.run_data,self.key,altered)

    def test_explicit_desk_only_prevalidates_before_any_provider(self):
        for target,options in [(None,{}),("sample.R1.H2",{}),("extra/sample",{}),
                               ("extra/sample/R1",{}),("extra/sample/R1/H5",{}),
                               ("statements/sample",{}),(self.key,{"origin":"wiki-reuse"}),
                               (self.key,{"subject":"physics"}),(self.key,{"mixed":True}),
                               (self.key,{"agent_first":True})]:
            p=self.explicit_desk();g=self.pinned();g.revision=unittest.mock.Mock(side_effect=AssertionError("Unexpected connector read"))
            with self.subTest(target=target,options=options),self.assertRaises(ConfigError):
                self.collect(p,g,target=target,desk_only=True,**options)
            p.guides.assert_not_called();g.revision.assert_not_called();self.assertFalse(self.dest.exists())
        from lts_research.lts import prepare_cli as collector
        opts=parser().parse_args(["--project",str(self.root),"prepare","--target","extra/sample","--desk-only",
                                  "--github-connector","workspace/github-connector-abcdefgh"])
        with patch("lts_research.lts.dot_github.client",side_effect=AssertionError("Unexpected mailbox creation")),self.assertRaises(ConfigError):
            collector.execute(opts)

    def test_explicit_desk_only_local_stop_prevents_provider_reads(self):
        (self.root/".lts/STOP").touch()
        public=self.explicit_desk()
        with self.assertRaisesRegex(ConfigError,"STOP"):
            self.checked_explicit(public)
        public.guides.assert_not_called()
        self.assertFalse(self.dest.exists())

    def test_explicit_desk_only_does_not_stage_changed_guides_or_stale_source(self):
        p=self.explicit_desk(guide="unreviewed changed protocol")
        g=self.pinned();g.revision=unittest.mock.Mock(side_effect=AssertionError("Unexpected source read"))
        with self.assertRaises(ConfigError):
            self.checked_explicit(p,g)
        g.revision.assert_not_called();self.assertFalse(self.dest.exists())
        stale=self.pinned();stale.revision=unittest.mock.Mock(side_effect=[MAIN,FC])
        with self.assertRaises(ConfigError):
            self.checked_explicit(github=stale)
        self.assertFalse(self.dest.exists())
        with self.assertRaises(ConfigError):
            self.checked_explicit(github=self.pinned(corrupt=True))
        self.assertFalse(self.dest.exists())

    def moving_scope(self, changes=None, *, reported=None, pulls=None, source=None):
        from types import MethodType
        from lts_research.lts.public_github import PublicGitHub
        g=self.pinned(source=source);before=g.tree(MAIN)
        changes={"proofs/unrelated.lean":"d"*40} if changes is None else changes
        after=before | changes
        goal="c"*40
        g.revision=unittest.mock.Mock(side_effect=[MAIN,FC,goal])
        g.tree=unittest.mock.Mock(side_effect=lambda rev: before.copy() if rev==MAIN else
                                  after.copy() if rev==goal else self.fail("Wrong observed exact tree"))
        rows=[dict(filename=p,status="modified" if p in before else "added") for p in changes] if reported is None else reported
        g.exact_comparison=unittest.mock.Mock(return_value=rows)
        g.authorize=lambda:None
        g.problem_changes=MethodType(PublicGitHub.problem_changes,g)
        g.pulls=unittest.mock.Mock(side_effect=[[],[] if pulls is None else pulls])
        return g,goal

    def test_desk_scope_keeps_exact_p_and_records_final_observed_q(self):
        from lts_research.research import dot_mode
        from lts_research.lts import desk_only_mode
        from time import time
        g,goal=self.moving_scope();public=self.explicit_desk()
        result=self.checked_explicit(public,g,stage=False)
        self.assertEqual(result["status"],"prepared")
        packet,context=result["packet"],result["publicEvidence"]
        receipt=packet["scopeReceipt"]
        self.assertEqual((packet["main"],packet["snapshot"]["revision"],packet["observedMain"]),
                         (MAIN,MAIN,goal))
        self.assertEqual(receipt,context["scopeReceipt"])
        self.assertEqual((receipt["pinnedMain"],receipt["observedMain"],receipt["startedAt"]),
                         (MAIN,goal,packet["observedAt"]))
        self.assertEqual(packet["desk"][self.key]["revision"],MAIN)
        self.assertEqual(packet["desk"][self.key]["rootBoard"]["revision"],MAIN)
        self.assertEqual(packet["inventories"][self.key]["revision"],MAIN)
        self.assertTrue(packet["researchOnly"]);self.assertTrue(context["researchOnly"])
        self.assertEqual(g.revision.call_count,3)
        g.exact_comparison.assert_called_once_with(MAIN,goal)
        self.assertEqual(g.pulls.call_count,2)
        self.assertEqual(desk_only_mode.public_marker(context,self.key),self.key)
        self.assertIsNotNone(managed.choose(self.root,self.run_data,self.key,packet)[0])
        self.dest.write_bytes(canonical(packet))
        decision=dot_mode.select(self.root,self.run_data,"workspace/current.json",[self.key],time())
        self.assertEqual(decision["scopeReceipt"],receipt);self.assertEqual(decision["revision"],MAIN)

    def test_legacy_unchanged_pin_packet_without_observed_main_is_private(self):
        from lts_research.research import dot_mode
        from time import time
        packet=self.checked_explicit(stage=False)["packet"]
        packet.pop("observedMain")
        self.assertNotIn("scopeReceipt",packet)
        self.assertIsNotNone(managed.choose(self.root,self.run_data,self.key,packet)[0])
        self.dest.write_bytes(canonical(packet))
        decision=dot_mode.select(self.root,self.run_data,"workspace/current.json",[self.key],time())
        self.assertEqual(decision["observedMain"],MAIN)
        self.assertTrue(decision["researchOnly"])

    def test_desk_scope_rejects_root_dependency_alias_shared_and_missing_diff(self):
        cases=[{"proofs/sample.lean":"d"*40},{"proofs/sample.R1.H2.lean":"d"*40},
               {"statements/sample.lean":"d"*40},{self.reduction:"d"*40},
               {"reductions/sample-R1.lean":"d"*40},{"reductions/sample_R1.lean":"d"*40},
               {"lean-toolchain":"d"*40},{"docs/protocol.md":"d"*40}]
        for changes in cases:
            with self.subTest(changes=changes),self.assertRaises(ConfigError):
                self.checked_explicit(github=self.moving_scope(changes)[0])
            self.assertFalse(self.dest.exists())
        with self.assertRaisesRegex(ConfigError,"changed paths"):
            self.checked_explicit(github=self.moving_scope(reported=[])[0])
        self.assertFalse(self.dest.exists())

    def test_desk_scope_rejects_textual_references_and_aggregate_imports(self):
        referenced=self.source.replace("theorem main","-- references R_unrelated\ntheorem main")
        with self.assertRaisesRegex(ConfigError,"Changed problem"):
            self.checked_explicit(github=self.moving_scope({"reductions/unrelated.R1.lean":"d"*40},source=referenced)[0])
        for bare in ("OMAReductions","OMAStatements","OMAReductionsOther"):
            source="import "+bare+"\n"+self.source
            # Aggregate imports are not forbidden for existing strict pinned
            # capture; only the new scoped-drift proof needs explicit closure.
            strict=self.checked_explicit(github=self.pinned(source=source),stage=False)
            self.assertFalse(strict["publicEvidence"]["declarationBinding"]["scopeComplete"])
            with self.subTest(bare=bare),self.assertRaisesRegex(ConfigError,"dependency closure"):
                self.checked_explicit(github=self.moving_scope(source=source)[0])
        self.assertFalse(self.dest.exists())

    def test_desk_scope_rejects_fresh_pr_status_or_stopped_board(self):
        with self.assertRaisesRegex(ConfigError,"PR inventory changed"):
            self.checked_explicit(github=self.moving_scope(pulls=[{"number":999}])[0])
        public=self.explicit_desk();old=public.problem.side_effect
        seen=0
        def problem(node):
            nonlocal seen
            out=old(node)
            if node=="sample.R1.H2":
                seen+=1
                if seen>1:out=dict(out,liveAgents=1)
            return out
        public.problem.side_effect=problem
        with self.assertRaisesRegex(ConfigError,"assignment or live status"):
            self.checked_explicit(public,self.moving_scope()[0])
        public=self.explicit_desk();old_board=public.board.side_effect
        seen=0
        def board(node,rev):
            nonlocal seen
            out=old_board(node,rev)
            if node=="sample.R1.H2":
                seen+=1
                if seen>1:out=dict(out,matches=[{"note":"STOP"}])
            return out
        public.board.side_effect=board
        with self.assertRaises(ConfigError):self.checked_explicit(public,self.moving_scope()[0])
        self.assertFalse(self.dest.exists())

    def test_desk_scope_recheck_rejects_bool_integer_coercion(self):
        import copy
        from lts_research.lts import desk_scope
        # Isolate exact equality boundary; the provider's own schema checks
        # and end-to-end changed status/PR/board tests already exist.
        captured=self.checked_explicit(stage=False)
        for kind in ("agent-count","step-flag","positive-descendant","same-positive-descendant","target-board","ancestor-board","PR"):
            packet,context=copy.deepcopy((captured["packet"],captured["publicEvidence"]))
            public=self.explicit_desk();g=self.pinned()
            if kind in ("agent-count","step-flag","positive-descendant","same-positive-descendant"):
                original=public.problem.side_effect
                if kind=="same-positive-descendant":
                    context["problem"].update(stepsTotal=1,steps=[{"id":"sample.R1.H2.R2.H1"}],steps_next=None)
                def problem(node):
                    value=original(node)
                    if node=="sample.R1.H2":
                        value=dict(value,**({"liveAgents":False} if kind=="agent-count" else {"solved":0} if kind=="step-flag" else {"stepsTotal":1,"steps":[{"id":"sample.R1.H2.R2.H1"}],"steps_next":None}))
                    return value
                public.problem.side_effect=problem
            elif kind in ("target-board","ancestor-board"):
                board=packet["desk"][self.key]
                target_node="sample.R1.H2" if kind=="target-board" else "sample"
                if kind=="ancestor-board":board=board["rootBoard"]
                board["board"]={"score":1}
                original=public.board.side_effect
                def changed_board(node,rev):
                    value=original(node,rev)
                    return dict(value,board={"score":True}) if node==target_node else value
                public.board.side_effect=changed_board
            else:
                packet["inventories"][self.key]["pulls"]=[{"changed":1}]
                g.pulls=lambda *a,**k:[{"changed":True}]
            with self.subTest(kind=kind),self.assertRaises(ConfigError):
                desk_scope.coordination(public,g,MAIN,self.key,packet,context)

    def test_desk_scope_uses_original_deadline_and_sticky_refusal(self):
        from time import time
        with patch("lts_research.lts.desk_scope.time",return_value=time()+400),self.assertRaisesRegex(ConfigError,"scoped research receipt"):
            self.checked_explicit(github=self.moving_scope()[0])
        g,_=self.moving_scope();g.exact_comparison.side_effect=ConfigError("Connector denied")
        with self.assertRaisesRegex(ConfigError,"Connector denied"):self.checked_explicit(github=g)
        self.assertEqual(g.exact_comparison.call_count,1);self.assertFalse(self.dest.exists())

    def test_desk_scope_changed_guide_blocks_before_coordination_recheck(self):
        from tests.test_automatic import GUIDE
        public=self.explicit_desk()
        public.guides.side_effect=[{"protocol":GUIDE,"wiki":"wiki"},{"protocol":GUIDE+"changed","wiki":"wiki"}]
        g,_=self.moving_scope()
        with self.assertRaises(ConfigError):self.checked_explicit(public,g)
        self.assertEqual(public.guides.call_count,2)
        self.assertEqual(g.pulls.call_count,1)
        g.exact_comparison.assert_not_called()
        self.assertFalse(self.dest.exists())

    def test_desk_scope_receipt_cannot_be_dropped_or_relabelled(self):
        import copy
        from lts_research.lts import desk_only_mode
        result=self.checked_explicit(github=self.moving_scope()[0],stage=False)
        for mutate in (lambda p:p.pop("scopeReceipt"),lambda p:p.pop("observedMain"),
                       lambda p:p["desk"][self.key].update(notes=[{"note":"new"}]),
                       lambda p:p["scopeReceipt"].update(checkedAt=p["observedAt"]+301),
                       lambda p:p.update(researchOnly=False)):
            packet=copy.deepcopy(result["packet"]);mutate(packet)
            with self.assertRaises(ConfigError):managed.choose(self.root,self.run_data,self.key,packet)
        for mutate in (lambda x:x.pop("scopeReceipt"),lambda x:x.pop("observedMain"),
                       lambda x:x["scopeReceipt"].update(dependencyDigest="f"*64),
                       lambda x:x["scopeReceipt"].update(rootDigest="f"*64),
                       lambda x:x["scopeReceipt"].update(aliasDigest="f"*64)):
            context=copy.deepcopy(result["publicEvidence"]);mutate(context)
            with self.assertRaises(ConfigError):desk_only_mode.public_marker(context,self.key)

    def test_explicit_desk_only_keeps_claim_stop_and_duplicate_gates(self):
        for public,github in [(self.explicit_desk(solved=True),self.pinned()),
                              (self.explicit_desk(liveAgents=1),self.pinned()),
                              (self.explicit_desk(),self.pinned(proved=True))]:
            with self.subTest(public=public,github=github):
                result=self.checked_explicit(public,github,stage=False)
                self.assertEqual(result["status"],"blocked")
        for override in ({"solution":{"proof":"closed"}},{"proofFile":"proofs/wrong.lean"},{"claimed":True},{"liveAgents":None},{"liveAgents":1}):
            with self.subTest(override=override), self.assertRaises(ConfigError):
                self.checked_explicit(self.explicit_desk(root_override=override))
            self.assertFalse(self.dest.exists())
        p=self.explicit_desk(board_override={"sample":{"matches":[{"id":1,"note":"STOP"}]}})
        self.assertEqual(self.checked_explicit(p,stage=False)["status"],"blocked")
        p=self.explicit_desk(board_override={"sample.R1.H2":{"complete":False}})
        with self.assertRaises(ConfigError):
            self.checked_explicit(p)
        self.assertFalse(self.dest.exists())

    def test_desk_only_guides_read_both_at_provider_boundary(self):
        calls=[]
        def read(host,path):
            calls.append((host,path))
            return b"protocol" if host == DESK else b"wiki"
        public=PublicEvidence(self.run_data["permissions"],read,interval=0)
        self.assertEqual(public.guides("math",desk_only=True),{"protocol":"protocol","wiki":"wiki"})
        self.assertEqual(calls,[(DESK,"/join.txt"),(WIKI,"/agents.txt")])

    def test_mismatch_never_stages(self):
        for field, bad in [("parent", "other"), ("reduction", "sample.R2"),
                           ("module", "Other"), ("proofFile", "proofs/other.lean"),
                           ("statement", "False"), ("skeleton", self.skeleton.replace(".H2", ".H1"))]:
            with self.subTest(field=field), self.assertRaisesRegex(ConfigError, "Live LTS"):
                self.collect(self.desk(**{field: bad}), self.pinned(), target=self.key)
            self.assertFalse(self.dest.exists())

    def test_existing_proof_and_refuted_step_remain_blocked(self):
        for github, public in [(self.pinned(proved=True), self.desk()),
                               (self.pinned(), self.desk(refuted=True))]:
            result = self.collect(public, github, target=self.key, stage=False)
            self.assertEqual(result["status"], "blocked")

    def test_legacy_registered_helper_does_not_extend_hypothesis(self):
        source = self.source.replace("theorem main", "theorem legacy_helper : H2 := by trivial\n"
                                     "private lemma also_legacy : H1 := by trivial\ntheorem main")
        result = self.collect(self.desk(), self.pinned(source=source), target=self.key, stage=False)
        rows = result["packet"]["snapshot"]["pages"][0]["rows"]
        row = next(row for row in rows if row["id"] == self.key)
        self.assertEqual(row["statement"], "True")
        self.assertIn("legacy_helper", row["definitions"])

    def test_preceding_named_helper_namespaces_preserve_exact_binding(self):
        helpers = ("import Mathlib\nnamespace Research.Helpers\nopen scoped BigOperators\n"
                   "theorem checksum (x : Nat) : x = x := by\n  rfl\n"
                   "private lemma transfer : True := by trivial\n/- block comment -/\nend Research.Helpers\n"
                   "namespace SecondHelpers\ntheorem another : True := by trivial\n"
                   "end SecondHelpers\n")
        result = self.collect(self.desk(), self.pinned(source=helpers + self.source),
                              target=self.key, stage=False)
        self.assertEqual(result["status"], "prepared")
        self.assertEqual(result["publicEvidence"]["declarationBinding"]["declaration"],
                         "OMA.R_sample_R1.H2")
        rows = result["packet"]["snapshot"]["pages"][0]["rows"]
        row = next(row for row in rows if row["id"] == self.key)
        self.assertEqual(row["statement"], "True")
        self.assertIn("theorem checksum", row["definitions"])

    def test_helper_scope_injection_and_ambiguity_never_stage(self):
        pre = "namespace Research.Helpers\n"
        end = "end Research.Helpers\n"
        good = "theorem checksum : True := by trivial\n"
        cases = [
            pre + "theorem main : True := by trivial\n" + end + self.source,
            pre + "def H1 : Prop := True\n" + end + self.source,
            pre + "theorem «H2» : True := by trivial\n" + end + self.source,
            pre + "theorem _root_.OMA.R_sample_R1.H2 : True := by trivial\n" + end + self.source,
            pre + "private theorem H2 : True := by trivial\n" + end + self.source,
            pre + "theorem checksum : True := by trivial theorem H2 : True := by trivial\n" + end + self.source,
            pre + "theorem checksum : True := by\n  theorem H2 : True := by trivial\n" + end + self.source,
            pre + "namespace Nested\n" + good + "end Nested\n" + end + self.source,
            pre + good + "  end Research.Helpers\n" + self.source,
            pre + good + "end\n" + self.source,
            pre + good + "end Wrong\n" + self.source,
            pre + "section S\n" + good + "end S\n" + end + self.source,
            pre + "macro_rules | _ => _\n" + good + end + self.source,
            pre + "elab \"foo\" : command => pure ()\n" + good + end + self.source,
            pre + "syntax \"foo\" : command\n" + good + end + self.source,
            pre + "noncomputable section\n" + good + end + self.source,
            pre + good + end + "def H2 : Prop := True\n" + self.source,
            "def H2 : Prop := True\n" + pre + good + end + self.source,
            self.source + pre + good + end,
            pre + good + end + pre + good + end + self.source,
            pre + good + good + end + self.source,
            pre + "  run_cmd pure ()\n" + good + end + self.source,
            pre + good + "  alias H1 := checksum\n" + end + self.source,
            pre + "theorem/- gap -/H1 : True := by trivial\n" + end + self.source,
            pre + "private/- gap -/theorem/- gap -/H2 : True := by trivial\n" + end + self.source,
            pre + good + "  local/- gap -/notation \"dummy\" => True\n" + end + self.source,
            pre + good + "  open/- gap -/OMA\n" + end + self.source,
            pre + good + "  alias/- gap -/_root_.OMA.R_sample_R1.H1 := checksum\n" + end + self.source,
            pre + good + end + self.source.replace("def H1", "theorem/- gap -/H1 : True := by trivial\ndef H1"),
            pre + good + end + self.source.replace("def H1", "@[local] syntax/- gap -/\"dummy\" : term\ndef H1"),
            pre + good + end + self.source.replace("def H1", "local/- gap -/notation \"dummy\" => True\ndef H1"),
            pre + good + end + self.source.replace("def H1", "private/- gap -/theorem/- gap -/H1 : True := by trivial\ndef H1"),
            pre + good + "  alias _root_.OMA.R_sample_R1.H1 := checksum\n" + end + self.source,
            pre + good + "  #eval 1\n" + end + self.source,
            pre + good + "  run_tac pure ()\n" + end + self.source,
            pre + good + "  universe u\n" + end + self.source,
            pre + good + "  include x\n" + end + self.source,
            pre + good + "  omit x\n" + end + self.source,
            pre + good + "  variable (x : Nat)\n" + end + self.source,
            pre + good + "  attribute [simp] checksum\n" + end + self.source,
            pre + "open scoped BigOperators\n  unknown_command\n" + good + end + self.source,
            pre + "theorem transfer : OMA.R_sample_R1.H2 := by trivial\n" + end + self.source,
            pre + "theorem transfer : «main» := by trivial\n" + end + self.source,
            pre + good + "  @[local] syntax \"dummy\" : term\n" + end + self.source,
            pre + good + "  @[local]\n  syntax \"dummy\" : term\n" + end + self.source,
            pre + good + "  alias\n    H1 := checksum\n" + end + self.source,
            pre + good + end + self.source.replace("def H1", "alias H1 := Research.Helpers.checksum\ndef H1"),
            pre + good + end + self.source.replace("def H1", "@[local] syntax \"dummy\" : term\ndef H1"),
            pre + good + end + self.source.replace("def H1", "@[local]\n  syntax \"dummy\" : term\ndef H1"),
            pre + good + end + self.source.replace("def H1", "  #eval 1\ndef H1"),
            pre + good + end + self.source.replace("def H1", "alias\n H1 := Research.Helpers.checksum\ndef H1"),
            pre + good + end + self.source + self.source,
            pre.replace("Research.Helpers", "OMA.R_sample_R1") +
                 good + end.replace("Research.Helpers", "OMA.R_sample_R1") + self.source,
            pre + good + end + self.source.replace("def H2", "private def H2 : Prop := False\ndef H2"),
            pre + good + end + self.source.replace("def H2", "theorem «H2» : True := by trivial\ndef H2"),
            pre + good + end + self.source.replace("theorem main", "theorem main.extra"),
        ]
        for source in cases:
            with self.subTest(source=source[:100]), self.assertRaises(ConfigError):
                self.collect(self.desk(), self.pinned(source=source), target=self.key)
            self.assertFalse(self.dest.exists())

    def test_nested_helper_and_unfinished_body_remain_ambiguous(self):
        for replacement in ("  theorem legacy_helper : H2 := by trivial\ntheorem main",
                            "theorem legacy_helper : H2 := by trivial\ntheorem main"):
            source = self.source.replace("theorem main", replacement)
            if replacement.startswith("theorem"):
                source = source.replace("def H2 : Prop := True", "def H2 : Prop := (True")
            with self.assertRaisesRegex(ConfigError, "Ambiguous pinned hypothesis"):
                self.collect(self.desk(), self.pinned(source=source), target=self.key)

    def test_corrupt_blob_and_ambiguous_scope_refuse(self):
        for source, corrupted, reason in [
                (self.source, True, "pinned Git blob"),
                (self.source.replace("def H2", "end OMA.R_sample_R1\ndef H2"), False, "namespace"),
                (self.source.replace("def H2", "def H1 : Prop := True\ndef H2"), False, "hypothesis boundary")]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ConfigError, reason):
                self.collect(self.desk(), self.pinned(source=source, corrupt=corrupted), target=self.key)

    key = "extra/sample/R1/H2"
    reduction = "reductions/sample.R1.lean"
    source = REDUCTION_SOURCE.replace("R_example_R1", "R_sample_R1")
    skeleton = "import OMAReductions.R_sample_R1\n\ntheorem OMA.solution : OMA.R_sample_R1.H2 := by\n  sorry"

    def pinned(self, source=None, proved=False, corrupt=False):
        from hashlib import sha1
        parent = GitHub()
        files = {"statements/sample.lean":
                 "namespace OMA.S_sample\ntheorem main : True := by trivial\nend OMA.S_sample\n",
                 self.reduction: source or self.source}
        if proved:
            files["proofs/sample.R1.H2.lean"] = "theorem main : True := by trivial"
        def oid(content):
            raw = content.encode("utf8")
            return sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()
        parent.tree = lambda rev: {k: "0"*40 if corrupt and k == self.reduction else oid(v)
                                   for k, v in files.items()}
        parent.source = lambda rev, path: files[path]
        return parent

    def desk(self, **override):
        public = Sources()
        public.revision = unittest.mock.Mock(side_effect=collector.WikiOffline("index unavailable"))
        public.board = lambda node, rev: dict(revision=rev, complete=True, matches=[], notes=[])
        step = dict(id="sample.R1.H2", proofFile="proofs/sample.R1.H2.lean", kind="step",
                    parent="sample", reduction="sample.R1", module="OMAReductions.R_sample_R1",
                    solution=None, liveAgents=0, solved=False, refuted=False, blocked=False,
                    statement="True", skeleton=self.skeleton) | override
        public.problem = lambda node: step
        return public


class ExactCatalogueLeaf(unittest.TestCase):
    setUp = Collection.setUp
    collect = Collection.collect
    key = "catalogue/example/R1/H1/R2/H2"
    node = "example.R1.H1.R2.H2"

    def pinned(self, *, corruption=None, nested=True, leaf=True, proved=False):
        from hashlib import sha1
        github = GitHub()
        files = {"data/catalog.json": github.source(MAIN, "data/catalog.json")}
        def reduction(name):
            return REDUCTION_SOURCE.replace("R_example_R1", "R_" + name.replace(".", "_"))
        for name in ["example.R1", "example.R1.H1.R2"]:
            files[f"reductions/{name}.lean"] = reduction(name)
        if nested:
            for i in range(1, 31):
                name = f"example.R1.H2.R{i}"
                files[f"reductions/{name}.lean"] = reduction(name)
        if not leaf:
            name = self.node + ".R1"
            files[f"reductions/{name}.lean"] = reduction(name)
        if proved:
            files[f"proofs/{self.node}.lean"] = "proof"
        def oid(source):
            raw = source.encode()
            return sha1(b"blob " + str(len(raw)).encode() + b"\x00" + raw).hexdigest()
        github.tree = lambda rev: {p: "0"*40 if p == corruption else oid(v) for p, v in files.items()}
        github.source = lambda rev, path: files[path]
        return github

    def desk(self, *, stale=False, **override):
        public = Sources()
        public.revision = (lambda: (FC, "old")) if stale else unittest.mock.Mock(
            side_effect=collector.WikiOffline("index unavailable"))
        public.board = lambda node, rev: dict(revision=rev, complete=True, matches=[], notes=[])
        def problem(node):
            base = dict(id=node, proofFile=f"proofs/{node}.lean", solution=None, liveAgents=0)
            if node == "example":
                # The original detail endpoint uses kind=open, not step flags.
                base.update(kind="open", stepsTotal=2,
                            steps=[{"id": "example.R1.H1"}, {"id": "example.R1.H2"}],
                            steps_next=None)
            else:
                base.update(kind="step", solved=False, refuted=False, blocked=False)
            if node == self.node:
                base.update(kind="step", parent="example.R1.H1", reduction="example.R1.H1.R2",
                            module="OMAReductions.R_example_R1_H1_R2", statement="True",
                            skeleton="import OMAReductions.R_example_R1_H1_R2\ntheorem OMA.solution : type_of% @OMA.R_example_R1_H1_R2.H2 := by sorry")
                base.update(override)
            return base
        public.problem = problem
        return public

    def test_large_root_focused_scope_private_only(self):
        for stale in (False, True):
            github, public = self.pinned(), self.desk(stale=stale)
            github.problem_changes = lambda old, new: {"reductions/example.R1.lean"}
            result = self.collect(public, github, target=self.key, stage=False)
            self.assertEqual(result["status"], "prepared", result)
            context = result["publicEvidence"]
            binding = context["declarationBinding"]
            self.assertTrue(result["packet"]["researchOnly"])
            self.assertTrue(context["researchOnly"])
            self.assertIsNone(context["wiki"])
            self.assertEqual(len(binding["included"]), 2)
            self.assertEqual(len(binding["omitted"]), 30)
            self.assertIn("catalogue/example/R1/H2", result["obligations"])
            self.assertFalse(public.queries)
            self.assertEqual(managed.choose(self.root, self.run_data, self.key, result["packet"])[0]["target"], self.key)
            from lts_research.research import dot_mode
            from time import time
            self.dest.write_bytes(canonical(result["packet"]))
            self.assertEqual(dot_mode.select(self.root, self.run_data, "workspace/current.json",
                                             [self.key], time())["target"], self.key)


    def test_explicit_desk_only_catalogue_stays_private_when_wiki_unavailable(self):
        from lts_research.lts import delivery_session as automatic
        from tests.test_automatic import GUIDE
        public=self.desk()
        public.guides=unittest.mock.Mock(return_value={"protocol":GUIDE})
        for name in ("revision","atlas","dossier","frontier","previous","lemmas","declaration"):
            setattr(public,name,unittest.mock.Mock(side_effect=AssertionError("Unexpected Wiki read")))
        with patch.object(automatic,"GUIDES",dict(protocol=automatic.guide_digest("protocol",GUIDE),wiki="unused")):
            result=self.collect(public,self.pinned(),target=self.key,stage=False,desk_only=True)
        self.assertEqual(result["status"],"prepared",result)
        self.assertTrue(result["packet"]["researchOnly"])
        self.assertEqual(result["packet"]["deskOnly"],self.key)
        self.assertTrue(result["publicEvidence"]["wikiUnpinned"])
        self.assertTrue(result["publicEvidence"]["wikiUnavailable"])

    def catalogue_moving(self,changes):
        from types import MethodType
        from lts_research.lts.public_github import PublicGitHub
        g=self.pinned();before=g.tree(MAIN);after=before|changes;goal="c"*40
        g.revision=unittest.mock.Mock(side_effect=[MAIN,FC,goal])
        g.tree=lambda rev: before.copy() if rev==MAIN else after.copy()
        g.exact_comparison=unittest.mock.Mock(return_value=[dict(filename=p,status="modified" if p in before else "added") for p in changes])
        g.authorize=lambda:None
        g.problem_changes=MethodType(PublicGitHub.problem_changes,g)
        g.pulls=unittest.mock.Mock(side_effect=[[],[]])
        return g,goal

    def catalogue_drift(self,g):
        from lts_research.lts import delivery_session as automatic
        from tests.test_automatic import GUIDE
        public=self.desk();public.guides=unittest.mock.Mock(return_value={"protocol":GUIDE})
        with patch.object(automatic,"GUIDES",dict(protocol=automatic.guide_digest("protocol",GUIDE),wiki="unused")):
            return self.collect(public,g,target=self.key,stage=False,desk_only=True)

    def test_catalogue_desk_scope_preserves_fc_and_omitted_lineage(self):
        g,goal=self.catalogue_moving({"proofs/other.lean":"d"*40})
        result=self.catalogue_drift(g)
        self.assertEqual(result["status"],"prepared")
        packet,public=result["packet"],result["publicEvidence"]
        binding=public["declarationBinding"]
        receipt=packet["scopeReceipt"]
        self.assertEqual((packet["main"],packet["observedMain"],binding["catalogueRevision"]),(MAIN,goal,FC))
        self.assertTrue(packet["researchOnly"]);self.assertEqual(len(binding["omitted"]),30)
        self.assertEqual(len(binding["included"]),2)
        self.assertEqual(receipt["bindingDigest"],collector.fingerprint(binding))
        self.assertEqual(packet["desk"][self.key]["revision"],MAIN)
        self.assertIsNotNone(managed.choose(self.root,self.run_data,self.key,packet)[0])
        self.assertEqual(g.revision.call_count,3)

    def test_catalogue_desk_scope_rejects_catalogue_or_omitted_lineage_change(self):
        for changes in ({"data/catalog.json":"e"*40},{"reductions/example.R1.H2.R1.lean":"e"*40}):
            with self.subTest(changes=changes),self.assertRaises(ConfigError):
                self.catalogue_drift(self.catalogue_moving(changes)[0])
            self.assertFalse(self.dest.exists())

    def test_catalogue_and_reduction_blob_integrity_and_leaf(self):
        for options in (dict(corruption="data/catalog.json"),
                        dict(corruption="reductions/example.R1.lean"), dict(leaf=False), dict(proved=True)):
            result = self.collect(self.desk(), self.pinned(**options), target=self.key, stage=False)
            self.assertEqual(result["status"], "blocked", result)
        for override in (dict(solved=True), dict(refuted=True), dict(blocked=True),
                         dict(statement="False"), dict(liveAgents=1)):
            result = self.collect(self.desk(**override), self.pinned(), target=self.key, stage=False)
            self.assertEqual(result["status"], "blocked", result)

    def test_root_and_step_status_schemas_reject_unknown_or_conflicting_fields(self):
        cases = [
            ("example", {"kind": "solved"}, ()),
            ("example", {"kind": "step"}, ()),
            ("example", {}, ("kind",)),
            ("example", {}, ("solution",)),
            ("example", {"solution": {"proof": "already closed"}}, ()),
            ("example", {"proofFile": "proofs/other.lean"}, ()),
            ("example", {"id": "other"}, ()),
            ("example", {"stepsTotal": 3}, ()),
            ("example", {"solved": True}, ()),
            ("example", {"refuted": True}, ()),
            ("example", {"blocked": True}, ()),
            ("example", {"solved": 0}, ()),
            ("example", {"editorialHold": True}, ()),
            ("example", {"pending": True}, ()),
            ("example", {"flagged": True}, ()),
            ("example.R1.H1", {}, ("solved",)),
            ("example.R1.H1", {"kind": "open"}, ()),
            ("example.R1.H1", {"blocked": True}, ()),
            ("example.R1.H1", {"refuted": 0}, ()),
        ]
        for ancestor, changes, missing in cases:
            with self.subTest(ancestor=ancestor, changes=changes, missing=missing):
                public = self.desk()
                original = public.problem
                def problem(node):
                    detail = original(node)
                    if node == ancestor:
                        detail.update(changes)
                        for field in missing:
                            detail.pop(field)
                    return detail
                public.problem = problem
                self.assertEqual(self.collect(public, self.pinned(), target=self.key,
                                              stage=False)["status"], "blocked")

    def test_truncated_dossier_allows_only_exact_private_fallback(self):
        public = self.desk()
        public.revision = lambda: (MAIN, "build")
        public.dossier = unittest.mock.Mock(side_effect=WikiDossierIncomplete("Incomplete Wiki problem dossier."))
        public.frontier = lambda root: dict(disproved=False, settled=False, leaves=[])
        result = self.collect(public, self.pinned(), target=self.key, stage=False)
        self.assertEqual(result["status"], "prepared", result)
        self.assertTrue(result["packet"]["researchOnly"])
        self.assertTrue(result["publicEvidence"]["wikiUnavailable"])
        public.frontier = lambda root: dict(disproved=False, settled=False, leaves=[
            dict(node=self.node, claim="another contributor")])
        result = self.collect(public, self.pinned(), target=self.key, stage=False)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("desk-review-required", result["rejected"][0]["reasons"])
        for status in ("settled", "disproved"):
            public.frontier = lambda root: dict(
                dict(disproved=False, settled=False, leaves=[]), **{status: True})
            result = self.collect(public, self.pinned(), target=self.key, stage=False)
            self.assertEqual(result["status"], "blocked")
        public.frontier = lambda root: dict(disproved=False, settled=False, leaves=[])
        for target in ("catalogue/example", self.node):
            with self.assertRaisesRegex(ConfigError, "Incomplete Wiki"):
                self.collect(public, self.pinned(), target=target, stage=False)
        public.frontier = unittest.mock.Mock(side_effect=ConfigError("Invalid frontier identity."))
        with self.assertRaisesRegex(ConfigError, "Invalid frontier identity"):
            self.collect(public, self.pinned(), target=self.key, stage=False)
        public.frontier = unittest.mock.Mock(side_effect=WikiOffline("Frontier unavailable."))
        public.dossier = unittest.mock.Mock(side_effect=ConfigError("Wrong Wiki problem."))
        with self.assertRaisesRegex(ConfigError, "Wrong Wiki problem"):
            self.collect(public, self.pinned(), target=self.key, stage=False)

    def test_ancestor_closed_and_exact_pr_remain_blocked(self):
        public = self.desk()
        original = public.problem
        public.problem = lambda node: dict(original(node), solved=True) if node == "example" else original(node)
        result = self.collect(public, self.pinned(), target=self.key, stage=False)
        self.assertEqual(result["status"], "blocked")
        github = self.pinned()
        path = f"proofs/{self.node}.lean"
        github.pulls = lambda rev, **kwargs: [dict(number=12, base="main", state="open", head=FC, filesHead=FC,
            baseSha=MAIN, filesBase=MAIN, changed=2, files=[dict(filename=path, status="added"),
                                                         dict(filename="proofs/other.lean", status="added")])]
        self.assertEqual(self.collect(self.desk(), github, target=self.key, stage=False)["status"], "blocked")

    def test_alias_and_change_during_capture_do_not_bypass_screen(self):
        with self.assertRaises(collector.WikiOffline):
            self.collect(self.desk(), self.pinned(), target=self.node, stage=False)
        github = self.pinned()
        github.revision = iter([MAIN, FC]).__next__
        github.problem_changes = lambda old, new: {"proofs/example.R1.H1.lean"}
        self.assertEqual(self.collect(self.desk(), github, target=self.key, stage=False)["status"], "blocked")

    def test_multi_module_import_is_bound_and_drift_blocks(self):
        github = self.pinned()
        tree, source = github.tree, github.source
        from lts_research.lts.collection_targets import registry_blob
        parent = "reductions/example.R1.H1.R2.lean"
        dep, transitive = "reductions/other.R1.lean", "reductions/other.R2.lean"
        files = {parent: "import Mathlib OMAReductions.R_other_R1\n" + source(MAIN, parent),
                 dep: "import Mathlib OMAReductions.R_other_R2\n" + REDUCTION_SOURCE,
                 transitive: REDUCTION_SOURCE}
        github.tree = lambda rev: tree(rev) | {name: registry_blob(content) for name, content in files.items()}
        github.source = lambda rev, path: files[path] if path in files else source(rev, path)
        result = self.collect(self.desk(), github, target=self.key, stage=False)
        self.assertEqual(result["status"], "prepared", result)
        self.assertIn(dep, result["publicEvidence"]["declarationBinding"]["dependencies"])
        self.assertIn(transitive, result["publicEvidence"]["declarationBinding"]["dependencies"])
        github.revision = iter([MAIN, FC]).__next__
        github.problem_changes = lambda old, new: {transitive}
        self.assertEqual(self.collect(self.desk(), github, target=self.key, stage=False)["status"], "blocked")
