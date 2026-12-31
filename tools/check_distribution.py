"""Build from tracked sources. Install, probe and remove in a disposable environment."""
import argparse
from hashlib import sha256
import json
from urllib.request import build_opener, ProxyHandler
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


PATTERNS = {"WitnessPreservation.lean", "FiniteCoverage.lean", "FarkasSoundness.lean", "MinimumRealizer.lean"}


def inspect(wheel, tracked):
    with ZipFile(wheel) as z:
        names = z.namelist()
        assert len(names) == len(set(names))
        notices = {"LICENSE", "CREDITS.md", "licenses/Apache-2.0.txt", "licenses/lean4-skills-MIT.txt"}
        seen = set()
        patterns = set()
        for name in names:
            if name.startswith("lts_research/patterns/"):
                leaf = name.removeprefix("lts_research/patterns/")
                source = "docs/certificates/" + leaf
                assert leaf in PATTERNS and source in tracked
                assert z.read(name) == (ROOT/source).read_bytes()
                patterns.add(leaf)
            elif ".dist-info/" in name:
                entry = re.fullmatch(r"lts_research_engine-[^/]+\.dist-info/(.+)", name)
                assert entry, name
                item = entry[1]
                if item.startswith("licenses/"):
                    source = item.removeprefix("licenses/")
                    assert source in notices, name
                    assert z.read(name).decode().splitlines() == (ROOT/source).read_text("utf8").splitlines()
                    seen.add(source)
                else:
                    assert item in {"METADATA", "WHEEL", "RECORD", "entry_points.txt", "top_level.txt"}, name
            else:
                origin = name.replace("lts_research/skill_data/", ".agents/skills/")
                assert origin in tracked and name.startswith("lts_research/"), name
                if origin.startswith(".agents/skills/"):
                    assert z.read(name) == (ROOT/origin).read_bytes()
                assert Path(name).suffix in {".py", ".json", ".toml", ".md", ".html", ".js", ".css", ".svg", ".yaml"}
            content = z.read(name).decode()
            assert not re.search(r"(?i)([a-z]:[\\/]+users[\\/]|/home/[\w.-]+/|/Users/[\w.-]+/|github_pat_\w|gh[pousr]_[\w]{20}|-----BEGIN .*PRIVATE KEY|TheBeems)", content), name
        assert seen == notices, notices - seen
        assert patterns == PATTERNS
    return dict(files=len(names), bytes=wheel.stat().st_size, sha256=sha256(wheel.read_bytes()).hexdigest())


