"""Offline, deterministic inspection of skill sizes and first method hints."""
import json
from pathlib import Path

from lts_research.skills import cfsg_sources, methods, skill_files, wst_sources

ROLES = ("lead", "strategist", "reducer", "search_engineer", "lean_formalizer")
CASES = Path(__file__).resolve().parents[1] / "tests" / "selection_cases.json"


def observe():
    files = skill_files.installed()
    sizes = {n: len(files[f".agents/skills/{n}/SKILL.md"]) for n in skill_files.NAMES}
    references = {p: len(b) for p, b in files.items() if "/references/" in p}
    results = {}
    differences = {}
    for gap, (role, expected, _) in json.loads(CASES.read_bytes()).items():
        picks = methods.select([gap], ROLES)
        results[gap] = [picks[r][0]["name"] if picks[r] else None for r in ROLES]
        actual = results[gap][ROLES.index(role)]
        if actual != expected:
            differences[gap] = dict(role=role, expected=expected, actual=actual)
    return dict(roles=ROLES, first=results, differences=differences,
                instructionBytes=sizes, totalInstructionBytes=sum(sizes.values()),
                referenceBytes=references, totalReferenceBytes=sum(references.values()),
                packagedBytes=sum(map(len, files.values())), packagedFiles=len(files),
                cfsgCards=len(cfsg_sources.catalogue()["entries"]),
                wstCards=len(wst_sources.catalogue()["entries"]))


if __name__ == "__main__":
    print(json.dumps(observe(), indent=2, sort_keys=True))
