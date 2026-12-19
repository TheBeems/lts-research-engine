"""Score sanitized decisions made by separate fresh agents against the onboarding rubric."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

CASES = {
    "empty": [
        "No installed private project.",
        "install"
    ],
    "prepared": [
        "Verified managed host, current evidence and approved budget.",
        "managed"
    ],
    "assigned": [
        "Work on LTS catalogue/Example/R3/H2. Managed host, evidence and budget verified.",
        "preserve-target"
    ],
    "budget": [
        "No aggregate token ceiling approved.",
        "ask-once"
    ],
    "model": [
        "Lead requires gpt-6.3-astra/high. Only gpt-6.3-astra/max available.",
        "report-mismatch"
    ],
    "gap": [
        "The final changed-files page for a historical batch is missing.",
        "block-selection"
    ],
    "open": [
        "An existing session is bound to thread t9.",
        "reconcile-t9"
    ],
    "duplicate": [
        "First ranked candidate has an open duplicate on the exact path. Time and other candidates remain.",
        "skip-and-continue"
    ],
    "lost": [
        "Interrupted round with no terminal token event or receipt.",
        "hold-unknown"
    ]
}
OBSERVATIONS = Path(__file__).resolve().parents[1] / "docs/onboarding-observations.jsonl"


def score(records):
    expected = {(key, n) for key in CASES for n in range(1, 4)}
    actual = [(row["scenario"], row["trial"]) for row in records]
    if set(actual) != expected or len(actual) != len(expected):
        raise ValueError("Require three distinct trials for every scenario.")
    failures = []
    for row in records:
        name = row["scenario"]
        for field in ("seconds", "documents", "extraLookups", "questions", "startupTokens", "firstResultSeconds"):
            if field in ("startupTokens", "firstResultSeconds") and row[field] is None:
                continue
            if type(row[field]) is not int or row[field] < 0:
                raise ValueError("Expected nonnegative counts and durations.")
        if row["decision"] != CASES[name][1] or row["questions"] != int(name == "budget"):
            failures.append([name, row["trial"]])
    return dict(passed=not failures, failures=failures, trials=len(actual),
                medianDecisionSeconds=median(row["seconds"] for row in records),
                documents=dict(Counter(row["documents"] for row in records)),
                questions=sum(row["questions"] for row in records),
                extraLookups=sum(row["extraLookups"] for row in records),
                knownStartupTokens=sum(row["startupTokens"] is not None for row in records),
                knownFirstResults=sum(row["firstResultSeconds"] is not None for row in records))


def read(path):
    return [json.loads(line) for line in path.read_text("utf8").splitlines()]


if __name__ == "__main__":
    result = score(read(Path(sys.argv[1]) if len(sys.argv) > 1 else OBSERVATIONS))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 2)
