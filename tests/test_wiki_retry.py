"""Deterministic public read failures without live requests or real waits."""
import unittest
from unittest.mock import Mock, patch
from socket import gaierror
from urllib.error import HTTPError, URLError

from lts_research.lts import public_evidence as api
from lts_research.config import ConfigError


class WikiRetry(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.waits = []
        self.enterContext(patch.object(api, "monotonic", side_effect=lambda: self.now))
        self.enterContext(patch.object(api, "sleep", side_effect=self.advance))
        self.open_request = self.enterContext(patch.object(api, "build_opener")).return_value.open
        self.source = api.PublicEvidence(dict(network=True), attempt=dict(id="private-id", model="test"))
        self.source.limit(300)

    def advance(self, seconds):
        self.waits.append(seconds)
        self.now += seconds

    def responses(self, *statuses, retry_after=None):
        def response(status):
            if isinstance(status, Exception):
                return status
            if status != 200:
                return HTTPError("https://wiki.lefttosolve.com", status, "unavailable",
                                 {"Retry-After": retry_after} if retry_after else {}, None)
            context = Mock()
            context.__enter__ = Mock(return_value=Mock(status=200))
            context.__enter__.return_value.read.return_value = b'{"ok":true}'
            context.__exit__ = Mock()
            return context
        self.open_request.side_effect = [response(s) for s in statuses]

    def test_recovers_on_last_retry_and_preserves_attribution(self):
        self.responses(404, TimeoutError(), 504, 200)
        with self.assertLogs(api.__name__, "WARNING") as logs:
            result = self.source.json(api.WIKI, "/api/problem/example", query="private-query")
        self.assertEqual(result, {"ok": True})
        self.assertEqual(self.waits, [4, 8, 16])
        for call in self.open_request.call_args_list:
            self.assertEqual(call.args[0].get_header("X-attempt"), "private-id")
        self.assertEqual(len(logs.output), 3)
        for message in logs.output:
            self.assertIn("wiki.lefttosolve.com/api/problem/example", message)
            self.assertNotIn("private", message)

    def test_persistent_frontier_failure_reports_endpoint_and_stops(self):
        self.responses(404, 404, 404, 404)
        with self.assertLogs(api.__name__), self.assertRaisesRegex(
                ConfigError, r"/api/frontier/example \(HTTP 404\)"):
            self.source.request(api.WIKI, "/api/frontier/example")
        self.assertEqual(self.open_request.call_count, 4)
        self.assertEqual(self.waits, [4, 8, 16])

    def test_rebuild_cools_down_without_blocking_the_desk(self):
        self.responses(503, 200, 200)
        for _ in range(2):
            with self.assertRaises(api.WikiOffline):
                self.source.request(api.WIKI, "/api/info")
        self.assertEqual(self.open_request.call_count, 1)
        self.source.request(api.DESK, "/join.txt")
        self.assertEqual(self.open_request.call_args.args[0].full_url, "https://lefttosolve.com/join.txt")
        self.advance(60)
        self.source.request(api.WIKI, "/api/info")
        self.assertEqual(self.open_request.call_count, 3)

    def test_deadline_prevents_retry(self):
        self.responses(404)
        self.source.limit(4)
        with self.assertRaisesRegex(ConfigError, "/api/problem/example.*Insufficient"):
            self.source.request(api.WIKI, "/api/problem/example")
        self.assertEqual(self.waits, [])
        self.assertEqual(self.open_request.call_count, 1)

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
                with self.assertRaisesRegex(ConfigError, f"HTTP {code}"):
                    self.source.request(host, route)
                self.assertFalse(self.waits)

    def test_desk_dns_failure_states_path_not_query_and_never_retries(self):
        self.responses(URLError(gaierror(-3, "temporary resolution failure")))
        with self.assertRaisesRegex(ConfigError, r"/api/desk/board: DNS resolution failed") as caught:
            self.source.request(api.DESK, "/api/desk/board?private=data")
        self.assertNotIn("private", str(caught.exception))
        self.open_request.assert_called_once()
        self.assertEqual(self.waits, [])

    def test_optional_wiki_connection_failure_does_not_mask_desk_protocol(self):
        self.responses(200, URLError(gaierror(-3, "temporary resolution failure")))
        self.assertEqual(self.source.guides("math"), {"protocol": '{"ok":true}'})
        self.assertEqual([call.args[0].full_url for call in self.open_request.call_args_list],
                         ["https://lefttosolve.com/join.txt", "https://wiki.lefttosolve.com/agents.txt"])
