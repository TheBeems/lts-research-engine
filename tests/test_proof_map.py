from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from lts_research import proof_map as maps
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
