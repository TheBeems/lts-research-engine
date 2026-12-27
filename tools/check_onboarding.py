"""Black-box offline onboarding from a wheel with no checkout on the Python path."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def verify(root, wheel):
    env, project = root/"env",root/"private project"
    python = env/("Scripts/python.exe" if sys.platform=="win32" else "bin/python")
    install = [sys.executable,"-I",str(ROOT/"tools/install.py"),str(project),"--environment",str(env),
               "--wheel",str(wheel),"--sha256",sha256(wheel.read_bytes()).hexdigest(),"--tokens","65000"]
    def invoke(args, directory=root, status=0):
        proc = subprocess.run(args,cwd=directory,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
        if proc.returncode != status:
            raise RuntimeError(proc.stderr.decode(errors="replace")[-2000:] or proc.stdout.decode()[-800:])
        return proc.stdout
    invoke(install+["--preview"])
    assert not env.exists() and not project.exists()
    started = time.perf_counter()
    invoke(install)
    install_ms = (time.perf_counter()-started)*1000
    assert (project/".lts/interpreter.txt").read_text(encoding="utf-8").strip() == str(python)
    (project/"reports/custom.md").write_bytes(b"retain")
    invoke(install)
    assert (project/"reports/custom.md").read_bytes() == b"retain"
    cmd = [str(python),"-I","-B","-m","lts_research"]
    guide = (project/"AGENTS.md").read_text("utf8")
    for route in ("lts-install/references/dot.md", "lts-research/SKILL.md"):
        path = ".agents/skills/" + route
        assert path in guide and (project/path).is_file()
    assert json.loads(invoke([*cmd,"--project",".","dot","status"],project))["session"] is None
    invoke([*cmd,"--project",".","setup","codex","--preview"],project)
    invoke([*cmd,"--project",".","run","preview","--strategy","quick-wins"],project)
    measurements = {}
    for action in ("doctor","ready"):
        args = [*cmd,"--project",".",action]
        start = time.perf_counter()
        data = invoke(args,project)
        measurements[action] = dict(coldMs=round((time.perf_counter()-start)*1000,2),bytes=len(data))
    assert json.loads(data)["status"] == "awaiting-host"
    assert json.loads(invoke([*cmd,"start"],project,2))["publicAuthorized"] is False
    assert not (project/"vault/sessions.sqlite").exists()
    invoke([*cmd,"upgrade",str(root/"copy"),"--apply"],project)
    assert (root/"copy/reports/custom.md").read_bytes()==b"retain"
    code = """
from pathlib import Path
import json,time,tracemalloc
from lts_research import guided,project
from lts_research.store import Store
# Windows runners can supply an 8.3 alias for the temporary directory.
root=project.project_root(Path.cwd())
with Store(project.settings(root)) as db:
    def measure(f):
        for i in range(5): f()
        times=[]
        for i in range(50):
            start=time.perf_counter()
            f()
            times.append((time.perf_counter()-start)*1000)
        tracemalloc.start()
        f()
        peak=tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        return dict(warmP95ms=round(sorted(times)[47],2),peakPythonBytes=peak)
    print(json.dumps(dict(doctor=measure(lambda:project.doctor(root)),
                          ready=measure(lambda:guided.describe(root,db,"math",None)))))
"""
    warm = json.loads(invoke([str(python),"-I","-B","-c",code],project))
    for k in warm:
        measurements[k].update(warm[k])
    return dict(platform=sys.platform, installMs=round(install_ms,2), measured=measurements,
                host="not launched", usage=None, modelCalls=0, skillCount=len(list((project/".agents/skills").glob("*/SKILL.md"))))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(verify(Path(tmp),Path(sys.argv[1]).resolve()),indent=2))
