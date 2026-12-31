"""Local analysis of observable work and bounded private experiments."""
from collections import defaultdict
from contextlib import closing
import sqlite3

from lts_research.evaluation import evolution, observer_store
from lts_research.config import ConfigError, WORKERS, check, fingerprint, parse
from lts_research.ledger import digest
from lts_research.skills.skill_files import METHODS, markdown
from lts_research.project import local


def family(key):
    if key.startswith("statements/"):
        return key.split("/")[1].split("-")[0]
    return "step" if ".R" in key else "proof"


def advice(root, run):
    permissions = run["permissions"]
    if permissions["learning"] == "off" or permissions["storage"] != "vault":
        return {}
    path = local(root, "vault/sessions.sqlite")
    if not path.exists():
        return {}
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='research_sessions'").fetchone():
            return {}
        rows = db.execute("SELECT data FROM research_sessions ORDER BY rowid DESC LIMIT 100")
        return learn((parse(row[0]) for row in rows), run["searchStrategy"])


def learn(states, strategy):
    # Keep one pseudo-success and one pseudo-failure to temper tiny samples.
    groups = defaultdict(lambda: [0, 0, 0])
    for state in states:
        attempt = state.get("exploration")
        if not (state.get("closed") and state.get("strategy") == strategy and attempt
                and attempt.get("version") == 1 and state.get("lesson")):
            continue
        for bucket in (family(attempt["key"]), attempt.get("skill")):
            if bucket:
                counts = groups[bucket]
                counts[0] += 1
                counts[1] += int(state["lesson"] == "reviewed")
                counts[2] += max(0, state["end"] - state["start"])
    return {name: dict(trials=n, reviewed=k, meanSeconds=round(seconds/n),
                       score=round((k+1)/(n+2)/(1+seconds/n/600), 4))
            for name, (n, k, seconds) in groups.items()}


UNAVAILABLE = (OSError, sqlite3.Error, ConfigError, KeyError, TypeError, ValueError, IndexError, OverflowError)


def start(root, run, state):
    access = run["permissions"]
    if access["learning"] == "off" or access["storage"] != "vault":
        return None
    return Observer(root, run, state)


