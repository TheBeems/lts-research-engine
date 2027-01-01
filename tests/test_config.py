from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from itertools import product
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lts_research.cli import main
from lts_research.config import (ConfigError, EMPTY, MODES, PROVIDERS, STRATEGIES, TEMPLATES,
                                 parse, resolve_profile, schemas, validated)
from lts_research.store import Store


class Settings(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def cli(self, *args, fail=False):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = main(["--config-dir", str(self.root), *map(str, args)])
        self.assertEqual(status, int(fail), err.getvalue())
        if fail:
            self.assertFalse(out.getvalue())
            return err.getvalue()
        return json.loads(out.getvalue())

    def test_matrix_preserves_grants_across_324_runs(self):
        with Store(self.root) as db:
            empty = db.save("profile", dict(EMPTY, name="Blank"))
            profiles = ["quick-research", "deep-research", "formalization", empty["id"]]
            expected = {p: resolve_profile(db.get("profile", p)["settings"]) for p in profiles}
            seen = set()
            for p, t, mode, strategy in product(profiles, TEMPLATES["team"], MODES, STRATEGIES):
                request = dict(profileId=p, teamId=t, researchMode=mode, searchStrategy=strategy)
                result = db.bind(request)
                self.assertEqual(result["permissions"], expected[p])
                self.assertEqual({key: result[key] for key in request}, request)
                self.assertFalse(result["permissions"]["localLean"]["effective"])
                self.assertFalse(result["execution"])
                if strategy == "own-tree-close":
                    self.assertIn("owner evidence", result["missingInputs"])
                seen.add(result["digest"])
            self.assertEqual(len(seen), 324)
            self.assertIn("atlas.list", db.bind({"profileId": empty["id"]})["missingInputs"])

    def test_saved_copy_and_independent_choices(self):
        original = self.cli("profile", "show", "deep-research")
        personal = self.cli("profile", "save-as", "deep-research", "Mine", "--disable", "hawktalk")
        key = personal["id"]
        scout = self.cli("profile", "explain", key, "--role", "scout")
        route = scout["roles"]["scout"]["operations"]["problem.search"]
        self.assertEqual((route["primary"], route["fallbacks"]), ("sqlite", ["snapshot"]))
        self.cli("profile", "edit", key, "--revision", 1, "--disable", "sqlite")
        self.cli("run", "select", "--profile", key, "--team", "solo",
                 "--mode", "focused", "--strategy", "one-proof-away")
        self.cli("run", "select", "--team", "advanced")
        self.cli("run", "select", "--mode", "quick")
        pinned = self.cli("run", "bind", "--strategy", "counterexample")
        self.assertEqual(pinned["profileRevision"], 2)
        self.assertEqual((pinned["teamId"], pinned["researchMode"], pinned["searchStrategy"]),
                         ("advanced", "quick", "counterexample"))
        search = pinned["permissions"]["roles"]["scout"]["operations"]["problem.search"]
        self.assertEqual(search["primary"], "snapshot")
        self.assertFalse(search["fallbacks"])
        self.assertEqual(pinned["digest"], self.cli("run", "preview")["digest"])
        self.cli("profile", "rename", key, "New", "--revision", 2)
        reset = self.cli("profile", "reset", key, "--revision", 3)
        self.assertEqual(reset["settings"], dict(original["settings"], name="New"))
        self.cli("run", "select", "--profile", "deep-research")
        self.cli("profile", "delete", key, "--revision", 4, "--confirm")
        self.assertEqual(pinned, self.cli("run", "show", pinned["runId"]))
        self.assertEqual(original, self.cli("profile", "show", "deep-research"))
        self.cli("profile", "show", key, fail=True)
        self.cli("profile", "edit", "deep-research", "--revision", 1, fail=True)

    def test_blank_settings_and_routes(self):
        p = self.cli("profile", "new", "Manual")
        self.assertFalse(p["settings"]["providers"])
        self.assertFalse(p["settings"]["localLean"]["enabled"])
        self.cli("profile", "save", p["id"], "--revision", 1, "--enable", "sqlite",
                 "--enable", "snapshot", "--set", "/routes/problem.search", '["snapshot","sqlite"]',
                 "--set", "/roles/scout", '{"operations":["problem.search"],"skills":["lean4/draft"]}',
                 "--set", "/performance/cache", "false", "--set", "/storage", '"vault"',
                 "--set", "/learning", '"observe"', "--set", "/output", '"full"')
        plan = self.cli("profile", "explain", p["id"], "--unavailable-provider", "snapshot")
        self.assertFalse(plan["performance"]["cache"])
        self.assertEqual(plan["roles"]["scout"]["operations"]["problem.search"]["primary"], "sqlite")
        self.cli("profile", "edit", p["id"], "--revision", 2, "--set", "/routes/problem.search", "[]")
        self.assertEqual(self.cli("profile", "explain", p["id"], "--role", "scout")["schemas"], [])

    def test_interrupted_transaction_and_stale_client(self):
        with Store(self.root) as a, Store(self.root) as b:
            original = a.save("profile", dict(EMPTY, name="Custom"))
            key = original["id"]
            with patch("lts_research.document.replace", side_effect=OSError("interrupted")):
                with self.assertRaises(OSError):
                    a.save("profile", dict(EMPTY, name="Broken"), key=key, expected=1)
            self.assertEqual(b.get("profile", key), original)
            b.save("profile", dict(EMPTY, name="Later"), key=key, expected=1)
            with self.assertRaisesRegex(ConfigError, "Stale"):
                a.save("profile", original["settings"], key=key, expected=1)
            with self.assertRaises(ConfigError):
                a.delete("profile", key, 2, False)
            self.assertEqual(a.get("profile", key)["revision"], 2)
            for name in ("later", "  ", "Deep research"):
                with self.assertRaises(ConfigError):
                    a.save("profile", dict(EMPTY, name=name))

    def test_team_round_trip_and_limit(self):
        team = self.cli("team", "duplicate", "balanced", "My team", "--set", "/maxActiveAgents", "2",
                        "--set", "/specialists/strategist/allowOpeningPlan", "true")
        before = deepcopy(team["settings"])
        team = self.cli("team", "edit", team["id"], "--revision", 1,
                        "--set", "/lead/reasoningEffort", '\"medium\"')
        self.assertEqual(team["settings"], dict(before, lead=dict(model="gpt-6.3-astra", reasoningEffort="medium")))
        from lts_research import native
        import tomllib
        generated = native.files_for(team["settings"])
        self.assertEqual(tomllib.loads(generated[native.CONFIG])["model_reasoning_effort"], "medium")
        self.cli("team", "edit", team["id"], "--revision", 2,
                 "--set", "/lead/reasoningEffort", '\"low\"', fail=True)
        self.assertEqual(self.cli("team", "show", team["id"]), team)
        path = self.root / "shared.json"
        self.cli("team", "export", team["id"], path)
        self.cli("team", "export", team["id"], path, fail=True)
        copy = self.cli("team", "import", path, "--name", "Imported")["imported"][0]
        self.assertNotEqual(team["id"], copy["id"])
        self.assertEqual(copy["settings"], dict(team["settings"], name="Imported"))
        restricted = self.cli("team", "explain", copy["id"], "--limit", 1)
        self.assertEqual(restricted["effectiveLimit"], 1)
        self.assertEqual(restricted["workers"]["reducer"]["status"], "delegation disabled")
        missing = self.cli("team", "explain", copy["id"], "--unavailable-model", "gpt-6.3-astra")
        self.assertEqual(missing["effectiveLimit"], 0)
        self.cli("team", "rename", copy["id"], "Later", "--revision", 1)
        self.cli("team", "reset", copy["id"], "--revision", 1, fail=True)
        self.cli("team", "delete", copy["id"], "--revision", 2, "--confirm")
        self.assertEqual(len(self.cli("team", "list")["items"]), 4)

    def test_legacy_and_import_boundaries(self):
        with Store(self.root) as db:
            v1 = {"schemaVersion": 1, "profiles": {"legacy": dict(EMPTY, providers=["snapshot"])}}
            item = db.import_data("profile", v1)[0]
            self.assertEqual(item["settings"]["providers"], ["snapshot"])
            legacy = dict(schemaVersion=1, profileId=item["id"], researchMode="quick",
                          searchStrategy="balanced")
            result = db.bind({}, document=legacy)
            self.assertEqual(result["teamId"], "solo")
            self.assertFalse(result["permissions"]["localLean"]["enabled"])
            v1["profiles"] = {"ok": EMPTY, "bad": dict(EMPTY, providers=["removed"])}
            with self.assertRaisesRegex(ConfigError, "provider"):
                db.import_data("profile", v1)
            self.assertEqual(len(db.listing("profile")), 4)
        enabled = self.cli("profile", "save-as", "formalization", "Local", "--lean", "on")
        lean = self.cli("profile", "explain", enabled["id"])["localLean"]
        self.assertTrue(lean["enabled"])
        self.assertFalse(lean["effective"])
        dest = self.root / "export.json"
        self.cli("profile", "export", enabled["id"], dest)
        imported = self.cli("profile", "import", dest, "--name", "Remote")["imported"][0]
        self.assertFalse(imported["settings"]["localLean"]["enabled"])

    def test_invalid_profiles_teams_and_runs(self):
        broken = self.root / "null.json"
        broken.write_text("null")
        self.cli("run", "bind", "--file", broken, fail=True)
        with self.assertRaises(ConfigError):
            parse('{"key":1,"key":2}')
        for patch_data in ({"token": "private"}, {"localLean": {"enabled": "true"}},
                           {"roles": {"lead": {"skills": ["unknown"], "operations": []}}},
                           {"network": 1}, {"learning": "observe"}, {"providers": ["sqlite", "sqlite"]},
                           {"routes": {"lemma.read": ["sqlite"]}}, {"teamId": "solo"}):
            with self.assertRaises(ConfigError):
                validated("profile", dict(EMPTY, name="Trial", **patch_data))
        for path, value in (("/lead/model", '"unknown"'), ("/lead/reasoningEffort", '"invalid"'),
                            ("/maxActiveAgents", "6"), ("/specialists/strategist/allowOpeningPlan", "1"),
                            ("/specialists/other", "{}"), ("/lead", "{}")):
            self.cli("team", "save-as", "advanced", "Bad", "--set", path, value, fail=True)
        self.cli("run", "select", "--team", "unknown", fail=True)
        self.assertEqual(self.cli("run", "preview")["teamId"], "balanced")

    def test_comparison_repeat_decisions_and_audited_schema_costs(self):
        from lts_research.config import fingerprint
        from tools.studies.config_bench import LIMITS_MS, SCHEMA_TOKENS, decision, payloads
        # Keep the exact audited token contract without rerunning the 324-run benchmark.
        self.assertEqual({key: SCHEMA_TOKENS[fingerprint(value)] for key, value in payloads().items()},
                         {"all": 550, "scout": 188})
        sample = dict(n=100, median_ns=1, p95_ns=2, max_ns=3)
        cases = {name: [dict(sample, n=20 if name == "cold" else 100)] for name in LIMITS_MS}
        self.assertTrue(decision(cases))
        miss = dict(sample, p95_ns=10_000_000, max_ns=10_000_000)
        cases["team"] = [miss, sample, miss]
        self.assertFalse(decision(cases))
        cases["team"] = [miss, sample, sample]
        self.assertTrue(decision(cases))

    def test_zero_external_effects_and_no_disabled_schemas(self):
        with patch("subprocess.Popen") as process, patch("socket.socket") as network, \
                patch("netrc.netrc") as credentials, patch("urllib.request.urlopen") as http:
            for provider in PROVIDERS:
                profile = deepcopy(TEMPLATES["profile"]["deep-research"])
                profile["providers"] = [p for p in PROVIDERS if p != provider]
                plan = resolve_profile(profile)
                for role in plan["roles"]:
                    self.assertNotIn(provider, [s["provider"] for s in schemas(plan, role)])
            offline = resolve_profile(dict(TEMPLATES["profile"]["deep-research"], network=False))
            self.assertEqual(offline["providers"]["wiki-http"], "denied")
            self.assertEqual(offline["roles"]["scout"]["operations"]["atlas.list"]["primary"], "snapshot")
            self.assertIsNone(offline["roles"]["researcher"]["operations"]["lemma.read"]["primary"])
            self.assertNotIn("atlas.list", offline["roles"]["reviewer"]["operations"])
            self.assertEqual(schemas(offline, "reviewer"), [])
            # Actual profile resolver, not a second implementation of its grants.
            preview = deepcopy(TEMPLATES["profile"]["formalization"])
            preview["providers"].append("lts-cli")
            for op in PROVIDERS["lts-cli"]:
                preview["routes"][op] = ["lts-cli"]
                self.assertNotIn(op, resolve_profile(preview)["roles"]["lead"]["operations"])
                preview["roles"]["lead"]["operations"].append(op)
                resolved = resolve_profile(preview)["roles"]
                self.assertEqual(resolved["lead"]["operations"][op]["primary"], "lts-cli")
                self.assertNotIn(op, resolved["formalizer"]["operations"])
            self.assertEqual(resolved["lead"]["operations"]["verification.read"]["primary"], "github-evidence")
            self.assertNotIn("verification.read", resolved["formalizer"]["operations"])
            self.assertIn("lean4/draft", resolved["formalizer"]["skills"])
            self.cli("profile", "new", "Offline")
            self.cli("team", "new", "Lead only")
            self.cli("run", "select", "--team", "solo")
            self.cli("run", "bind", "--profile", "formalization")
            for spy in (process, network, credentials, http):
                spy.assert_not_called()
