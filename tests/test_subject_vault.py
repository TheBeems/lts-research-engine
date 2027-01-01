from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from lts_research.memory.subject_vault import FLAGS, SOURCES, chat_history, read, record, report, screen


def observation(**changes):
    row = dict(id="obs-1", round="round-1", subject="math", target="same-id", revision="rev1",
               method="proof", route="step", bucket="coverage", verifier="lean", path="Proof.lean",
               source="desk-ref", result="bound 1", subfield="geometry", agentSeconds=300, wallSeconds=100,
               tags=["geometry"], related=[], **dict.fromkeys(FLAGS, False))
    return dict(row, **changes)


class Observations(TestCase):
    def test_sidecar_is_additive(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            chat = root / "vault/chat"
            chat.mkdir(parents=True)
            old = chat / "old.json"
            content = b'{"items":[{"target":"same-id"}]}'
            old.write_bytes(content)
            record(root, observation(verified=True))
            with self.assertRaises(FileExistsError):
                record(root, observation())
            with self.assertRaises(ValueError):
                record(root, observation(id="../a"))
            self.assertEqual(old.read_bytes(), content)
            self.assertIsNone(next(chat_history(root))["subject"])
            summary = report(read(root))["math"]
            self.assertEqual((summary["verified"], summary["credited"], summary["merged"]), (1, 0, 0))
            self.assertIsNone(summary["cost"])
            (root/"vault/subjects-v1").rename(root/"backup")
            self.assertFalse(read(root))
            self.assertEqual(old.read_bytes(), content)

    def test_screen_exact_contribution(self):
        rows = [observation()]
        data = dict(subject="physics", target="same-id", result="bound 1", sources={})
        self.assertEqual(screen(data, rows)["status"], "incomplete")
        for name in SOURCES:
            data["sources"][name] = dict(subject="physics", target="same-id", complete=True,
                                         reference=name+"-ref", results=[])
        self.assertEqual(screen(data, rows)["status"], "review")
        data["sources"]["batches"]["results"] = ["bound 1"]
        self.assertEqual(screen(data, rows)["status"], "duplicate")
        data["result"] = "bound 2"
        self.assertEqual(screen(data, rows)["status"], "compare")
        data["difference"] = "stronger bound"
        self.assertEqual(screen(data, rows)["status"], "review")

    def test_repeated_duplicate_and_missing_evidence(self):
        rows = [observation(duplicate=True)]
        data = dict(subject="math", target="same-id", result="bound 1", sources={})
        self.assertEqual(screen(data, rows)["status"], "duplicate")
        for entry in (None, 1, dict(complete=True, subject="math", target="same-id",
                                    results=[""], reference="ref")):
            data["sources"]["open"] = entry
            self.assertIn("open", screen(data, [])["missing"])
        with TemporaryDirectory() as folder, self.assertRaises(ValueError):
            record(Path(folder).resolve(), observation(credited=True))
