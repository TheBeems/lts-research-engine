"""Queue regressions use synthetic, in-process LTS reads only."""
from pathlib import Path
from urllib.error import HTTPError
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lts_research.lts import prepare_cli as collector
from lts_research import project
from lts_research.research import work_queue as q
from lts_research.cli import parser
from lts_research.config import ConfigError
from lts_research.lts.public_evidence import desk_get


def listing(node, difficulty=2, **extra):
    return dict(id=node, difficulty=difficulty, kind="known", solved=False, pending=False,
                claimed=False, liveAgents=0) | extra


def live(node, **extra):
    return dict(id=node, solved=False, blocked=False, liveAgents=0, solution=None,
                proofFile=f"proofs/{node}.lean") | extra


class Public:
    def __init__(self, rows=(), **statuses):
        self.rows, self.statuses, self.calls = rows, statuses, []

    def json(self, host, path, **params):
        assert host == q.DESK
        self.calls.append((path, params))
        if path == "/api/problems":
            return dict(total=len(self.rows), upstream=dict(repo=q.CATALOGUE, commit="a"*40),
                        items=self.rows)
        result = self.statuses[path.rsplit("/", 1)[1]]
        if isinstance(result, Exception):
            raise result
        return result


class WorkQueue(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "project"
        project.initialize(self.root, True)

    def refill(self, source):
        q.save(self.root, q.candidates(source, "known", 0, 10))

    def test_live_discovery_is_bounded_and_saved_without_proof_text(self):
        rows = [listing(f"item{i:02}", difficulty=i, excerpt="ignored") for i in range(q.PAGE)]
        self.refill(Public(rows))
        saved = q.read(self.root)
        self.assertEqual(len(saved), q.LIMIT)
        self.assertEqual([r["id"] for r in saved], [f"item{i:02}" for i in range(q.LIMIT)])
        self.assertEqual(set(saved[0]), {"id", "difficulty", "source", "revision", "observed_at"})

    def test_queue_prefers_live_status_and_stops_at_first_available(self):
        self.refill(Public([listing("a", 1), listing("b", 2), listing("c", 3), listing("d", 4)]))
        source = Public(a=live("a", solved=True), b=live("b", liveAgents=1), c=live("c"))
        row = q.next_candidate(self.root, source)
        self.assertEqual(row["candidate"]["id"], "c")
        self.assertFalse(row["eligible"])
        self.assertEqual([s["status"] for s in row["skipped"]], ["solved", "unavailable"])
        self.assertEqual([p.rsplit("/", 1)[1] for p, _ in source.calls], ["a", "b", "c"])
        self.assertEqual(len(q.read(self.root)), 4)

    def test_fail_closed_on_wrong_id_incomplete_status_or_service_error(self):
        self.refill(Public([listing("a"), listing("b")]))
        missing = live("a")
        missing.pop("blocked")
        for value in (live("b"), missing, ConfigError("HTTP 429")):
            source = Public(a=value, b=live("b"))
            with self.assertRaises(ConfigError):
                q.next_candidate(self.root, source)
            self.assertEqual(len(source.calls), 1)
            self.assertEqual(len(q.read(self.root)), 2)

    def test_malformed_page_cannot_replace_list(self):
        self.refill(Public([listing("a")]))
        for rows in ([listing("b"), listing("b")], [listing("../b")], [listing("b", claimed=None)]):
            with self.assertRaises(ConfigError):
                self.refill(Public(rows))
        self.assertEqual(q.read(self.root)[0]["id"], "a")

    def test_exact_faber_id_and_stale_refresh(self):
        node = "arxiv-2509.13432.R1.H2.R1.H2"
        args = parser().parse_args(["--project", str(self.root), "queue", "add", node])
        with patch.object(q, "PublicEvidence", return_value=Public(**{node: live(node)})):
            exact = q.execute(args)["candidates"][0]
        self.assertEqual((exact["id"], exact["source"]), (node, "exact"))
        self.refill(Public([listing(node), listing("b")]))
        self.assertEqual(q.read(self.root)[0], exact)
        q.drop(self.root, node)
        self.assertEqual([item["id"] for item in q.read(self.root)], ["b"])

    def test_live_refresh_cannot_evict_a_manually_added_candidate(self):
        node = "arxiv-2509.13432.R1.H2.R1.H2"
        q.save(self.root, [(node, None, "exact", None, 1)])
        first = Public([listing(f"easier{i:02}", i) for i in range(q.LIMIT-1)] +
                       [listing(node, 99)])
        q.save(self.root, q.candidates(first, "open", 0, 2))
        q.save(self.root, q.candidates(Public([listing("another", 0)]), "open", 0, 3))
        rows = q.read(self.root)
        self.assertEqual(len(rows), q.LIMIT)
        self.assertEqual(rows[0], dict(id=node, difficulty=None, source="exact",
                                      revision=None, observed_at=1))
        source = Public(**{node: live(node)})
        self.assertEqual(q.next_candidate(self.root, source)["candidate"]["id"], node)
        self.assertEqual(len(source.calls), 1)

    def test_desk_proxy_keeps_the_request_public_and_never_retries_http_errors(self):
        with patch("lts_research.lts.public_evidence.build_opener") as build:
            open_request = build.return_value.open
            open_request.side_effect = HTTPError("https://lefttosolve.com", 429, "busy", {}, None)
            with self.assertRaisesRegex(ConfigError, "429"):
                desk_get("/api/problems?kind=known")
            open_request.assert_called_once()
            request = open_request.call_args.args[0]
            self.assertEqual(request.full_url, "https://lefttosolve.com/api/problems?kind=known")
            self.assertNotIn("Authorization", request.headers)
            handler = build.call_args.args[0]
            self.assertIsNone(handler.redirect_request(None, None, 302, None, None, "https://other.test"))

    def test_prepare_from_queue_delegates_to_exact_evidence_gate(self):
        self.refill(Public([listing("a")]))
        source = Public(a=live("a"))
        args = parser().parse_args(["--project", str(self.root), "prepare", "--from-queue"])
        with patch.object(collector, "PublicEvidence", return_value=source), patch.object(
                collector, "prepare", return_value=dict(status="blocked")) as prepare:
            self.assertEqual(collector.execute(args)["status"], "blocked")
            self.assertEqual(prepare.call_args.kwargs, dict(target="a", public=source))
        self.assertFalse((self.root/"workspace/current.json").exists())
