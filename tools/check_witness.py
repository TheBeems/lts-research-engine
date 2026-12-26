"""Score a blind, synthetic witness-preservation pass from JSON on stdin."""
import json
from pathlib import Path
import sys

CASES = Path(__file__).resolve().parents[1] / "tests" / "witness_cases.json"
GROUPS = {
    "PRESERVED": "AGLR",
    "REFUTED": "BFKP",
    "REPAIRABLE": "EIOT",
    "UNRESOLVED": "CJNS",
    "SKIP": "DHMQ",
}


def score(answers):
    cases = json.loads(CASES.read_text("utf8"))
    expected = {key: label for label, keys in GROUPS.items() for key in keys}
    if set(cases) != set(expected) or len(expected) != 20:
        raise ValueError("The benchmark must cover exactly 20 synthetic cases.")
    if not isinstance(answers, dict) or answers.keys() != cases.keys():
        raise ValueError("Supply exactly one verdict per case, A through T.")
    errors = {key: dict(expected=label, actual=answers[key]) for key, label in expected.items()
              if answers[key] != label}
    return dict(correct=len(cases) - len(errors), total=len(cases), errors=errors)


if __name__ == "__main__":
    report = score(json.load(sys.stdin))
    print(json.dumps(report, sort_keys=True))
    sys.exit(int(bool(report["errors"])))
