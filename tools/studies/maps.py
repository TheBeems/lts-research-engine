"""Offline proof studies in a development checkout."""
import argparse
import json
from lts_research.config import check
from lts_research.research import proof_map as maps

READ = {"show", "history", "graph", "progress", "costs", "dashboard", "inventory", "brief", "panel"}
WRITE = {"create", "node", "revise", "route", "review", "link", "charge", "receipt", "reconstruct"}
READ.update(("pilot", "rubric", "ratings"))
WRITE.add("rate")
WRITE.update(("seal", "reveal", "plan", "synthesize", "challenge", "halt"))
LIMIT = 2**20
STUDY_READ = {"questions", "comparison", "design", "analysis"}
STUDY_WRITE = {"sample", "predict", "disclose", "register", "enroll", "observe", "preset"}


def change(state, action, data, root):
    if action == "rate":
        from tools.studies.proof_rubric import record
        record(state, data)
        return state
    if action in ("plan", "synthesize", "challenge", "halt"):
        from tools.studies.proof_pilot import advance
        advance(state, action, data)
        return state
    if action in ("seal", "reveal"):
        from tools.studies.proof_panel import panel
        panel(state, action, data)
        return state
    if action in ("node", "route", "review", "reconstruct"):
        state.pop("panel", None)
        state.pop("pilot", None)
    if action == "reconstruct":
        from tools.studies.proof_history import reconstruct
        reconstruct(state, data)
        return state
    if action == "receipt":
        from tools.studies.proof_dashboard import receipt
        receipt(state, data)
        return state
    if action == "charge":
        from tools.studies.proof_cost import charge
        charge(state, data)
        return state
    return maps.change(state, action, data, root)


def run(root, access, action, key, at=None, data=None):
    if action in maps.READ | maps.WRITE:
        return maps.run(root, access, action, key, at, data)
    maps.ident(key)
    study = action in STUDY_READ | STUDY_WRITE
    if study:
        key = "study/"+key
    write = action in WRITE | STUDY_WRITE
    check(write or action in READ | STUDY_READ, "Unknown proof map action.")
    with maps.snapshots(root, access, key, write) as (db, latest):
        if not write:
            version = latest if at is None else at
            state = maps.read(db, key, version)
            if study:
                if action in ("design", "analysis"):
                    from tools.studies.proof_study import summary
                    check(state["kind"] == "prospective", "Select a prospective study.")
                    return dict(version=version, **(state if action == "design" else summary(state)))
                from tools.studies.proof_replay import report
                return dict(version=version, **report(state, action))
            if action in ("rubric", "ratings"):
                from tools.studies.proof_rubric import ratings, rubric
                return dict(version=version, **(rubric() if action == "rubric" else ratings(state)))
            if action == "pilot":
                from tools.studies.proof_pilot import status
                return dict(version=version, **status(state))
            if action in ("brief", "panel"):
                from tools.studies.proof_panel import brief, compare
                return dict(version=version, **(brief if action == "brief" else compare)(state))
            if action == "inventory":
                from tools.studies.proof_history import inventory
                return dict(version=version, **inventory(state))
            if action == "dashboard":
                from tools.studies.proof_dashboard import dashboard
                return dict(version=version, **dashboard(state))
            if action == "costs":
                from tools.studies.proof_cost import costs
                return dict(version=version, **costs(state))
        if action in ("create", "sample", "register", "preset"):
            check(not latest and at is None, "Map already exists or unexpected --at.")
        else:
            check(latest and at == latest, "Supply --at with the current version. Reload before editing.")
        state = maps.read(db, key, latest) if latest else {}
        if action == "preset":
            from tools.studies.proof_contrasts import prepare
            updated = prepare(data)
        elif action == "register":
            from tools.studies.proof_study import register
            updated = register(data)
        elif action in ("enroll", "observe"):
            from tools.studies.proof_study import enroll, observe, reserve
            check(state["kind"] == "prospective", "Select a prospective study.")
            if action == "enroll":
                enroll(state, data)
                reserve(db, [data["question"]["target"]])
            else:
                observe(state, data)
            updated = state
        elif study:
            from tools.studies.proof_replay import record, sample
            updated = sample(data) if action == "sample" else state
            if action == "sample":
                from tools.studies.proof_study import reserve
                reserve(db, [case["question"]["target"] for case in updated["cases"].values()])
            else:
                record(updated, action, data)
        else:
            updated = change(state, action, data, root)
        return maps.append(db, key, latest, action, updated)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("action", choices=sorted(READ | WRITE | STUDY_READ | STUDY_WRITE))
    parser.add_argument("key")
    parser.add_argument("--at", type=int)
    print(json.dumps(maps.execute(parser.parse_args(argv), run, WRITE | STUDY_WRITE)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
