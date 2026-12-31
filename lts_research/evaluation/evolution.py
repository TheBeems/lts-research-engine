"""Bounded research instructions. Only local, engine-authored components can enter a prompt."""
import re

from lts_research.config import fingerprint

# A diagnostic identifies a hypothesis, never an instruction from a transcript.
RULES = {
    "source-gap": ("task", "lead",
        "Check the full source, definitions and corrections first. Isolate the missing premise before delegating."),
    "translation-gap": ("skill", "lead",
        "Check both implications against the source and show ordinary and boundary examples before drafting."),
    "missing-lemma": ("task", "wiki_scout",
        "Search for the exact missing lemma signature first. Return one matching declaration or the missing premise."),
    "duplicate-work": ("task", "reducer",
        "Compare the earlier handoff first. Give only a new implication, a counterexample or the exact gap. "
        "Do not repeat calculations already supplied."),
    "broad-search": ("task", "wiki_scout",
        "Prioritize the single closest prior result. State its exact missing hypothesis and stop if no match applies."),
    "type-mismatch": ("skill", "lean_formalizer",
        "Before drafting, list the domain, coercions and binder order. Type-check the smallest example on paper. "
        "Report the first mismatched signature before expanding the construction."),
    "late-formalization": ("order", "lean_formalizer",
        "Check the typed interface before the reduction so that the reducer can use the exact types."),
    "missed-boundary": ("skill", "lead",
        "Test endpoints and the smallest admissible witness before generalizing. Retain the first falsifying case."),
    "counterexample": ("new-skill", "lead",
        "Construct the smallest object satisfying all hypotheses. Vary one parameter at a time. "
        "Check the negated conclusion directly and report a witness or the precise range exhausted."),
    "lemma-transfer": ("new-skill", "lead",
        "Match the earlier lemma to the new goal binder by binder. List unmatched assumptions. "
        "Check the implication on a minimal case and state exactly what remains."),
    "induction": ("new-skill", "lead",
        "Check the base case. Write the invariant and prove that one step preserves it. "
        "Separate the induction hypothesis from the claim to avoid circularity."),
    "repeated-gap": ("task", "lead",
        "State a rival explanation. Test the cheapest way to distinguish it from your proposed route. "
        "Stop at the first unsupported implication and record a different next test."),
}


def diagnose(finding, answers, review, lesson, order):
    """Extract reproducible signals from visible work. No free text is promoted."""
    signals = []
    formal = answers.get("lean_formalizer", "")
    if lesson != "reviewed":
        if re.search(r"type mismatch|wrong type|coercion|binder order|type error", formal+" "+review, re.I):
            if formal:
                signals.append("type-mismatch")
                if "reducer" in order and order.index("reducer") < order.index("lean_formalizer"):
                    signals.append("late-formalization")
        if re.search(r"boundary|endpoint|edge case|zero case|base case", review, re.I):
            signals.append("missed-boundary")
        if re.search(r"missing (?:lemma|theorem)|no matching (?:lemma|declaration)", finding+" "+formal, re.I):
            if "wiki_scout" in answers:
                signals.append("missing-lemma")
        if re.search(r"(?:missing|incomplete|unavailable) (?:source|definition|hypothesis)|"
                     r"(?:source|definition) (?:is )?(?:missing|unavailable)", finding, re.I):
            signals.append("source-gap")
        if re.search(r"back.translation|wrong quantifier|missing (?:direction|implication)", finding+" "+review, re.I):
            signals.append("translation-gap")
        if "reducer" in answers:
            words = set(answers["reducer"].lower().split())
            for role, answer in answers.items():
                if role == "reducer":
                    break
                if len(words) >= 12 and len(words.intersection(answer.lower().split())) >= .8*len(words):
                    signals.append("duplicate-work")
                    break
        if re.search(r"unsupported implication|circular reasoning|unproved assumption", finding+" "+review, re.I):
            signals.append("repeated-gap")
    else:
        for name, pattern in (("counterexample", r"counterexample|falsifying witness"),
                              ("lemma-transfer", r"apply the lemma|reuse|specialize"),
                              ("induction", r"\binduct(?:ion|ive)\b")):
            if re.search(pattern, finding, re.I):
                signals.append(name)
    return signals


