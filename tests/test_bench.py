from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from tools.studies import fixtures, suite
from tools.studies.benchmark import distribution
from tools.studies.offline_bench import main
from lts_research.ledger import canonical, digest


class Reference(unittest.TestCase):
    def test_rebuild_twice_and_detect_corrupt_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            self.assertEqual(suite.generate(a), suite.generate(b))
            answer = suite.verify(a)
            self.assertEqual(answer["manifest"], json.loads((b / "manifest.json").read_bytes()))
            for n in (1, 3, 5):
                data = answer["traces"][str(n)]
                self.assertEqual(data["metrics"]["events"], 10_000)
                self.assertEqual(data["cost"]["tokens"], 2500 * 11)
                self.assertEqual(data["cost"]["peak_slots"], n)
            (b / "events-1.jsonl").write_bytes(b"broken")
            with self.assertRaisesRegex(ValueError, "digest"):
                suite.verify(b)
            with self.assertRaises(FileExistsError):
                suite.generate(a)

    def test_boundaries(self):
        targets = list(fixtures.targets())
        self.assertEqual(len(targets), 10_000)
        self.assertEqual(len({t["id"] for t in targets}), len(targets))
        self.assertEqual(targets[2]["statement"], targets[3]["statement"])
        self.assertEqual(targets[2]["siblings"], ["catalogue/0/R1/R3"])
        self.assertEqual(targets[3]["status"], "missing")
        self.assertEqual(targets[7]["ancestors"], ["extra/1", "extra/1/R1"])
        self.assertEqual(targets[-1]["id"], "extra/2499/R1/R3")
        rows = list(fixtures.catalogue())
        self.assertEqual(len(rows), 4000)
        self.assertEqual(len(fixtures.QUERIES), 16)
        self.assertEqual(suite.scan(rows, ""), {"rows": [], "total": 0, "more": False})
        self.assertEqual(suite.scan(rows, "unique-0197")["rows"][0]["decl"], "Decl.197")
        self.assertEqual(suite.scan(rows, "∀")["total"], 500)
        self.assertEqual([x["id"] for x in suite.scan(rows, "prime")["rows"]],
                         ["p0003", "p0011", "p0019", "p0027", "p0035"])
        self.assertTrue(suite.scan(rows, "prime")["more"])
        self.assertFalse(suite.scan(rows, "prime", offset=495)["more"])

    def test_report_integrity(self):
        reference = digest(canonical(json.loads(suite.REFERENCE.read_bytes())))
        case = {"off": {"n": 20, "median_ns": 100}, "on": {"n": 20, "median_ns": 105},
                "overhead_percent": 5, "passed": True}
        trace = {"events": 10_000, "runs": [case], "passed": True}
        report = suite.seal({"v": 1, "suite": "S01", "reference": reference, "passed": True,
                             "seed": fixtures.SEED, "startup": {"n": 20},
                             "traces": {key: trace for key in ("1", "3", "5")}})
        self.assertTrue(suite.check_report(report)["passed"])
        report["result"]["passed"] = False
        with self.assertRaisesRegex(ValueError, "checksum"):
            suite.check_report(report)
        with self.assertRaisesRegex(ValueError, "incorrect benchmark"):
            suite.check_report(suite.seal(report["result"]))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "input.json")
            path.write_bytes(canonical(report))
            out, err = StringIO(), StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main(["bench", "report", "--input", str(path)]), 1)
            self.assertFalse(out.getvalue())
            self.assertNotIn(str(path), err.getvalue())

    def test_nearest_rank_p95(self):
        sample = distribution(list(reversed(range(1, 21))))
        self.assertEqual((sample["median_ns"], sample["p95_ns"], sample["max_ns"]), (10.5, 19, 20))