def check(stage, launchers):
    tracked = set(subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0"))
    src = stage/"src"
    for name in tracked:
        if name.startswith((".agents/skills/", "lts_research/", "licenses/", "docs/certificates/")) or name in ("pyproject.toml", "LICENSE", "CREDITS.md"):
            (src/name).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT/name, src/name)
    subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "-q",
                    "--wheel-dir", "wheels", str(src)], cwd=stage, check=True)
    wheel, = (stage/"wheels").glob("*.whl")
    report = inspect(wheel, tracked)
    if launchers:
        from check_onboarding import verify
        onboarding = stage/"onboarding"
        onboarding.mkdir()
        report["onboarding"] = verify(onboarding, wheel)
    venv = stage/"venv"
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    windows = sys.platform == "win32"
    bin_dir = venv/("Scripts" if windows else "bin")
    python = str(bin_dir/("python.exe" if windows else "python"))
    def call(*args, data=None, timeout=60):
        return subprocess.check_output(args, cwd=stage, input=data, timeout=timeout)
    start = perf_counter()
    call(python, "-I", "-m", "pip", "install", "--no-index", "--no-deps", str(wheel))
    report["installSeconds"] = perf_counter()-start

    def entry(name):
        if launchers:
            return [str(bin_dir/(name+(".exe" if windows else "")))]
        code = ("from importlib.metadata import distribution; "
                f"raise SystemExit(distribution('lts-research-engine').entry_points['{name}'].load()())")
        return [python, "-I", "-c", code]

    project = [*entry("lts-research"), "--project", "research"]
    guided = [*entry("lts-research"), "--project", "guided"]
    install = [*entry("lts-research"), "install", "guided", "--tokens", "65000"]
    assert json.loads(call(*install))["created"] and not json.loads(call(*install))["created"]
    ready = json.loads(call(*guided, "ready"))
    assert json.loads(call(*guided, "strategy", "status"))["settings"]["mode"] == "off"
    hints = json.loads(call(*guided, "strategy", "preview", "demo", "--gap", "quotient"))
    assert hints["advice"]["reducer"][0]["name"] == "lts-witness-preservation"
    assert not ready["policy"]["publicSubmission"] and not ready["publicAuthorized"]
    assert json.loads(call(*guided, "next"))["action"] == "trial"
    assert json.loads(call(*guided, "trial"))["simulation"]["ledgerClosed"]
    assert json.loads(call(*guided, "next"))["action"] == "settings"
    assert b"Research only" in call(*guided, "settings", "--text")
    assert not json.loads(call(*guided, "confirm", "--delivery", "research-only"))["started"]
    assert json.loads(call(*guided, "next"))["action"] == "research"
    assert not json.loads(call(*guided, "next"))["periodic"]
    assert json.loads(call(*guided, "confirm", "--delivery", "research-only", "--periodic"))["periodic"]
    assert json.loads(call(*guided, "ready"))["budgetControl"] == "periodic"
    progress = json.loads(call(*guided, "learning", "progress"))
    assert progress["rounds"] == 0 and not progress["changedSettings"]
    assert ready["status"] == "awaiting-host" and ready["profile"] == "Research"
    assert ready["team"] == "Research Five"
    assert len(list((stage/"guided/.codex/agents").glob("*.toml"))) == 4
    for name in tracked:
        if name.startswith(".agents/skills/"):
            assert (stage/"guided"/name).read_bytes() == (ROOT/name).read_bytes()
    for flag in ("--connect-mcp", "--disconnect-mcp"):
        assert json.loads(call(*guided, "setup", "codex", flag))["applied"]
    fresh = json.loads(call(*entry("lts-research"), "init", "research", "--pilot"))
    assert fresh["history"] == "ready" and json.loads(call(*project, "doctor")) == fresh
    assert json.loads(call(*project, "setup", "codex"))["applied"]
    assert json.loads(call(*project, "session", "status"))["session"] is None
    cli = [*entry("lts-research"), "--config-dir", "settings"]
    for filename in PATTERNS:
        item = json.loads(call(*cli, "lean-patterns", Path(filename).stem))
        assert not item["verified"] and not item["executed"]
        assert item["sha256"] == sha256((ROOT/"docs/certificates"/filename).read_bytes()).hexdigest()
    assert json.loads(call(*cli, "snapshot", "sample", "--output", "sample.json"))["discovered"] == 5
    brief = json.loads(call(*project, "research", "prepare", "sample.json", "catalogue/alpha",
                            "--assumptions", "0 < n", "--source-role", "scout", "--skill", "auto"))
    assert brief["history"]["status"] == "empty" and brief["guide"]["skill"] == "template/mathematical-research"
    assert (stage/"research/.agents/skills/lts-research/SKILL.md").is_file()
    call(*cli, "catalogue", "build", "sample.json", "--output", "catalogue.sqlite")
    call(*cli, "codex", "preview", "--team", "advanced", "--stage", "codex")
    call(*cli, "profile", "new", "Installed blank")
    for profile in ("quick-research", "deep-research", "formalization"):
        status = json.loads(call(*cli, "profile", "explain", profile))
        assert not status["localLean"]["enabled"]
    trial = json.loads(call(*cli, "bench", "verify", "--suite", "S10", "--offline", timeout=180))
    assert trial["simulated"] and trial["liveUsage"] is None and trial["officialOutcomes"] is None
    report["offlineTrial"] = trial["auditedPayload"]
    messages = [dict(method="initialize"), dict(method="tools/list"),
                dict(method="tools/call", params=dict(name="problem_search", arguments=dict(query="demo")))]
    data = b"".join(json.dumps(dict(m, jsonrpc="2.0", id=i)).encode()+b"\n" for i,m in enumerate(messages))
    raw = call(*entry("lts-research-mcp"), "catalogue.sqlite", "--config-dir", "settings", data=data)
    previous = call(*cli, "catalogue", "serve", "catalogue.sqlite", data=data)
    assert raw == previous
    report["identicalMcpBytes"] = len(raw)
    replies = [json.loads(line)["result"] for line in raw.splitlines()]
    assert len(replies[1]["tools"]) == 2
    assert json.loads(replies[2]["content"][0]["text"])["total"] == 5
    durations = []
    for _ in range(20):
        start = perf_counter()
        call(*cli, "catalogue", "search", "catalogue.sqlite", "demo")
        durations.append(perf_counter()-start)
    report["searchP95Seconds"] = sorted(durations)[18]
    ui = subprocess.Popen([*cli, "ui"], cwd=stage, stdout=subprocess.PIPE, text=True)
    try:
        origin = ui.stdout.readline().strip().split("/#")[0]
        assert origin.startswith("http://127.0.0.1:")
        opener = build_opener(ProxyHandler({}))
        for resource in ("/", "/ui.css", "/labels.js", "/app.js", "/shared.js", "/teams.js", "/views.js"):
            with opener.open(origin+resource, timeout=5) as reply:
                assert reply.status == 200 and reply.read()
    finally:
        ui.terminate()
        ui.wait(timeout=10)
        ui.stdout.close()
    settings = stage/"settings"/"settings.sqlite3"
    before = settings.read_bytes()
    call(python, "-I", "-m", "pip", "uninstall", "-y", "lts-research-engine")
    call(python, "-I", "-c", "import importlib.util as u; assert u.find_spec('lts_research') is None")
    assert not list(bin_dir.glob("lts-research*")) and settings.read_bytes() == before
    return dict(report, launchers=launchers, platform=sys.platform, removed=True, retainedSettings=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--launchers", action="store_true", help="also exercise pip's OS launchers")
    with TemporaryDirectory() as tmp:
        print(json.dumps(check(Path(tmp), parser.parse_args().launchers), indent=2))