def instruction(signal, family):
    kind, role, text = RULES[signal]
    if kind == "new-skill":
        name = "lts-"+family+"-"+signal
        text = (f"---\nname: {name}\ndescription: Test a recurring {signal} route for {family} work.\n---\n"
                f"# {signal.replace('-', ' ').title()}\n\nUse only when the current hypotheses match.\n\n"
                f"{text}\n\nStop on a missing premise. Preserve provenance and report uncertainty.\n")
    return dict(kind=kind, role=role, text=text)


def propose(samples, retired, trial=False):
    cohorts = {}
    for row in samples:
        if not row["usable"] or row.get("version"):
            continue
        for signal in row["signals"]:
            if signal in retired:
                continue
            kind, role, _ = RULES[signal]
            skill = row["skills"].get(role)
            if kind in ("skill", "new-skill") and not skill:
                continue
            cohorts.setdefault((signal, skill), {}).setdefault(row["problem"], row)
    for (signal, skill), group in sorted(cohorts.items(), key=lambda pair: -len(pair[1])):
        if len(group) < (5 if trial else 3):
            continue
        if trial and len({r.get("round", r["session"]) for r in group.values()}) < 2:
            continue
        evidence = [r["session"] for r in group.values()]
        first = next(iter(group.values()))
        family = first["family"]
        spec = instruction(signal, family)
        version = fingerprint([2, first["scope"], signal, spec, evidence])
        return dict(version=version, scope=first["scope"], signal=signal, evidence=evidence, skill=skill,
                    proposal=spec, status="proposed", route=first.get("route"), kind=first.get("kind"),
                    history=["proposed"], family=family)
    return None


def metrics(rows):
    n = len(rows)
    reviewed = sum(r["lesson"] == "reviewed" for r in rows)
    seconds = sum(r["seconds"] for r in rows)
    gross = sum(r["gross"] for r in rows) if all(r["gross"] is not None for r in rows) else None
    return dict(attempts=n, reviewed=reviewed, seconds=seconds, gross=gross,
                perHour=3600*reviewed/seconds if seconds else None,
                perMillion=1_000_000*reviewed/gross if gross else None)


def decision(version, rows):
    """Use unseen roots, balanced arms, then a rolling post-promotion check."""
    trial = [r for r in rows if r["version"] == version["version"] and r["usable"]]
    baseline = [r for r in trial if r["arm"] == "control"]
    candidate = [r for r in trial if r["arm"] == "candidate"]
    deployed = [r for r in trial if r["arm"] == "active"]
    before, after = metrics(baseline), metrics(candidate)
    version.update(control=before, candidate=after, recent=metrics(deployed[-4:]))
    if version["status"] == "active":
        recent = version["recent"]
        if len(deployed) >= 4 and (recent["reviewed"] < before["reviewed"]
                or recent["reviewed"] == 0 or recent["perHour"] < .8*after["perHour"]
                or (recent["perMillion"] is not None and after["perMillion"] is not None
                    and recent["perMillion"] < .8*after["perMillion"])):
            return "rolled-back"
        return "active"
    if len(baseline) == len(candidate) == 4:
        measured = before["perMillion"] is not None and after["perMillion"] is not None
        gains = (after["reviewed"] > before["reviewed"] or
                 after["perHour"] >= 1.1*before["perHour"] or
                 (measured and after["perMillion"] >= 1.1*before["perMillion"]))
        if (gains and after["reviewed"] >= max(2, before["reviewed"])
                and after["perHour"] >= before["perHour"]
                and (not measured or after["perMillion"] >= before["perMillion"])):
            return "active"
        return "rejected"
    return "testing"
