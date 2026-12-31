import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from lts_research.config import ConfigError
from lts_research.lts.github_backoff import Cooldown, GitHubLoginRequired, RateLimited, gh
from lts_research.lts.public_github import PublicGitHub
from lts_research.lts.source_cache import SourceCache

from test_public_github import permissions


class GitHubThrottle(unittest.TestCase):
    def test_binary_body_is_not_rewritten(self):
        body = b"archive\r\n\r\n\x00"
        for eol in (b"\n", b"\r\n"):
            response = eol.join([b"HTTP/2.0 200 OK", b"Content-Type: binary", b"", b""]) + body
            self.assertEqual(gh([], invoke=lambda *a, **k: SimpleNamespace(
                stdout=response, stderr=b"", returncode=0)), body)

    def test_retry_after_and_distinguishes_ordinary_denial(self):
        def response(code, header):
            return SimpleNamespace(stdout=f"HTTP/2.0 {code}\n{header}\n\n{{}}".encode(),
                                   stderr=b"", returncode=1)
        with self.assertRaises(RateLimited) as error:
            gh([], invoke=lambda *a, **k: response(429, "Retry-After: 2200"))
        self.assertGreater(error.exception.until, 2200)
        with self.assertRaisesRegex(ConfigError, "unavailable") as ordinary:
            gh([], invoke=lambda *a, **k: response(403, "X-RateLimit-Remaining: 100"))
        self.assertNotIsInstance(ordinary.exception, RateLimited)

    def test_missing_cli_login_is_actionable_without_echoing_provider_output(self):
        fixtures = [
            (b"", b"To get started with GitHub CLI, please run:  gh auth login"),
            (b"HTTP/2.0 401 Unauthorized\r\n\r\n{}", b"provider diagnostics"),
            (b"", b"gh: Bad credentials (HTTP 401)"),
        ]
        with TemporaryDirectory() as directory:
            db = Path(directory)/"wait.sqlite"
            cooldown = Cooldown(db)
            for stdout, stderr in fixtures:
                with self.subTest(stdout=stdout, stderr=stderr):
                    result = SimpleNamespace(returncode=1, stdout=stdout, stderr=stderr)
                    with self.assertRaisesRegex(GitHubLoginRequired, "gh auth login") as error:
                        cooldown.call(gh, [], invoke=lambda *a, **k: result)
                    self.assertNotIn("provider diagnostics", str(error.exception))
            # Repaired credentials can be used immediately; no false throttle.
            self.assertEqual(cooldown.call(lambda: "ok"), "ok")

    def test_late_parallel_refusal_preserves_longer_project_wait(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)/"wait.sqlite"
            now = [100]
            client = Cooldown(path, lambda: now[0], parallel_reads=True)
            other = Cooldown(path, lambda: now[0])

            def refuse():
                raise RateLimited(8000)

            def late_refusal():
                with self.assertRaises(RateLimited):
                    other.call(refuse)
                raise RateLimited(200)

            with self.assertRaises(RateLimited):
                client.call(late_refusal)
            now[0] = 7999
            with self.assertRaisesRegex(ConfigError, "cooldown"):
                other.call(self.fail)
            now[0] = 8000
            self.assertTrue(client.call(lambda: True))

    def test_cooldown_survives_clients_and_never_retries_before_server_time(self):
        now = [100]
        with TemporaryDirectory() as directory:
            p = Path(directory)/"wait.sqlite"
            def blocked():
                raise RateLimited(2400)
            with self.assertRaises(RateLimited):
                Cooldown(p, lambda: now[0]).call(blocked)
            calls = []
            other = Cooldown(p, lambda: now[0])
            now[0] = 2399
            with self.assertRaisesRegex(ConfigError, "cooldown"):
                other.call(calls.append, True)
            self.assertEqual(calls, [])
            now[0] = 2400
            other.call(calls.append, True)
            self.assertEqual(calls, [True])
            with self.assertRaises(RateLimited):
                other.call(lambda: (_ for _ in ()).throw(RateLimited()))
            now[0] = 4000  # escalation still applies on a repeated rate limit
            with self.assertRaisesRegex(ConfigError, "cooldown"):
                Cooldown(p, lambda: now[0]).call(calls.append, False)
            self.assertEqual(calls, [True])


