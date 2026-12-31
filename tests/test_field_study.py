import io
import json
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.studies.field_study import POLICIES, assess, main, plan, schedule


def sample(size=2):
    targets = [dict(target=f"test{i}", revision="1"*40, statement="2"*40, reduction="3"*40,
                    digest=f"{i:064x}") for i in range(size)]
    frozen = plan(targets)
    runs, reviews = [], {}
    for i, job in enumerate(frozen["jobs"]):
        model, *levels = POLICIES[job["arm"]]
        rows = [dict(id=f"{i}/{j}", model=model, effort=effort, speed="standard",
                     input=120, cached=100, output=10, reasoning=8, net=30, durationMs=500)
                for j, effort in enumerate(levels)]
        runs.append(dict(job, thread=f"t{i}", answer=str(i), before=90-i, after=89-i,
                         reset=1000, initial="GAP", turns=rows))
        reviews[str(i)] = "proof"
    return targets, dict(plan=frozen["plan"], runs=runs), reviews


class FieldStudy(unittest.TestCase):
    def test_matched(self):
        targets, evidence, reviews = sample()
        reviews.update({"0": "partial", "1": "finite-verified", "3": "invalid"})
        report = assess(targets, evidence, reviews)
        self.assertTrue(report["complete"])
        self.assertEqual(report["pairs"], 2)
        b, e = (report["policies"][arm] for arm in "BE")
        self.assertEqual((b["correct"], b["netPerCorrect"]), (0, None))
        self.assertEqual((e["proofsOrRefutations"], e["correct"], e["escalations"]), (1, 2, 2))
        self.assertAlmostEqual(e["creditsPerCorrect"], .045)
        self.assertEqual(e["observedWeeklyDrop"], 2)
        for key in ("correctPerObservedPoint", "pointsPerObservedPoint", "officialAcceptances"):
            self.assertIsNone(e[key])

    def test_no_retry_and_between_task_change(self):
        targets, evidence, reviews = sample()
        runs = evidence["runs"]
        runs[0]["after"] = runs[0]["before"]
        for run in runs[1:3]:
            run.update(initial="PROOF", turns=run["turns"][:2])
        report = assess(targets, evidence, reviews)
        self.assertEqual(report["outsideTasks"], 1)
        self.assertEqual(report["policies"]["E"]["escalations"], 0)
        self.assertEqual(report["policies"]["B"]["observedWeeklyDrop"], 1)

    def test_interrupted(self):
        targets, evidence, reviews = sample()
        del reviews["1"]
        report = assess(targets, evidence, reviews)
        self.assertEqual((report["pairs"], report["unmatched"]), (1, 2))
        self.assertEqual(report["allMeasuredNet"], 300)
        self.assertFalse(report["complete"])
        evidence["runs"] = evidence["runs"][:1]
        self.assertEqual(assess(targets, evidence, {})["policies"], {})
        evidence["runs"][0]["turns"][0]["net"] += 1
        with self.assertRaises(ValueError):
            assess(targets, evidence, {})

    def test_timeout_keeps_measured_work_and_later_pairs(self):
        targets, evidence, reviews = sample()
        run = evidence["runs"][1]
        run["turns"].pop()
        run.update(status="timeout", answer=None, thread=None)
        with self.assertRaises(ValueError):
            assess(targets, evidence, reviews)
        del reviews["1"]
        report = assess(targets, evidence, reviews)
        self.assertEqual(report["unmeteredTimeouts"], {"E": 1})
        self.assertEqual((report["pairs"], report["unmatched"]), (1, 2))
        self.assertFalse(report["complete"])
        self.assertEqual(report["allMeasuredNet"], 270)
        self.assertGreater(report["measuredCredits"], report["policies"]["E"]["estimatedCredits"])
        self.assertIsNone(report["allEstimatedCredits"])
        for change in (dict(initial="PROOF"), dict(answer="lost"), dict(status="unknown")):
            with self.assertRaises(ValueError):
                assess(targets, dict(evidence, runs=evidence["runs"][:1] + [dict(run, **change)]), {})
        run.update(turns=[], initial=None)
        self.assertEqual(assess(targets, evidence, reviews)["allMeasuredNet"], 210)

    def test_pins_and_bindings(self):
        targets, evidence, reviews = sample()
        for change in (dict(revision="bad"), dict(target="test1"), dict(digest="0"*63+"1")):
            with self.assertRaises(ValueError):
                schedule([dict(targets[0], **change), targets[1]])
        with self.assertRaises(ValueError):
            schedule(targets[:1])
        for bad in (dict(reviews, extra="proof"), dict(reviews, **{"1": "pass"})):
            with self.assertRaises(ValueError):
                assess(targets, evidence, bad)
        targets[0]["revision"] = "4"*40
        with self.assertRaises(ValueError):
            assess(targets, evidence, reviews)

    def test_inconsistent_receipts(self):
        for change in (dict(thread="t0"), dict(answer="0"), dict(before=90), dict(reset=1003),
                       dict(window=1), dict(packet="bad"), dict(initial="PROOF"), dict(arm="B")):
            targets, evidence, reviews = sample()
            evidence["runs"][1].update(change)
            with self.assertRaises(ValueError):
                assess(targets, evidence, reviews)
        for change in (dict(model="other"), dict(effort="max"), dict(speed="fast"),
                       dict(cached=121), dict(reasoning=11), dict(id="0/0"), dict(durationMs=True)):
            targets, evidence, reviews = sample()
            evidence["runs"][1]["turns"][0].update(change)
            with self.assertRaises(ValueError):
                assess(targets, evidence, reviews)

    def test_cli(self):
        with TemporaryDirectory() as folder:
            files = [Path(folder)/f"{i}.json" for i in range(3)]
            for path, obj in zip(files, sample()):
                path.write_text(json.dumps(obj))
            a, b, c = map(str, files)
            with redirect_stdout(io.StringIO()) as output:
                main([a])
            self.assertEqual(json.loads(output.getvalue())["plan"], sample()[1]["plan"])
            with redirect_stdout(io.StringIO()) as output:
                main([a, "--evidence", b, "--reviews", c])
            self.assertTrue(json.loads(output.getvalue())["complete"])
            files[2].write_text('{"1":"proof","1":"open"}')
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main([a, "--evidence", b, "--reviews", c])
