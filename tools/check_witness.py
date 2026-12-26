"""Score a blind witness preservation or differential reconstruction pass."""
import argparse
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


DIFFERENTIAL = {
    "EXACT_RECOVERY": "AINS",
    "GENERIC_RECOVERY": "D",
    "FINITE_AMBIGUITY": "E",
    "NON_IDENTIFIABLE": "GKP",
    "ELIMINATION_ONLY": "BFJLOQT",
    "SKIP": "CHMR",
}


def score(answers, *, differential=False):
    path = CASES.with_name("differential_cases.json") if differential else CASES
    cases = json.loads(path.read_text("utf8"))
    groups = DIFFERENTIAL if differential else GROUPS
    expected = {key: label for label, keys in groups.items() for key in keys}
    if set(cases) != set(expected) or len(expected) != 20:
        raise ValueError("The benchmark must cover exactly 20 synthetic cases.")
    if not isinstance(answers, dict) or answers.keys() != cases.keys():
        raise ValueError("Supply exactly one verdict per case, A through T.")
    errors = {key: dict(expected=label, actual=answers[key]) for key, label in expected.items()
              if answers[key] != label}
    return dict(correct=len(cases) - len(errors), total=len(cases), errors=errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--differential", action="store_true", help="Score differential reconstruction")
    args = parser.parse_args()
    report = score(json.load(sys.stdin), differential=args.differential)
    print(json.dumps(report, sort_keys=True))
    sys.exit(int(bool(report["errors"])))
