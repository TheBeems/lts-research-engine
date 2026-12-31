"""Record local observations and display the current research facts."""
from lts_research.evaluation import observer_store


def family(key):
    if key.startswith("statements/"):
        return key.split("/")[1].split("-")[0]
    return "step" if ".R" in key else "proof"


def command(root, action):
    from lts_research.research import campaign
    from lts_research import onboarding, project
    from lts_research.store import Store
    if action == "status":
        with Store(project.settings(root), readonly=True) as db:
            run = db.bind({})
        result = observer_store.status(root, run["permissions"]["learning"])
        if result["enabled"]:
            from .desk_history import statistics
            result["desk"] = statistics(root, run["permissions"])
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
            if mode == action:
                return dict(mode=mode, changed=False)
            profile = db.get("profile", run["profileId"])
            db.save("profile", profile["settings"] | dict(learning=action),
                    key=profile["id"], expected=profile["revision"])
            return dict(mode=action, changed=True, started=False,
                        nextAction="Review settings and reconfirm delivery before research.")
    return change(root)