class Observer:
    def __init__(self, root, run, state):
        self.root, self.run, self.state = root, run, state
        self.mode = run["permissions"]["learning"]
        self.version = self.arm = self.scope = None
        self.turns, self.answers, self.skills = [], {}, {}
        self.review = self.finding = ""
        self.blocker = None
        self.warning = None

    def turn(self, role, prompt, answer, seconds, gross):
        self.turns.append(dict(role=role, seconds=round(seconds, 4), gross=gross,
                               inputDigest=digest(prompt.encode()), outputDigest=digest(answer.encode())))
        if role == "proof_reviewer":
            self.review = answer
        elif role != "lead":
            self.answers[role] = answer

    def prepare(self, selection, row, missing):
        try:
            self._prepare(selection, row, missing)
        except UNAVAILABLE:
            self.warning = "Observer unavailable. Using the original instructions."

    def _prepare(self, selection, row, missing):
        from lts_research.memory.shared import problem
        self.selection = selection
        self.difficulty = row["difficulty"]
        self.problem = problem(selection["key"])
        self.family = family(selection["key"])
        self.missing = list(missing)
        access = self.run["permissions"]
        self.skills["lead"] = selection["skill"]
        for role in selection["roles"]:
            grants = access["roles"].get(WORKERS[role], {}).get("skills", [])
            self.skills[role] = grants[0] if grants else None
        self.versions = {role: fingerprint(markdown(METHODS[name])) for role, name in self.skills.items() if name}
        from lts_research.research.exploration import QUESTIONS, TASK
        self.tasks = {role: fingerprint(QUESTIONS[role]) for role in selection["roles"]}
        self.tasks["lead"] = fingerprint(TASK)
        # Only compare similar tasks and budgets, with the same effective team and skill versions.
        self.scope = fingerprint([3, self.family, row.get("kind"), row["difficulty"]//10, sorted(missing),
                                  self.run["searchStrategy"],
                                  self.run["researchMode"], self.run["teamDigest"], self.state["limit"],
                                  self.state["budget"], round((self.state["deadline"]-self.state["start"])/300),
                                  {k: v for k, v in access.items() if k != "learning"}, self.versions, self.tasks,
                                  selection["roles"]])
        if self.mode != "evolve" or "desk detail" in missing:
            return
        version, arm = observer_store.schedule(self.root, self.scope, self.problem)
        if version:
            # Reconstruct instructions from engine code. Never execute data from the diary or database.
            spec = evolution.instruction(version["signal"], self.family)
            check(spec == version["proposal"], "Proposal changed.")
            if spec["kind"] in ("skill", "new-skill") and not self.skills.get(spec["role"]):
                return
            self.version, self.arm = version, arm

    def adjustment(self, role):
        if self.arm in ("candidate", "active"):
            spec = evolution.instruction(self.version["signal"], self.family)
            if spec["role"] == role:
                return spec["kind"], spec["text"]
        return None, ""

    def order(self, roles):
        if self.adjustment("lean_formalizer")[0] == "order":
            return sorted(roles, key=lambda name: name != "lean_formalizer")
        return roles

    def finish(self, result, lesson):
        if not self.scope:
            return dict(observer=dict(mode=self.mode, warning=self.warning))
        try:
            seconds = result["end"]-result["start"]
            gross = None if result["tokens"] is None else result["tokens"]+result["cached"]
            signals = evolution.diagnose(self.finding, self.answers, self.review, lesson, list(self.answers))
            if self.blocker == "incomplete-statement" and "translation-gap" not in signals:
                signals.append("translation-gap")
            usable = (not self.warning and bool(gross) and seconds > 0 and not result["overrun"]
                      and not {"desk detail", "synthesis window", "wiki", "full specialist guide"}.intersection(self.missing)
                      and lesson != "unverified"
                      and set(self.answers) == set(self.selection["roles"]))
            row = dict(session=result["session"], round=self.state.get("campaign") or result["session"],
                       problem=self.problem, family=self.family, scope=self.scope,
                       seconds=seconds, gross=gross, lesson=lesson, signals=signals, turns=self.turns,
                       key=self.selection["key"], difficulty=self.difficulty, end=result["end"],
                       skills=self.skills, skillVersions=self.versions, tasks=self.tasks,
                       missing=self.missing, usable=usable, diagnosticVersion=2, blocker=self.blocker,
                       version=self.version["version"] if self.version else None, arm=self.arm)
            version = observer_store.record(self.root, row, self.mode)
            report = dict(mode=self.mode, signals=signals, usable=row["usable"], arm=self.arm)
            try:
                report["journal"] = observer_store.journal(self.root, row)
            except UNAVAILABLE:
                report["warning"] = "Could not append the private journal."
            if version:
                report.update(version=version["version"], status=version["status"])
            if self.warning:
                report.update(warning=self.warning)
            return dict(observer=report)
        except UNAVAILABLE:
            return dict(observer=dict(mode=self.mode, warning="Could not complete private analysis."))


def command(root, action, version=None):
    from lts_research.research import campaign
    from lts_research import onboarding, project
    from lts_research.store import Store
    check(action == "rollback" or version is None, "Specify a version only for rollback.")
    if action in ("status", "advice", "strategy", "skill-gaps"):
        with Store(project.settings(root), readonly=True) as db:
            run = db.bind({})
        if action == "skill-gaps":
            from lts_research.evaluation import strategy_log, strategy_discovery
            return strategy_discovery.proposals(strategy_log.reports(root, run["permissions"]))
        if action == "strategy":
            from lts_research.evaluation import strategy_log, strategy_trials
            rows = strategy_log.reports(root, run["permissions"])
            return strategy_trials.dashboard(rows)
        if action == "advice":
            check(run["permissions"]["learning"] != "off", "Observer off.")
            from lts_research.research.research_notes import methods
            result = observer_store.recommendations(root)
            from lts_research.research.chat import statistics
            result["desk"] = statistics(root, run["permissions"])
            result["archiveMethods"] = methods(root, run["permissions"])
            return result
        result = observer_store.status(root, run["permissions"]["learning"])
        if result["enabled"]:
            from lts_research.research.chat import statistics
            result["desk"] = statistics(root, run["permissions"])
            result["byMethod"] = advice(root, run)
            from lts_research.memory import dot_observer
            result["dot"] = dot_observer.status(root, run["permissions"])
        return result

    @campaign.exclusive
    def change(root):
        campaign.require_owner(root)
        onboarding.require_closed(root)
        with Store(project.settings(root)) as db:
            run = db.bind({})
            mode = run["permissions"]["learning"]
            if action == "rollback":
                check(version and mode != "off", "Choose an enabled observer and a version.")
                return observer_store.rollback(root, version)
            if mode == action:
                return dict(mode=mode, changed=False)
            profile = db.get("profile", run["profileId"])
            db.save("profile", profile["settings"] | dict(learning=action),
                    key=profile["id"], expected=profile["revision"])
            return dict(mode=action, changed=True, started=False,
                        nextAction="Review settings and reconfirm delivery before research.")
    return change(root)
