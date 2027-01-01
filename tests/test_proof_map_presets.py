from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO, BytesIO
from unittest.mock import patch

from lts_research.cli import main
from lts_research.config import ConfigError, fingerprint, parse
from lts_research.ledger import canonical
from lts_research.project import initialize
from tools.studies.proof_contrasts import prepare
from tools.studies.proof_study import root_id
from tests.test_proof_map import MapCase, ROOT
from tests.test_proof_map_study import PROTOCOL, CONTROLS, observation, intake

LIMITS = dict(CONTROLS, maxSeconds=900)
SPEC = dict(test="reducer", primary="reviewed-gap", seed="f"*64, mix="fixed", otherTrials=[],
            controls=LIMITS, strata=PROTOCOL["strata"], seen=[])
ADVISOR = dict(model="gpt-6.2-sol", reasoningEffort="high", allowOpeningPlan=True)
BASELINE = [dict(target="old"+str(i), evidence=fingerprint(i), controls=fingerprint(LIMITS),
                 stratum="medium", round="period"+str(i%2), usable=True, advised=False, trial=False)
            for i in range(5)]
BC = dict(SPEC, test="bc", mode="adaptive", advisor=ADVISOR, baseline=BASELINE,
          strata={"medium": SPEC["strata"]["medium"]})
CONTEXT = dict(mix="fixed", otherTrials=[], phase="opening", signal="ambiguous",
               available=True, opportunity="b"*64)


class Presets(MapCase):
    def test_advisor_baseline_and_eligibility(self):
        for changes in (dict(mode="lead"), dict(otherTrials=["reducer"]), dict(mix="variable"),
                        dict(baseline=BASELINE[:4]), dict(baseline=[dict(r, round="same") for r in BASELINE]),
                        dict(baseline=BASELINE[:4]+[dict(BASELINE[4], advised=True)])):
            with self.assertRaises(ConfigError):
                prepare(BC | changes)
        self.save("preset", BC)
        with self.assertRaises(ConfigError):
            self.save("enroll", dict(intake("old1.H2"), context=CONTEXT))
        with self.assertRaises(ConfigError):
            self.save("enroll", dict(intake("target"), context=dict(CONTEXT, signal="unsupported")))
        for i in range(8):
            self.save("enroll", dict(intake("case"+str(i)), context=CONTEXT))
        design = self.get("design")
        for row in design["assignments"].values():
            advisor = ADVISOR if row["arm"] == "candidate" else None
            delivery = dict(enhancedLead=True, advisor=advisor, otherTrials=[])
            self.save("observe", dict(observation(row), delivery=delivery, controls=fingerprint(LIMITS)))
        report = self.get("analysis")
        self.assertEqual(report["matchedPairs"], 4)
        self.assertTrue(report["readyForReview"])
        self.assertFalse(report["promoted"] or report["launched"])

    def test_reducer_and_targeted_isolation(self):
        self.assertEqual(prepare(dict(SPEC, test="targeted"))["protocol"]["pairs"], 8)
        self.save("preset", SPEC)
        with self.assertRaises(ConfigError):
            self.save("enroll", dict(intake("x"), context=dict(CONTEXT, phase="blocker")))
        for i in range(16):
            target = "x"+str(i)
            self.save("enroll", dict(intake(target), context=CONTEXT))
            row = self.get("design")["assignments"][root_id(target)]
            delivery = dict(earlyReducer=row["arm"] == "candidate", otherTrials=[] if i else ["bc"])
            self.save("observe", dict(observation(row), delivery=delivery, controls=fingerprint(LIMITS)))
        report = self.get("analysis")
        self.assertEqual(report["matchedPairs"], 7)
        self.assertTrue(report["inconclusive"])
        self.assertFalse(report["readyForReview"])

    def test_free_and_targeted_delivery(self):
        self.save("preset", dict(SPEC, test="targeted"))
        for i in range(16):
            target = "x"+str(i)
            self.save("enroll", dict(intake(target), context=CONTEXT))
            row = self.get("design")["assignments"][root_id(target)]
            delivery = dict(targeted=row["arm"] == "candidate", otherTrials=[])
            self.save("observe", dict(observation(row), delivery=delivery, controls=fingerprint(LIMITS)))
        self.assertTrue(self.get("analysis")["readyForReview"])

    def test_project_cli_isolation(self):
        root = self.root/"private"
        initialize(root, pilot=True)
        guides = root/".agents/skills/lts-mathematical-research/references"
        self.assertIn("proof-maps.md", (guides/"root-composition.md").read_text("utf8"))
        self.assertNotIn("proof-study preset", (guides/"proof-maps.md").read_text("utf8"))
        def invoke(group, action, data):
            with patch("sys.stdin", Namespace(buffer=BytesIO(canonical(data)))), redirect_stdout(StringIO()) as out:
                from tools.studies import maps
                if group == "proof-map" and action == "create":
                    self.assertEqual(main(["--project", str(root), group, action, "same"]), 0)
                else:
                    self.assertEqual(maps.main(["--project", str(root), action, "same"]), 0)
                return parse(out.getvalue())
        invoke("proof-map", "create", ROOT)
        invoke("proof-study", "preset", SPEC)
        self.assertFalse(invoke("proof-study", "analysis", None)["launched"])
        self.assertEqual(invoke("proof-map", "dashboard", None)["gaps"], ["root"])
