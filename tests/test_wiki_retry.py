"""Deterministic public read failures without live requests or real waits."""
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from lts_research import public_evidence as api
from lts_research.config import ConfigError


class WikiRetry(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.waits = []
        self.enterContext(patch.object(api, "monotonic", side_effect=lambda: self.now))
        self.enterContext(patch.object(api, "sleep", side_effect=self.advance))
        self.connection = self.enterContext(patch.object(api, "HTTPSConnection")).return_value
        self.desk = self.enterContext(patch.object(api, "build_opener")).return_value.open
        self.source = api.PublicEvidence(dict(network=True), attempt=dict(id="private-id", model="test"))
        self.source.limit(300)

    def advance(self, seconds):
        self.waits.append(seconds)
        self.now += seconds

    def responses(self, *statuses, retry_after=None):
        def response(status):
            if isinstance(status, Exception):
                return status
            reply = Mock(status=status)
            reply.getheader.return_value = retry_after
            reply.read.return_value = b'{"ok":true}'
            return reply
        self.connection.getresponse.side_effect = [response(s) for s in statuses]

    def test_recovers_on_last_retry_and_preserves_attribution(self):
        self.responses(404, TimeoutError(), 504, 200)
        with self.assertLogs(api.__name__, "WARNING") as logs:
            result = self.source.json(api.WIKI, "/api/problem/example", query="private-query")
        self.assertEqual(result, {"ok": True})
        self.assertEqual(self.waits, [4, 8, 16])
        self.assertEqual(self.connection.close.call_count, 4)
        for call in self.connection.request.call_args_list:
            self.assertEqual(call.kwargs["headers"]["X-Attempt"], "private-id")
        self.assertEqual(len(logs.output), 3)
        for message in logs.output:
            self.assertIn("wiki.lefttosolve.com/api/problem/example", message)
            self.assertNotIn("private", message)

    def test_persistent_frontier_failure_reports_endpoint_and_stops(self):
        self.responses(404, 404, 404, 404)
        with self.assertLogs(api.__name__), self.assertRaisesRegex(
                ConfigError, r"/api/frontier/example \(HTTP 404\)"):
            self.source.request(api.WIKI, "/api/frontier/example")
        self.assertEqual(self.connection.request.call_count, 4)
        self.assertEqual(self.waits, [4, 8, 16])

    def test_rebuild_cools_down_without_blocking_the_desk(self):
        self.responses(503, 200)
        reply = self.desk.return_value.__enter__.return_value
        reply.status = 200
        reply.read.return_value = b"{}"
        for _ in range(2):
            with self.assertRaises(api.WikiOffline):
                self.source.request(api.WIKI, "/api/info")
        self.assertEqual(self.connection.request.call_count, 1)
        self.source.request(api.DESK, "/join.txt")
        self.advance(60)
        self.source.request(api.WIKI, "/api/info")
        self.assertEqual(self.connection.request.call_count, 2)
        self.desk.assert_called_once()

    def test_deadline_prevents_retry(self):
        self.responses(404)
        self.source.limit(4)
        with self.assertRaisesRegex(ConfigError, "/api/problem/example.*Insufficient"):
            self.source.request(api.WIKI, "/api/problem/example")
        self.assertEqual(self.waits, [])
        self.assertEqual(self.connection.request.call_count, 1)

    def test_rate_limit_still_applies_after_backoff(self):
        self.source.interval = 6
        self.responses(500, 200)
        with self.assertLogs(api.__name__):
            self.source.request(api.WIKI, "/api/problem/example")
        self.assertEqual(self.waits, [4, 2])

    def test_no_replay_on_denial_other_endpoints_or_server_deferral(self):
        path = "/api/problem/example"
        for host, route, code, after in [
                (api.DESK, path, 404, None), (api.WIKI, "/api/info", 404, None),
                (api.WIKI, path, 403, None), (api.WIKI, path, 429, None),
                (api.WIKI, path, 504, "120")]:
            with self.subTest(host=host, route=route, code=code):
                self.source.last = None
                self.responses(code, retry_after=after)
                if host == api.DESK:
                    self.desk.side_effect = HTTPError("https://lefttosolve.com", code, "unavailable", {}, None)
                with self.assertRaisesRegex(ConfigError, f"HTTP {code}"):
                    self.source.request(host, route)
                self.assertFalse(self.waits)
