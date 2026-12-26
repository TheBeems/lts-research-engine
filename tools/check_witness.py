"""Score a blind pass on a synthetic research skill benchmark."""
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


STRUCTURAL = {
    "REDUCED": "AM", "SEPARATED": "CO", "DECOMPOSED": "E", "INVARIANT": "K",
    "INVALID": "IT", "TARGET_REFUTED": "BL", "FAMILY_EXCLUDED": "FP",
    "ROUTE_BLOCKED": "DQ", "NECESSARY_CONDITION": "HS", "UNRESOLVED": "GN", "SKIP": "JR",
}


def score(answers, *, differential=False, structural=False):
    if structural and differential:
        raise ValueError("Choose one benchmark.")
    path = CASES.with_name("differential_cases.json") if differential else CASES
    groups = DIFFERENTIAL if differential else GROUPS
    if structural:
        path, groups = CASES.with_name("structural_cases.json"), STRUCTURAL
    cases = json.loads(path.read_text("utf8"))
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--structural", action="store_true", help="Score symmetry and obstruction decisions")
    mode.add_argument("--differential", action="store_true", help="Score differential reconstruction")
    args = parser.parse_args()
    report = score(json.load(sys.stdin), differential=args.differential, structural=args.structural)
    print(json.dumps(report, sort_keys=True))
    sys.exit(int(bool(report["errors"])))