class LocalSource(unittest.TestCase):
    def test_exact_local_bytes_do_not_replace_live_revision_or_pr_search(self):
        temp = self.enterContext(TemporaryDirectory())
        root = Path(temp)
        work = root/"source"
        work.mkdir()
        def git(*args, cwd=work):
            return subprocess.check_output(["git", *args], cwd=cwd, stderr=subprocess.PIPE).decode().strip()
        git("init", "--template=")
        (work/"theorem.lean").write_text("theorem main : True := by trivial\n", encoding="utf-8")
        git("add", "theorem.lean")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "fixture")
        pin = git("rev-parse", "HEAD")
        path = root/"cache.git"
        git("clone", "--bare", str(work), str(path), cwd=root)
        git("--git-dir", str(path), "update-ref", "refs/lts-cache/main", pin, cwd=root)
        calls = []
        def get(route, *, repository):
            calls.append(route)
            return json.dumps(dict(object=dict(sha=pin)))
        def remote(*args, **kwargs):
            raise RateLimited()
        api = PublicGitHub(permissions(), get=get, metadata=remote, source_cache=SourceCache(path),
                           cooldown=Cooldown(root/"wait.sqlite", lambda: 100))
        self.assertEqual(api.revision(), pin)
        self.assertIn("theorem.lean", api.tree(pin))
        self.assertIn("True", api.source(pin, "theorem.lean"))
        self.assertEqual(calls, ["git/ref/heads/main"])
        with self.assertRaises(RateLimited):
            api.metadata("search/issues")
        self.assertIn("True", api.source(pin, "theorem.lean"))  # immutable local reads can continue
        with self.assertRaisesRegex(ConfigError, "cooldown"):
            api.revision()  # live evidence must not fall back to a local snapshot
        with self.assertRaisesRegex(ConfigError, "cooldown"):
            api.source("b"*40, "theorem.lean")  # a different revision is not silently substituted

    def test_comparison_cache_preserves_active_pin_and_mode_aware_tree(self):
        temp = Path(self.enterContext(TemporaryDirectory()))
        work = temp / "source"
        work.mkdir()
        def git(*args, cwd=work):
            return subprocess.check_output(["git", *args], cwd=cwd, stderr=subprocess.PIPE).decode().strip()
        git("init", "--template=")
        (work / "example.lean").write_text("first", encoding="utf-8")
        git("add", "example.lean")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "first")
        older = git("rev-parse", "HEAD")
        (work / "example.lean").write_text("second", encoding="utf-8")
        git("add", "example.lean")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "second")
        newer = git("rev-parse", "HEAD")
        path = temp / "cache.git"
        git("clone", "--bare", str(work), str(path), cwd=temp)
        git("--git-dir", str(path), "update-ref", "refs/lts-cache/main", newer, cwd=temp)
        git("--git-dir", str(path), "update-ref", "refs/lts-cache/comparison", older, cwd=temp)
        cache = SourceCache(path)
        self.assertEqual(cache.ref(), newer)
        self.assertEqual(cache.comparison_tree(older)["example.lean"][:2], ("100644", "blob"))
        self.assertNotEqual(cache.comparison_tree(older), cache.comparison_tree(newer))
        self.assertEqual(cache.ref(), newer)
        with self.assertRaisesRegex(ConfigError, "not pinned"):
            cache.comparison_tree("f"*40)

    def test_comparison_fetch_verifies_exact_sha_without_moving_main(self):
        cache = SourceCache(Path("/unused/cache.git"))
        older, current = "a"*40, "b"*40
        cache.present = lambda: True
        cache.ref = lambda: current
        cache.comparison_ref = lambda: None
        calls = []
        def git(*args, **kwargs):
            calls.append((args, kwargs))
            return SimpleNamespace(returncode=0, stdout=(older+"\n").encode())
        cache._run = git
        self.assertEqual(cache.sync_comparison(older)["revision"], older)
        self.assertEqual(calls[0][0][-1], older)
        self.assertIn("--filter=blob:none", calls[0][0])
        self.assertTrue(calls[0][1]["fetching"])
        self.assertEqual(calls[-1][0], ("update-ref", "refs/lts-cache/comparison", older))
        self.assertNotIn(("update-ref", "refs/lts-cache/main", older), [c[0] for c in calls])
        calls.clear()
        with self.assertRaisesRegex(ConfigError, "differs"):
            cache.sync_comparison("c"*40)
        self.assertEqual(len(calls), 2)
        self.assertFalse(any(c[0][0] == "update-ref" for c in calls))

    def test_sync_only_records_a_matching_main_from_fixed_origin(self):
        mirror = SourceCache(Path("/unused/cache.git"))
        calls = []
        pin = "a"*40
        mirror.present = lambda: True
        mirror.ref = lambda: None
        def git(*args, **kwargs):
            calls.append((args, kwargs))
            return SimpleNamespace(returncode=0, stdout=(pin+"\n").encode())
        mirror._run = git
        self.assertEqual(mirror.sync(pin)["revision"], pin)
        self.assertIn("https://github.com/lefttosolve2/open-math-agents.git", calls[0][0])
        self.assertEqual(calls[0][0][-1], "refs/heads/main")
        calls.clear()
        self.assertEqual(mirror.sync(pin, exact=True)["revision"], pin)
        self.assertEqual(calls[0][0][-1], pin)
        calls.clear()
        self.assertEqual(mirror.sync(pin, exact=True, tree_only=True)["revision"], pin)
        self.assertIn("--filter=blob:none", calls[0][0])
        calls.clear()
        with self.assertRaisesRegex(ConfigError, "moved"):
            mirror.sync("b"*40)
        self.assertEqual(len(calls), 2)
