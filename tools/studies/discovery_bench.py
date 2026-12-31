"""Synthetic discovery workloads. No host starts or external reads."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Lock
from time import sleep
import tomllib

from lts_research.codex_preview import generate
from lts_research.config import TEMPLATES, schemas
from lts_research.lts.discovery import Discovery
from lts_research.ledger import canonical, require
from lts_research.lts.reads import Reads
from lts_research.store import Store
from tools.studies.trials import Payloads, gated, samples

LIMITS = {"page": (25, 100), "team": (100, 100)}
AUDIT = dict(sha256="82b58f1c8608bb8b3b8256649a54c0b32baf75e638c53b7c109e66e5006056c4",
             tokens=dict(raw=1254, delivered=404, duplicate=205, wiki_scout=402,
                         wiki_scout_schemas=188, reducer=429, reducer_schemas=190,
                         search_engineer=398, search_engineer_schemas=190, lean_formalizer=424,
                         lean_formalizer_schemas=77, proof_reviewer=409, proof_reviewer_schemas=77,
                         strategist=447, strategist_schemas=190, ci_reader=405))


def example(i):
    return dict(id=8000 + i, name=f"Example.power_{i}", kind="lemma", status="proved",
                private=i == 0, signature=f"(n : ℕ) (h : {i} ≤ n) : n ^ 2 = n * n",
                doc="Use the natural number power lemma and check the lower bound on the index.",
                file=f"reductions/demo{i}.R1.lean", problemId=f"demo{i}",
                url=f"https://example.invalid/revision/reductions/demo{i}.R1.lean#L1-L5", copies=[])


HITS = canonical(dict(hits=[example(i) for i in range(10)], offset=0, limit=10, hasMore=False))
DETAIL = canonical(dict(example(1), credits=["Fixture author"], imports=["Example"],
                        body="by rw [pow_two]", context="namespace Example"))
TEAM = TEMPLATES["team"]["advanced"]


class Fixture:
    def __init__(self, delay=0):
        self.lock = Lock()
        self.calls = 0
        self.delay = delay
        self.pin = "seed-173@demo"

    def revision(self, provider):
        return self.pin

    def read(self, provider, operation, subject, limit, offset, state):
        with self.lock:
            self.calls += 1
        sleep(self.delay)
        return HITS if operation == "lemma.search" else DETAIL


def payloads(encode=None):
    out = Payloads(encode)
    with TemporaryDirectory() as tmp, Store(Path(tmp)) as store, Reads() as reads:
        run = store.bind(dict(profileId="deep-research", teamId="advanced"))
        service = Discovery(run, reads, Fixture())
        shortlist = service.read("researcher", "lemma.search", "power", provider="wiki-http")
        detail = service.read("researcher", "lemma.read", "8001", provider="wiki-http")
        for ev in (shortlist, detail):
            out.add("raw", ev.raw)
            out.add("delivered", ev.view())
        require(shortlist.view()["rows"][0][-1] is True and detail.raw == DETAIL,
                "Lost privacy or full evidence.")
        out.add("duplicate", shortlist.view())
        files = generate(TEAM)
        for role, worker in run["team"]["workers"].items():
            if role == "lead":
                continue
            key = ".codex/agents/lts_" + role + ".toml"
            instructions = tomllib.loads(files[key])["developer_instructions"]
            out.add(role, (files["AGENTS.md"] + instructions).encode())
            descriptors = schemas(run["permissions"], worker["moduleRole"])
            if descriptors:
                out.add(role + "_schemas", descriptors)
    return out


def burst(scopes):
    transport = Fixture(0.08)
    with TemporaryDirectory() as tmp, Store(Path(tmp)) as db, Reads() as reads:
        run = db.bind(dict(profileId="deep-research"))
        run["permissions"]["performance"]["cache"] = False
        service = Discovery(run, reads, transport)
        start = Barrier(20)
        def request(i):
            start.wait(timeout=10)
            role = ("scout", "researcher")[i % 2]
            return service.read(role, "lemma.search", "power", provider="wiki-http",
                                scope=str(i % scopes), revision=transport.pin)
        with ThreadPoolExecutor(20) as group:
            answers = list(group.map(request, range(20)))
        require(transport.calls == scopes and all(item.raw == HITS for item in answers),
                "Sharing or scope mismatch.")
        return transport.calls


def verify():
    tokens = payloads().verify(AUDIT)
    require(5 * tokens["delivered"] <= 3 * tokens["raw"], "Response token regression.")
    return dict(verified=True, seed=173, fetches=[burst(1), burst(2)], audit=AUDIT)


def compare():
    with TemporaryDirectory() as tmp, Store(Path(tmp)) as db, Reads() as reads:
        run = db.bind(dict(profileId="deep-research", teamId="advanced"))
        run["permissions"]["performance"]["cache"] = False
        service = Discovery(run, reads, Fixture())
        def page():
            return service.read("researcher", "lemma.search", "power", provider="wiki-http").view()
        cases = dict(page=gated(lambda: samples(page), 25),
                     team=gated(lambda: samples(lambda: generate(TEAM)), 100))
        role_skills = {key: run["permissions"]["roles"].get(w["moduleRole"], {}).get("skills", [])
                       for key, w in run["team"]["workers"].items()}
        return cases, dict(modelCalls=0, registeredSkills=role_skills,
                           files=len(generate(TEAM)), inheritedMcpServers=0)
