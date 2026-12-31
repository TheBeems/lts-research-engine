import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from lts_research.config import ConfigError
from tools.studies.review_screen import ARMS, cases, grade, main, parse_lines, plan, prompts, run
from tests.test_effort_probe import Fake


class ScreenHost(Fake):
    def __init__(self):
        super().__init__()
        self.sent = []
        self.rows = cases("screen", 17)

    def turn(self, thread, model, effort, prompt, limit):
        self.sent.append(prompt)
        self.calls += 1
        self.i += 1
        if self.i == 1:
            reply = [f"{k} Check the domain" for k in self.rows]
        elif self.i == 2:
            reply = [f"{k} {v['verdict'] if k != '02' else 'UNSURE'} Test parity" for k,v in self.rows.items()]
        else:
            reply = ["02 BAD Even and odd never coincide"]
        return dict(id=str(self.i), model=model, effort=effort, answer="\n".join(reply),
                    totals=dict(input=1000*self.i, cached=700*(self.i-1),
                                output=50*self.i, reasoning=30*self.i))


class Screen(unittest.TestCase):
    def test_splits_and_no_answer_key(self):
        seen = set()
        for split, size in (("screen", 12), ("development", 36), ("holdout", 12)):
            items = cases(split, 17)
            self.assertEqual(plan(17, split)["cases"], size)
            self.assertEqual(len(items), size)
            self.assertEqual(len({t["family"] for t in items.values()}), 6)
            self.assertEqual(sum(r["verdict"] == "OK" for r in items.values()), size//2)
            blind, review = prompts(items)
            for row in items.values():
                self.assertNotIn(row["question"], seen)
                seen.add(row["question"])
                self.assertNotIn(row["proposal"], blind)
                self.assertNotIn(row["reason"], blind + review)
        self.assertEqual(len(seen), 60)
        with self.assertRaises(ConfigError):
            plan(17, "unknown")
        self.assertEqual(plan(17)["order"], list("DECAB"))
        self.assertEqual(plan(17)["casesDigest"], "176dbe45980e54fd1dd2c960e5f65366ff0972da426b4201c8ade6f259e7f5d3")
        with patch("lts_research.evaluation.probe_host.connect") as conn, redirect_stdout(io.StringIO()):
            self.assertEqual(main([]), 0)
            conn.assert_not_called()

    def test_errors_are_separate(self):
        items = cases("screen", 17)
        labels = {k:v["verdict"] for k,v in items.items()}
        labels.update({"01":"BAD", "02":"OK", "03":"UNSURE"})
        self.assertEqual(grade(items, labels), dict(correct=9, missed=["02"],
                                                  rejectedValid=["01"], unresolved=["03"]))
        for reply in ("01 BAD reason\n01 OK repeated", "02 OK stray", "01 BAD", "01 BADGER miss"):
            self.assertFalse(parse_lines(reply, ["01"]))

    def test_screen_witnesses(self):
        # Independently check the sharp points in the frozen, seed-17 screen.
        from math import gcd
        evens = {2*k for k in range(12)}
        odds = {2*k+1 for k in range(12)}
        self.assertTrue(evens.isdisjoint(odds))
        f, g = (0, 0, 0), (1, 0, 0)
        self.assertEqual(f[1:], g[1:])
        self.assertNotEqual(f[1-1], g[1-1])
        self.assertEqual((gcd(15, 6), 15**2 % 24), (3, 9))
        p = lambda n: n - 1
        self.assertTrue(all(p(x) > 0 for x in range(2, 8)) and p(0) < 0)
        # N = 3q+r gives the prefix sum 3q for every remainder.
        prefix = 0
        for n in range(1, 101):
            prefix += 3 if n % 3 == 0 else 0
            self.assertEqual(prefix, 3*(n//3))
            self.assertLessEqual(prefix, n)
        self.assertEqual((3//2)**2, 1)
        self.assertEqual((3**2)//4, 2)
        self.assertNotEqual(max(0-1, 0)+1, 0)
        rows = cases("screen", 17)
        self.assertEqual([k for k,v in rows.items() if v["verdict"] == "BAD"],
                         ["02", "03", "05", "06", "10", "12"])

    def test_holdout_witnesses_and_frozen_key(self):
        # Seed 18. Both sign events are certain, yet X = Y uniform on {1, 2}
        # has nonzero variance. Compare 4 E[XY] and 4 E[X]E[Y] exactly.
        values = (1, 2)
        self.assertTrue(all(x > 0 for x in values))
        self.assertNotEqual(2*sum(x*x for x in values), sum(values)**2)
        # Conjugating (12) by (123) gives (23), outside <(12)>.
        cycle, swap = (1, 2, 0), (1, 0, 2)
        conjugate = tuple(cycle[swap[cycle.index(i)]] for i in range(3))
        self.assertEqual(conjugate, (0, 2, 1))
        self.assertNotIn(conjugate, ((0, 1, 2), swap))
        # The proposed witness 104 fails the digit sum premise.
        self.assertEqual(sum(map(int, "104")) % 9, 5)
        # Other refutations: evens vs odds, x^3 at zero, p(n) := n = 1, Q in R.
        rows = cases("holdout", 18)
        self.assertEqual([k for k, v in rows.items() if v["verdict"] == "BAD"],
                         ["01", "02", "03", "05", "08", "10"])
        self.assertEqual(plan(18, "holdout")["casesDigest"],
                         "5f5d09c88dd012d37afcf39943d0683d49d993ee1bfed1178d4ffb709ea6e96b")

    def test_only_doubt_triggers_escalation(self):
        host = ScreenHost()
        snapshots = []
        r = run(host, 17, 0, lambda s:snapshots.append(dict(s)))
        self.assertEqual((host.starts, host.calls), (5,13))
        self.assertTrue(r["comparable"])
        self.assertEqual(r["used"], 5*1050+8*350)
        self.assertEqual(r["variants"]["D"]["correct"], 12)
        self.assertEqual(r["variants"]["A"]["unresolved"], ["02"])
        self.assertEqual(r["variants"]["C"]["metrics"]["reasoning"], 90)
        self.assertIsNone(snapshots[-1]["pending"])
        for arm, (_, *levels) in ARMS.items():
            rows = [t for t in snapshots[-1]["turns"] if t["arm"] == arm]
            self.assertEqual(len(set(t["threadDigest"] for t in rows)), 1)
            self.assertEqual([r["effective"] for r in rows], levels[:3])
        self.assertEqual(len(set(t["threadDigest"] for t in snapshots[-1]["turns"])), 5)
        self.assertEqual(len(set(t["prompt"] for t in snapshots[-1]["turns"] if t["step"] == 2)), 1)

    def test_no_proposals_after_bad_requirements(self):
        host = ScreenHost()
        send = host.turn
        with patch.object(host, "turn", side_effect=lambda *a: dict(send(*a), answer="01 partial")):
            r = run(host, 17, 0, lambda _:None)
        self.assertFalse(r["comparable"])
        self.assertEqual(host.calls, 5)
        self.assertEqual(r["used"], 5250)
        self.assertEqual(len(set(host.sent)), 1)

    def test_reserve_and_transport_failure(self):
        host = ScreenHost()
        r = run(host, 17, 41, lambda _:None)
        self.assertEqual((r["stop"], host.starts), ("weekly-reserve", 0))
        r = run(host, 17, 0, lambda _:None, 15000)
        self.assertEqual((r["stop"], host.calls), ("token-headroom", 1))
        self.assertFalse(r["comparable"])
        with self.assertRaises(ConfigError):
            run(host, 17, 0, lambda _:None, 150001)
        snapshots = []
        with patch.object(host, "turn", side_effect=OSError), self.assertRaises(OSError):
            run(host, 17, 0, lambda s:snapshots.append(dict(s)))
        self.assertEqual(snapshots[-1]["stop"], "unconfirmed")
        self.assertTrue(snapshots[-1]["pending"])
