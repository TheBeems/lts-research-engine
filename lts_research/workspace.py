"""The local editor shares the CLI validators, permission resolver and revision store."""
from .config import (ConfigError, EMPTY, PROVIDERS, ROLES, SKILLS, check, choice, fields,
                     resolve_profile, validated)
from .store import DEFAULTS


class Workspace:
    def boot(self, db):
        try:
            run = db.bind({})
        except ConfigError:
            # A selected profile may have been deleted in another client.
            run = db.bind(DEFAULTS)
            run["resetNeeded"] = True
        return dict(profiles=db.listing("profile"), selected=run, providers=PROVIDERS,
                    roles=sorted(ROLES), skills=sorted(SKILLS),
                    blank=validated("profile", dict(EMPTY, name="New profile")))

    def call(self, db, action, data):
        if action == "boot":
            return self.boot(db)
        fields(data, ("kind",), ("id", "revision", "settings", "source"))
        kind = data["kind"]
        choice(kind, ("profile",), "editor")
        if action == "load":
            return db.get(kind, data["id"])
        if action == "preview":
            return resolve_profile(validated(kind, data["settings"]))
        if action == "save":
            key = data.get("id")
            check((key is None) == (data.get("revision") is None), "Select a current revision.")
            return db.save(kind, data["settings"], key=key, expected=data.get("revision"),
                           source=data.get("source"))
        raise ValueError("Invalid action.")
