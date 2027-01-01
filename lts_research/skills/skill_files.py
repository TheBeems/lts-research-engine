"""Read the packaged Markdown skills on demand, from a checkout or wheel."""
from collections.abc import Mapping
from functools import lru_cache

from lts_research.codex_preview import SKILLS
from lts_research.config import METHOD_RULES, PROFILE_METHODS, check

METHODS = PROFILE_METHODS
NAMES = tuple(METHOD_RULES)
check(len(set(NAMES)) == len(NAMES) and all(name.startswith("lts-") and name.isascii()
      and name.replace("-", "").isalnum() for name in NAMES), "Inconsistent skill index.")


def installed():
    files = {}
    for name in NAMES:
        root = SKILLS / name
        for path in (root / "SKILL.md", *sorted(root.glob("agents/*.yaml")),
                     *sorted(root.glob("references/*.md"))):
            files[f".agents/skills/{path.relative_to(SKILLS).as_posix()}"] = path.read_bytes()
    return files


class Descriptions(Mapping):
    def __iter__(self):
        return iter(METHODS)

    def __len__(self):
        return len(METHODS)

    def __getitem__(self, key):
        return description(METHODS[key])


def markdown(name):
    check(name in NAMES, "Unknown installed skill.")
    return (SKILLS / name / "SKILL.md").read_text("utf8")


@lru_cache(maxsize=len(METHODS))
def description(name):
    lines = markdown(name).splitlines()
    check(len(lines) > 5 and lines[0] == lines[3] == "---" and lines[1] == "name: " + name
          and lines[2].startswith("description: ") and lines[2][13:].strip(), "Invalid skill metadata.")
    return lines[2][13:]
