import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lts_research.config import ConfigError, fingerprint
from lts_research.evaluation.learning import capture, context, export, project, repeat_key, settle
from tools.studies.learning_bench import decision, fixture, history
from lts_research.store import Store
from lts_research.memory.vault import actor, archive, transfer


class Learning(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        with Store(self.root/"settings") as store:
            self.run = store.bind(dict(profileId="deep-research"))
        self.item = fixture(1)
        self.item["actor"] = actor(self.run, "sim", "reducer", "t")
        self.d = decision(1)
        self.item["observation"] = capture(self.run, self.item, self.d)
        self.ref = fingerprint(self.item)
        self.study = dict(experiment="pilot", cutoff=20000, split=12000)

    def test_profile_name_independent(self):
        with Store(self.root/"settings") as store:
            original = store.get("profile", "deep-research")["settings"]
            custom = store.save("profile", dict(original, name="Another name"))
            run = store.bind(dict(profileId=custom["id"]))
            self.assertEqual(context(self.run), context(run))
            for key, value in [("researchMode","quick"),("searchStrategy","quick-wins"),
                               ("teamId","advanced"),("profileId","formalization")]:
                self.assertNotEqual(context(run), context(store.bind(dict(profileId="deep-research") | {key:value})))

    def test_linked_archive_and_cutoff(self):
        workspace = self.root/"vault"
        with archive(workspace, "vault", create=True) as db:
            db.append(self.item, b"proof trace")
        transfer(workspace, self.root/"copy", "vault", False)
        with archive(self.root/"copy", "vault-read") as db:
            events = {self.ref:history()}
            for split, expected in [(12000,"official-reduction"),(5000,"pending")]:
                result = export(self.run, db, dict(self.study,split=split), events)
                self.assertEqual(result["rows"][0]["verdict"],expected)
                self.assertFalse(result["liveChanges"])
            drift = copy.deepcopy(self.run)
            drift["moduleDigest"] = "changed"
            with self.assertRaises(ConfigError):
                export(drift, db, self.study, events)
            self.assertEqual(db.read(self.ref), self.item)

    def test_withdrawal_and_cost(self):
        past = history()
        self.assertEqual(settle(self.d,past+past,13000), settle(self.d,past,13000))
        self.assertTrue(settle(self.d,past,13000)["liveEdge"])
        self.assertFalse(settle(self.d,past[:-1],13000)["liveEdge"])
        withdrawn = dict(past[2], event=dict(past[2]["event"], sequence=2, value="withdrawn"))
        self.assertFalse(settle(self.d,past+[withdrawn],13000)["independent"])
        self.assertEqual(settle(self.d,past+[dict(withdrawn, dependency="new")],13000)["verdict"],"pending")
        self.d["teamTokens"] = None
        self.assertIsNone(project(self.ref,self.item,past,13000)["tokens"])
        self.assertEqual(settle(dict(self.d,scope=None), [dict(past[0],event="no-progress")],
                                13000)["verdict"],"no-progress")

    def test_known_cost_floor_with_incomplete_counters(self):
        for inputs, outputs, floor in ((1000, 500, 1500), (1000, None, 1000), (None, 500, 500)):
            for cached in (None, 100):
                item = dict(self.item, usage=dict(input=inputs, output=outputs, cached=cached))
                with self.assertRaises(ConfigError):
                    capture(self.run, item, dict(self.d, teamTokens=floor-1))
                for total in (None, floor):
                    obs = capture(self.run, item, dict(self.d, teamTokens=total))
                    self.assertEqual(obs["decision"]["teamTokens"], total)

    def test_repeat_key(self):
        for field in ("mechanism","falsifier"):
            item = copy.deepcopy(self.item)
            self.assertEqual(repeat_key(self.item), repeat_key(item))
            item["facts"][field] += " changed"
            self.assertNotEqual(repeat_key(self.item), repeat_key(item))
        other = copy.deepcopy(self.item)
        other["observation"]["cohort"]["versions"][self.d["arm"]] = "v2"
        self.assertNotEqual(repeat_key(self.item), repeat_key(other))

    def test_revocation(self):
        run = copy.deepcopy(self.run)
        run["permissions"]["roles"]["researcher"]["skills"].clear()
        with self.assertRaises(ConfigError):
            capture(run, self.item, self.d)
        for override in (dict(learning="off"), dict(storage="vault-read"), dict(storage="none")):
            run = dict(self.run,permissions=self.run["permissions"] | override)
            with self.assertRaises(ConfigError):
                export(run, None, self.study, {})
            with self.assertRaises(ConfigError):
                capture(run, self.item, self.d)
