"""Reconcile a serialized event stream. No actions are dispatched by replay."""
from dataclasses import dataclass
from hashlib import sha256
import json


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def digest(data):
    return sha256(data).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def count(value):
    require(type(value) is int and value >= 0, "invalid count")
    return value


@dataclass(frozen=True)
class Request:
    target: str
    revision: str
    task: str
    parent: str | None
    role: str
    requested_model: str
    effective_model: str
    requested_effort: str
    effective_effort: str
    attempt: int
    reserved: int
    queue_ms: int
    handoff_tokens: int

    def __post_init__(self):
        for text in (self.target, self.revision, self.task, self.role, self.requested_model,
                     self.effective_model, self.requested_effort, self.effective_effort):
            require(isinstance(text, str) and text, "missing request field")
        require(self.parent is None or (isinstance(self.parent, str) and self.parent
                                       and self.parent != self.task), "invalid parent")
        require(count(self.attempt) > 0, "invalid attempt")
        count(self.reserved)
        count(self.queue_ms)
        count(self.handoff_tokens)


@dataclass(frozen=True)
class Observation:
    target: str
    revision: str
    source: str
    content: str
    checksum: str

    def verify(self, request):
        require((self.target, self.revision) == (request.target, request.revision),
                "wrong evidence target or revision")
        require(isinstance(self.source, str) and self.source and isinstance(self.content, str),
                "invalid observation")
        require(digest(self.content.encode("utf-8")) == self.checksum, "corrupt evidence")


@dataclass(frozen=True)
class Usage:
    input: int | None
    cached: int | None
    output: int | None
    includes_cached: bool = True

    def __post_init__(self):
        require(type(self.includes_cached) is bool, "missing input convention")
        for value in (self.input, self.cached, self.output):
            if value is not None:
                count(value)
        if self.includes_cached and self.input is not None and self.cached is not None:
            require(self.cached <= self.input, "cached exceeds input")

    def delta(self, previous):
        """For ordered cumulative snapshots from the same counter stream."""
        require(self.includes_cached == previous.includes_cached, "changed input convention")
        def difference(field):
            a, b = getattr(self, field), getattr(previous, field)
            return None if a is None or b is None else count(a - b)
        return Usage(*(difference(f) for f in ("input", "cached", "output")), self.includes_cached)

    def totals(self):
        if None in (self.input, self.cached, self.output):
            return None
        return (self.input - self.cached if self.includes_cached else self.input,
                self.cached, self.output)


@dataclass
class Call:
    request: Request
    observation: Observation | None = None
    usage: Usage | None = None
    finish: tuple | None = None
    settled: bool = False


class Ledger:
    """One writer. A reservation lasts until termination AND complete counters."""

    def __init__(self, budget, slots):
        self.budget = count(budget)
        self.slots = count(slots)
        self.calls = {}
        self.active = set()
        self.held = self.spent = self.peak_slots = self.peak_held = 0
        self.duplicates = self.quarantined = 0

    def accept(self, event):
        require(type(event["v"]) is int and event["v"] == 1, "unsupported event schema")
        key = (event["session"], event["agent"], event["request"])
        require(all(isinstance(x, str) and x for x in key), "invalid call identity")
        kind, data = event["kind"], event["data"]
        call = self.calls.get(key)
        if kind == "request":
            request = Request(**data)
            if call:
                require(call.request == request, "conflicting request")
                self.duplicates += 1
                return
            require(key[:2] not in self.active and len(self.active) < self.slots,
                    "no free agent slot")
            require(self.spent + self.held + request.reserved <= self.budget,
                    "reservation exceeds budget")
            self.calls[key] = Call(request)
            self.active.add(key[:2])
            self.held += request.reserved
            self.peak_held = max(self.peak_held, self.held)
            self.peak_slots = max(self.peak_slots, len(self.active))
            return

        require(call is not None, "event without request")
        if kind == "observation":
            value = Observation(**data)
            value.verify(call.request)
            if call.finish:
                self.quarantined += 1
                return
        elif kind == "usage":
            value = Usage(**data)
        elif kind == "finish":
            status = data["status"]
            require(status in ("ok", "failed", "cancelled"), "unknown outcome")
            require(status != "ok" or call.observation is not None, "missing evidence")
            value = (status, count(data["latency_ms"]))
        else:
            raise ValueError("unknown event kind")

        previous = getattr(call, kind)
        if previous is not None:
            require(value == previous, "conflicting duplicate")
            self.duplicates += 1
            return
        usage = value if kind == "usage" else call.usage
        totals = usage.totals() if usage else None
        if totals is not None:
            require(totals[0] + totals[2] <= call.request.reserved, "actual cost exceeds reservation")
        setattr(call, kind, value)
        if kind == "finish":
            self.active.remove(key[:2])
        if call.finish and totals is not None:
            actual = totals[0] + totals[2]
            self.spent += actual
            self.held -= call.request.reserved
            call.settled = True

    def summary(self):
        # Only aggregate numbers cross the reporting boundary. Never echo event text or IDs.
        calls = self.calls.values()
        measured = [c.usage.totals() for c in calls if c.settled]
        complete = len(measured) == len(calls) and not self.active
        totals = dict(zip(("uncached", "cached", "output"), map(sum, zip(*measured)))) if measured else {}
        return {"expected": len(calls), "measured": len(measured), "complete": complete,
                "tokens": self.spent if complete else None, "breakdown": totals if complete else None,
                "known_spend": self.spent, "held": self.held, "peak_held": self.peak_held,
                "peak_slots": self.peak_slots, "duplicates": self.duplicates,
                "quarantined": self.quarantined,
                "failed": sum(bool(c.finish and c.finish[0] == "failed") for c in calls),
                "cancelled": sum(bool(c.finish and c.finish[0] == "cancelled") for c in calls)}
