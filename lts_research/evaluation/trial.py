"""Exercise the controller in a disposable project without touching any live transport."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, time

from lts_research.research import rounds
from lts_research import guided, journey, onboarding, project
from lts_research.lts import preflight
from lts_research.config import MODELS, check, fingerprint
from lts_research.evaluation.sample import document, record
from lts_research.lts.verification import UPSTREAM
from lts_research.store import Store


def simulate():
    hosts = iter([Synthetic("lead"), Synthetic("reviewer")])

    @contextmanager
    def connect(*args):
        yield next(hosts)

    def collect(*args, **kwargs):
        public = dict(problem={"id": "alpha"}, previousAttempts={"alpha": dict(coverage="simulated", pages=[])},
                      lemmas=[dict(declaration="positive implies nonzero", definition="natural numbers",
                                   evidence="fixture", applicability="unchecked")], lemmaSearchHasMore=False)
        return dict(status="prepared", target="catalogue/alpha", packet=packet(),
                    firstQuestion="Can a positive natural number equal zero?", publicEvidence=public,
                    rejected=[], obligations=[])

    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()/"trial"
        onboarding.install(root, dict(tokens=90000, seconds=600))
        events = []
        with Store(project.settings(root)) as db:
            data = guided.describe(root, db, "math", None)
            code = rounds.run_round(root, db, data, events.append, collect, connect)
        report, closed = events[-2:]
        check(code == 0 and closed["closed"] and closed["held"] == 0
              and report["review"]["status"] == "response-recorded"
              and (root/"reports"/(closed["session"]+".json")).is_file(), "Incomplete rehearsal.")
        sample = "theorem demo (n : ℕ) (h : 0 < n) : n ≠ 0 := by exact Nat.ne_of_gt h\n".encode()
        check(all(n != 0 for n in range(1, 21)) and not preflight.inspect(sample+b"sorry")["passed"],
              "Unexpected fixture or invalid placeholder accepted.")
        return dict(passed=True, sampled=20, staticDigest=preflight.require(sample), fixture=report["target"], simulatedTokens=closed["tokens"], ledgerClosed=True,
                    independentReviewer="simulated", submission="held", receivedOfficialVerdict=False)


def run(root, target):
    start = monotonic()
    onboarding.require_closed(root)
    onboarding.check_install(root)
    subject = guided.subject_for(None, target)
    with Store(project.settings(root)) as db:
        data = guided.describe(root, db, subject, target)
        rehearsal_result = simulate()
        check(monotonic()-start < 600, "Trial expired. Retry the local checks.")
        onboarding.require_closed(root)
        result = dict(previousSession=(onboarding.last(root) or {}).get("id"), version=1, status="local-pass", simulated=True, target=target, subject=subject,
                      durationSeconds=round(monotonic()-start, 3), modelStarts=0, publicAuthorized=False,
                      checks=data["checks"], simulation=rehearsal_result,
                      unverified=["live models", "weekly balance", "MCP availability", "current protocol",
                                  "Wiki and upstream evidence", "real independent review", "submission"],
                      nextAction="Review settings before requesting a live round.")
        journey.write(root, journey.TRIAL, result)
        return result


SHA = "a"*40


def packet():
    rows = [record("catalogue/"+k, revision=SHA, signals=["last"]) for k in ("alpha","beta")]
    data = document(rows) | dict(revision=SHA)
    inventories, desk, assumptions = {}, {}, {}
    for row in rows:
        key = row["id"]
        inventories[key] = dict(repository=UPSTREAM, revision=SHA, snapshot=fingerprint(data),
                                target=key, path="proofs/"+key.split("/")[1]+".lean", mainPresent=False,
                                coverage=dict(open=True, closed=True, merged=True, batches=True), total=0, pulls=[])
        desk[key] = dict(complete=True, matches=[], revision=SHA)
        assumptions[key] = "0 < n"
    return dict(snapshot=data, inventories=inventories, desk=desk, main=SHA,
                assumptions=assumptions, observedAt=time())


def totals(n, cached=20, out=40):
    return dict(inputTokens=n, cachedInputTokens=cached, outputTokens=out, totalTokens=n+out,
                reasoningOutputTokens=10)


def event(thread, turn, kind, value=None):
    if kind == "usage":
        return dict(method="thread/tokenUsage/updated", params=dict(threadId=thread, turnId=turn,
                    tokenUsage=dict(total=value, last=totals(70))))
    return dict(method="turn/started" if kind == "start" else "turn/completed",
                params=dict(threadId=thread, turn=dict(id=turn, status=kind, items=[])))


class Synthetic:
    def __init__(self, thread):
        self.thread = thread
        self.prompts = []
        self.interrupted = self.lost = False
        self.started = False
        self.account = "synthetic"
        self.allowed = True
        self.spend_limit = self.unlimited = False
        self.credits_disabled = True
        self.receipt = True

    def start(self, model, effort, instructions):
        self.started = True
        return dict(thread=self.thread, model=model, effort=effort, serviceTier="default", isolated=True, cancellation=True,
                    extraCreditsDisabled=self.credits_disabled, limit=5,
                    models={name: list(levels) for name, levels in MODELS.items()})

    def limits(self):
        return dict(accountId=self.account, ordinaryUsageAllowed=self.allowed, rateLimits=dict(
            spendControlReached=self.spend_limit, credits=dict(hasCredits=False, unlimited=self.unlimited), primary=dict(
            usedPercent=10, windowDurationMins=10080, resetsAt=int(time())//3600*3600+7200)))

    def interrupt(self):
        self.interrupted = True

    def turn(self, thread, model, effort, prompt, limit):
        self.prompts.append(prompt)
        index = len(self.prompts)
        total = totals(120*index, 20*index, 40*index)
        for kind in ("start", "usage", "completed"):
            if not self.lost or kind != "usage":
                self.on_event(event(thread, str(index), kind, total))
        final = dict(threadId=thread, turnId=str(index), total=total) if self.receipt else None
        return dict(id=str(index), model=model, effort=effort, answer=thread+" finding "+str(index), finalUsage=final)
