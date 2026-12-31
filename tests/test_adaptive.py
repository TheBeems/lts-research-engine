import io
from pathlib import Path
from queue import Empty
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.studies.adaptive import advise, record, recover, retry_route, trial
from lts_research.config import ConfigError
from tools.studies.field_study import POLICIES
from lts_research.evaluation.probe_host import ProbeHost
from lts_research.memory.vault import archive
from tests.test_meter import totals, event


def history(vault, root, arm, grade="proof", revision="r"):
    target = dict(id=root+".H1", revision=revision, statement="s", definitions="d",
                  assumptions="a", snapshot="0"*64)
    model, *levels = POLICIES[arm]
    rows = [dict(model=model, effort=e, speed="standard", input=100, output=15,
                 cached=50, durationMs=20 if arm == "E" else 40) for e in levels[:2]]
    return record(vault, target, "lists", "induction", arm, grade, rows, "study")


proposal = dict(approved=True, tried="algebra", alternative="induction",
                step="Induct on the list length.", test="Check the empty list first.")


class Fake:
    deadline = on_usage = active = None

    def start(self, *args):
        return "thread"

    def turn(self, thread, model, effort, prompt, limit):
        return dict(model=model, effort=effort, answer="GAP" if effort != "max" else "PROOF",
                    id=effort, totals={})

    def interrupt(self):
        pass


class AdaptiveTests(unittest.TestCase):
    def test_vault(self):
        with TemporaryDirectory() as d:
            folder = Path(d)/"local"
            with archive(folder, "vault", create=True) as vault:
                refs = [history(vault, r, a) for r in ("x", "y") for a in "BE"]
                other = history(vault, "y", "E", revision="changed")
                failed = history(vault, "x", "B", "invalid")
                nested = [history(vault, path, arm) for path in
                          ("catalogue/alpha/r/x", "extra/alpha/r/y") for arm in "BE"]
            with archive(folder, "vault-read") as vault:
                def choose(ids, root="z", objective="credits"):
                    return advise(vault, ids, "lists", "induction", root, objective)["recommended"]
                self.assertEqual(choose(refs), "B")
                self.assertEqual(choose(refs, objective="time"), "E")
                self.assertEqual(choose([failed]+refs[1:]), "E")
                self.assertIsNone(choose(refs, root="x.H2"))
                self.assertIsNone(choose(nested, root="catalogue/alpha"))
                self.assertIsNone(choose(nested[:2]+refs[:2], root="alpha.R1.H2.lean"))
                with self.assertRaises(ConfigError):
                    choose(nested)
                self.assertIsNone(choose(refs[:-1]+[other]))
                self.assertIsNone(advise(vault, refs, "other", "induction", "z")["recommended"])
                with self.assertRaises(ConfigError):
                    choose(refs+refs)
        self.assertIsNone(advise(None, None, "lists", "induction", "z")["recommended"])

    def test_new_route(self):
        for bad in (None, "invalid", {}, dict(proposal, approved=False), dict(proposal, test=""),
                    dict(proposal, alternative="algebra"), dict(proposal, test=proposal["step"])):
            self.assertIsNone(retry_route(bad, 100))
        self.assertIsNone(retry_route(proposal, 44))
        for arm, seconds, expected in (("E", 150, 3), ("B", 150, 2), ("E", 20, 2)):
            log = []
            _, receipts = trial(Fake(), arm, "data", log.append, lambda: None,
                                lambda _: proposal, seconds=seconds)
            self.assertEqual(len(receipts), expected)
            self.assertEqual(log[-1]["event"], "completed")
            self.assertNotIn("data", str(log))

    def test_timeout_keeps_checkpoint(self):
        proc = type("FakeProcess", (), dict(stdin=io.BytesIO()))()
        host = ProbeHost(proc, ".")
        host.start = lambda *args: "t"
        events = [dict(id=1, result=dict(turn=dict(id="a"))), event("t", "a", "start"),
                  event("t", "a", "usage", totals(120)), Empty()]
        log = []
        with patch.object(host.messages, "get", side_effect=events), self.assertRaises(ConfigError):
            trial(host, "B", "private", log.append, lambda: None, lambda _: None)
        self.assertEqual([x["event"] for x in log], ["pending", "snapshot", "incomplete"])
        self.assertEqual(log[1]["cumulative"]["input"], 120)
        self.assertEqual(recover(log), dict(confirmedTurns=0, confirmedNet=0,
                                            lastObservedNet=140, totalNet=None))
        self.assertNotIn("private", str(log))
        self.assertIn(b"turn/interrupt", proc.stdin.getvalue())
        with self.assertRaises(ConfigError):
            trial(host, "B", "private", log.append, lambda: None, lambda _: None)

    def test_monotone_replay(self):
        events = []
        for i in range(2):
            events.append(dict(event="pending", step=i))
            counts = dict(input=100*(i+1), cached=40*i, output=10*(i+1))
            sample = dict(turn=str(i), cumulative=counts)
            events.extend([dict(sample, event="snapshot"), dict(sample, event="receipt", step=i)])
        self.assertIsNone(recover(events)["totalNet"])
        self.assertEqual(recover(events + [dict(event="completed", turns=2)])["totalNet"], 180)
        with self.assertRaises(ValueError):
            recover(events[:4] + [dict(events[4], turn="0")])
        with self.assertRaises(ValueError):
            recover(events[:4] + [dict(events[4], cumulative=dict(counts, input=90))])

    def test_deadline_before_dispatch(self):
        host = ProbeHost(type("FakeProcess", (), dict(stdin=io.BytesIO()))(), ".")
        log = []
        with patch("tools.studies.adaptive.monotonic", return_value=-1000), self.assertRaises(ConfigError):
            trial(host, "B", "data", log.append, lambda: None, lambda _: None, seconds=1)
        self.assertEqual(host.proc.stdin.getvalue(), b"")
        self.assertEqual(log, [dict(event="incomplete", confirmed=0)])
