"""The local editor shares the CLI validators, permission resolver and revision store."""
from .config import HOST_LIMIT
from .config import (ConfigError, EMPTY, MODELS, MODES, PROVIDERS, ROLES, SKILLS,
                     STRATEGIES, TEMPLATES, WORKERS, check, choice, fields,
                     resolve_profile, validated)
from .config import DEFAULTS, team_access
from .workspace_data import history, overview, research


class Workspace:
    def __init__(self, *, snapshot=None, vault=None, evidence=None, limit=HOST_LIMIT, unavailable=()):
        self.snapshot, self.vault, self.evidence = snapshot, vault, evidence
        self.limits = dict(limit=limit, models=unavailable)

    def selection(self, db):
        try:
            run = db.bind({}, **self.limits)
        except ConfigError:
            # A selected profile may have been deleted in another client.
            run = db.bind(DEFAULTS, **self.limits)
            run["resetNeeded"] = True
        return run

    def boot(self, db):
        run = self.selection(db)
        from .config import project_settings
        root = db.directory.parent.parent
        settings = (project_settings(root, db, run=run) if db.directory == root/".lts/settings"
                    and (root/".lts/project.json").is_file() else None)
        return dict(projectSettings=settings, teams=db.listing("team"), models=MODELS, modes=MODES, strategies=STRATEGIES,
                    workers=WORKERS, baseTeam=TEMPLATES["team"]["balanced"], solo=TEMPLATES["team"]["solo"],
                    attached=dict(snapshot=bool(self.snapshot), vault=bool(self.vault), evidence=bool(self.evidence)),
                    profiles=db.listing("profile"), selected=run, providers=PROVIDERS,
                    roles=sorted(ROLES), skills=sorted(SKILLS),
                    blank=validated("profile", dict(EMPTY, name="New profile")))

    def call(self, db, action, data):
        if action == "boot":
            return self.boot(db)
        if action in ("run", "select"):
            fields(data, ("choices",), ("digest",))
            fields(data["choices"], ("profileId", "teamId", "researchMode", "searchStrategy"))
            if action == "select":
                check(isinstance(data.get("digest"), str), "Preview the selection before saving.")
                return db.bind(data["choices"], action="select", expected=data["digest"], **self.limits)
            return db.bind(data["choices"], **self.limits)
        if action in ("dashboard", "insights", "history", "research"):
            run = db.bind({}, **self.limits)
            check(data["digest"] == run["digest"], "Settings changed. Reopen this screen.")
            if action == "history":
                return history(self.vault, self.snapshot, run, data)
            if action == "research":
                return research(self.snapshot, run, data)
            return overview(self, run, insights=action == "insights")
        fields(data, ("kind",), ("id", "revision", "settings", "source"))
        kind = data["kind"]
        choice(kind, ("profile","team"), "editor")
        if action == "load":
            return db.get(kind, data["id"])
        if action == "preview":
            settings = validated(kind, data["settings"])
            if kind == "team":
                run = self.selection(db)
                check(data.get("source") == run["profileDigest"], "Profile changed. Reopen Teams.")
                return team_access(settings, run["permissions"], **self.limits)
            return resolve_profile(settings)
        if action == "save":
            key = data.get("id")
            check((key is None) == (data.get("revision") is None), "Select a current revision.")
            return db.save(kind, data["settings"], key=key, expected=data.get("revision"),
                           source=data.get("source"))
        raise ValueError("Invalid action.")
