from contextlib import redirect_stdout
from io import StringIO
import json
from math import comb
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lts_research.config import ConfigError
from tools.studies.cost_study import main, plan, run, summarize
from lts_research.evaluation.review_cost import efficiency, estimate
from tools.studies.review_screen import ASTRA, SOL
from tools.studies.review_workload import certificates, schedule, workload
from tests.test_effort_probe import Fake


class Reviewer(Fake):
    def __init__(self):
        super().__init__()
        self.sent = {}
        self.drops = set()

    def turn(self, thread, model, effort, prompt, limit):
        self.calls += 1
        self.i += 1
        cycle, panel, arm = list(schedule(4))[self.starts-1]
        rows = workload(cycle, panel)
        self.sent.setdefault((cycle, panel, self.i), []).append(prompt)
        if self.i == 1:
            reply = [f"{k} Check the domain" for k in rows]
        else:
            reply = [f"{k} {v['verdict']} Checked" for k,v in rows.items()]
            if self.starts in self.drops:
                self.balance -= 1
        return dict(id=str(self.calls), model=model, effort=effort, answer="\n".join(reply),
                    totals=dict(input=1000*self.i, cached=700*(self.i-1),
                                output=50*self.i, reasoning=30*self.i))


class CostStudy(unittest.TestCase):
    def test_offline_cli(self):
        from lts_research.cli import main as cli
        path = Path(self.enterContext(TemporaryDirectory()))/"sample.json"
        row = dict(phase=1, net=100, cumulativeNet=100, input=100, cached=30, output=30,
                   reasoning=5, seconds=0.1)
        path.write_text(json.dumps(dict(perRole=dict(reducer=dict(
            model=SOL, effort="high", turns=[row])))))
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(cli(["telemetry", str(path), "--standard-correct", "2",
                                  "--weekly-drop", "1", "--awarded-points", "4"]), 0)
        result = json.loads(out.getvalue())
        self.assertNotIn("rows", result)
        self.assertEqual(result["efficiency"]["pointsPerObservedPoint"], 4)
        self.assertEqual(result["efficiency"]["estimatedCredits"], .011075)

    def test_rate_card_and_efficiency(self):
        rows = [dict(model=ASTRA, input=32489, cached=29076, output=952,
                     reasoning=120, net=4365, durationMs=25883)]
        m = efficiency(rows, 24, 2, 5)
        self.assertEqual(m["estimatedCredits"], 1.92536)
        self.assertEqual(m["pointsPerObservedPoint"], 2.5)
        self.assertEqual(m["correctPerObservedPoint"], 12)
        self.assertEqual(m["correctPerHour"], 24*3600000/25883)
        self.assertEqual(m["netPerCorrect"], 4365/24)
        self.assertEqual(estimate([dict(model=SOL, input=61935, cached=57919,
                                        output=2144)]), .8815975)
        self.assertIsNone(estimate([dict(rows[0], model="unknown")]))
        self.assertIsNone(estimate([dict(rows[0], cached=None)]))
        self.assertIsNone(efficiency(rows, 24, 0)["correctPerObservedPoint"])
        self.assertIsNone(efficiency(rows, 0)["creditsPerCorrect"])
        self.assertIsNone(efficiency(rows, 24, 1)["pointsPerObservedPoint"])
        with self.assertRaises((ValueError, ConfigError)):
            efficiency([dict(rows[0], net=9)], 24)

    def test_direct_enumeration(self):
        for i in range(12):
            n, a = 11+2*i, 4+2*i
            rows = certificates(i)
            for bit in (0, 1):
                b, d, s = 3*(i+2)+1-bit, a+2-bit, 2*n+bit
                step, m, mult = 2*i+4-bit, 8*n+8, n+1-bit
                limit = a*d+i
                checks = [
                    sum((6*x-b) % (3*n) == 0 for x in range(3*n)) == 3,
                    sum(x%a==0 or x%d==0 for x in range(1, limit+1)) == limit//a+limit//d-1,
                    sum(x < s-x for x in range(s+1)) == s//2+1,
                    len({x*step % (4*step+4) for x in range(4*step+4)}) == 4*step+4,
                    all(j%2 != (s-j)%2 and comb(s,j)==comb(s,s-j) for j in range(s+1)),
                    len({(mult*x+i+1) % m for x in range(m)})==m]
                self.assertEqual([r["verdict"]=="OK" for r in rows[6*bit:6*bit+6]], checks)

    def test_panels_and_budget(self):
        self.assertEqual(len({r["question"] for p in range(6)
                              for r in workload(0,p).values()}), 72)
        h = Reviewer()
        h.drops = {3, 5}
        r = run(h, lambda s: None)
        self.assertEqual((r["stop"],r["pairs"],h.calls), ("observed-both",6,24))
        self.assertTrue(all(len(v)==2 and v[0]==v[1] for v in h.sent.values()))
        self.assertEqual(r["used"], 12*1400)
        for v in r["variants"].values():
            self.assertEqual((v["correct"],v["observedWeeklyDrop"]), (72,1))
        self.assertEqual(run(Reviewer(), lambda s: None, cycles=1)["stop"], "complete")
        partial = run(Reviewer(), lambda s: None, cap=16000)
        self.assertEqual((partial["used"],partial["pairs"],partial["unmatched"]), (1050,0,1))
        self.assertEqual(partial["stop"], "token-headroom")
        self.assertEqual(run(Reviewer(), lambda s: None, reserve=41)["used"], 0)

    def test_unmatched_costs_and_isolation(self):
        row = dict(model=SOL, input=4, cached=3, output=1, net=2)
        first = dict(cycle=0, panel=0, arm="B", casesDigest="x", protocolDigest="y",
                     stop="complete", turns=[row])
        other = dict(first, arm="E", protocolDigest="changed")
        result = summarize([first, other])
        self.assertEqual((result["used"], result["pairs"], result["unmatched"]), (4, 0, 2))
        self.assertEqual(result["variants"], {})
        with self.assertRaises(ConfigError):
            summarize([first, first])

    def test_reset_or_paid_access_stops_before_next_turn(self):
        class Changed(Reviewer):
            def limits(self):
                limits = super().limits()
                if self.calls:
                    if change == "reset":
                        limits["rateLimits"]["secondary"]["resetsAt"] += 30
                    elif change == "rising":
                        limits["rateLimits"]["secondary"]["usedPercent"] -= 1
                    else:
                        limits["rateLimits"]["credits"]["hasCredits"] = True
                return limits
        for change in ("reset", "rising", "credits"):
            host = Changed()
            with self.subTest(change=change), self.assertRaises(ConfigError):
                run(host, lambda s: None)
            self.assertEqual(host.calls, 1)

    def test_guardrails(self):
        with patch("lts_research.evaluation.probe_host.connect") as conn, patch("builtins.print"):
            self.assertEqual(main([]), 0)
            conn.assert_not_called()
        for args in ((5,300000,0), (1,300001,0), (1,15000,101)):
            with self.assertRaises(ConfigError):
                plan(*args)
        h = Reviewer()
        h.drops = {1,2,3}
        self.assertEqual(run(h, lambda s: None)["stop"], "weekly-budget")
        self.assertEqual(h.calls,6)
        class Reused(Reviewer):
            def start(self, *args):
                super().start(*args)
                return "same"
        with self.assertRaises(ConfigError):
            run(Reused(), lambda s: None)
