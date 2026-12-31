from lts_research.config import ConfigError, fingerprint
from lts_research.evaluation.proof_study import root_id
from lts_research.research.proof_map import run
from tests.test_proof_map import MapCase, ROOT

CONTROLS = dict(configuration="a"*64, intake="b"*64, lead="lead", reviewer="eve",
                maxTokens=1000, maxSeconds=50)
STRATUM = dict(family="grid", task="open", gap="witness", difficulty="B")
PROTOCOL = dict(seed="c"*64, controls=CONTROLS, pairs=5, seen=["repeat.R2"], primary="reviewed-gap",
                strata=dict(medium=STRATUM, hard=dict(STRATUM, difficulty="C")),
                contrast=dict(factor="cue", control="standard", candidate="extra"))


def intake(target, group="medium", period="one"):
    return dict(question=dict(ROOT, target=target), stratum=group, round=period,
                intake=fingerprint(target), fresh=True)


def observation(row):
    target = row["question"]["target"]
    return dict(target=target, assignment=row["assignment"], controls=fingerprint(CONTROLS),
                treatment=row["treatment"], success=True, reviewer="eve", evidence=fingerprint(target),
                seconds=50, tokens=1000, deviation=None)


class Prospective(MapCase):
    def test_prespecified_pairs_and_attrition(self):
        self.save("register", PROTOCOL)
        with self.assertRaises(ConfigError):
            self.save("enroll", intake("repeat.H3"))
        for i in range(9):
            self.save("enroll", intake("q"+str(i)))
        with self.assertRaises(ConfigError):
            self.save("enroll", intake("q9", "hard"))
        self.save("enroll", intake("q9"))
        rows = self.get("design")["assignments"]
        self.assertEqual(sum(r["arm"] == "control" for r in rows.values()), 5)
        for i in range(10):
            row = observation(rows[root_id("q"+str(i))])
            with self.assertRaises(ConfigError):
                self.save("observe", dict(row, treatment="different"))
            self.save("observe", dict(row, tokens=None) if i == 1 else row)
        result = self.get("analysis")
        self.assertEqual((result["matchedPairs"], result["excluded"], result["unmatched"]), (4, 1, 1))
        self.assertTrue(result["complete"])
        self.assertFalse(result["promoted"])
        with self.assertRaises(ConfigError):
            self.save("observe", row)

    def test_global_reservation_and_rollback(self):
        self.save("register", PROTOCOL)
        self.save("enroll", intake("A123456.R1"))
        access = dict(storage="vault")
        run(self.root, access, "register", "second", data=PROTOCOL)
        with self.assertRaises(ConfigError):
            run(self.root, access, "enroll", "second", 1, intake("oeis-A123456.H2"))
        self.assertEqual(run(self.root, access, "analysis", "second")["enrolled"], 0)
        with self.assertRaises(ConfigError):
            self.save("register", PROTOCOL)
