"""Read-only reference texts with no execution path."""
from hashlib import sha256
from pathlib import Path

PATTERNS = {
    "WitnessPreservation": ("necessary, recover", "Prove stability and supply a section on the image."),
    "FiniteCoverage": ("covered", "Prove coverage and each local implication, including boundaries."),
    "FarkasSoundness": ("weighted_sound, infeasible_sound", "Match all rational rows and multipliers."),
    "MinimumRealizer": ("nonDescend_iff_cap", "Supply the arithmetic hypotheses and a genuine trajectory."),
}


def commands(groups):
    cmd = groups.add_parser("lean-patterns", help="read unverified reference examples without running Lean")
    cmd.add_argument("name", nargs="?", choices=sorted(PATTERNS))


def read(name=None):
    if name is None:
        return {"patterns": sorted(PATTERNS), "verified": False}
    symbols, obligation = PATTERNS[name]
    directory = (Path(__file__).parent.parent / "patterns")
    if not directory.is_dir():
        directory = directory.parent.parent / "docs" / "certificates"
    path = directory / (name + ".lean")
    content = path.read_bytes()
    return dict(name=name, symbols=symbols, obligation=obligation, source=content.decode(),
                sha256=sha256(content).hexdigest(), verified=False, executed=False,
                importApproved=False, toolchain=None, receipt=None)
