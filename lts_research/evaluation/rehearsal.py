"""Synthetic event transport for the isolated onboarding trial and regression tests."""
from time import time

from lts_research.config import MODELS, fingerprint
from lts_research.evaluation.target_fixture import document, record
from lts_research.lts.verification import UPSTREAM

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
