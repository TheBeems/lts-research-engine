"""Local CLI editor. Commands produce JSON without contacting a provider."""
from argparse import ArgumentTypeError
import json
from pathlib import Path

from .config import (EMPTY, MODELS, MODES, PROVIDERS, STRATEGIES, TEMPLATES,
                     check, parse, resolve_profile, resolve_team, schemas)
from .store import Store, config_home


def positive(text):
    if not text.isascii() or not text.isdigit() or int(text) < 1:
        raise ArgumentTypeError("Expected a positive integer.")
    return int(text)


def preview_options(parser):
    parser.add_argument("--unavailable-provider", choices=PROVIDERS, action="append", default=[])
    parser.add_argument("--unavailable-model", choices=MODELS, action="append", default=[])
    parser.add_argument("--limit", type=positive, default=5, help="host capacity including the lead")


def commands(root, groups):
    root.add_argument("--config-dir", type=Path, help="local settings directory")
    for kind in ("profile", "team"):
        group = groups.add_parser(kind, help="manage a saved " + kind)
        tasks = group.add_subparsers(dest="action", required=True)
        tasks.add_parser("list")
        tasks.add_parser("new").add_argument("name")
        incoming = tasks.add_parser("import")
        incoming.add_argument("file", type=Path)
        incoming.add_argument("--name")
        for action in ("show", "explain", "edit", "save-as", "rename", "reset", "export", "delete"):
            aliases = {"edit": ["save"], "save-as": ["duplicate"]}.get(action, [])
            command = tasks.add_parser(action, aliases=aliases)
            command.add_argument("id")
            if action in ("reset", "edit", "rename", "delete"):
                command.add_argument("--revision", required=True, type=positive)
            if action in ("rename", "save-as"):
                command.add_argument("name")
            if action == "delete":
                command.add_argument("--confirm", action="store_true", required=True)
            if action == "export":
                command.add_argument("file", type=Path)
            if action == "explain":
                preview_options(command)
                if kind == "profile":
                    command.add_argument("--role")
            if action in ("edit", "save-as"):
                command.add_argument("--set", dest="edits", nargs=2, action="append",
                                     metavar=("PATH", "JSON"), default=[])
                command.add_argument("--unset", action="append", default=[], metavar="PATH")
                if kind == "profile":
                    command.add_argument("--disable", choices=PROVIDERS, action="append", default=[])
                    command.add_argument("--enable", choices=PROVIDERS, action="append", default=[])
                    command.add_argument("--lean", choices=("on", "off"))
    runs = groups.add_parser("run", help="preview or pin settings without starting research")
    tasks = runs.add_subparsers(dest="action", required=True)
    tasks.add_parser("show").add_argument("id")
    for action in ("preview", "select", "bind"):
        command = tasks.add_parser(action)
        command.add_argument("--file", type=Path)
        command.add_argument("--profile", dest="profileId")
        command.add_argument("--team", dest="teamId")
        command.add_argument("--mode", dest="researchMode", choices=MODES)
        command.add_argument("--strategy", dest="searchStrategy", choices=STRATEGIES)
        preview_options(command)


def apply_edits(settings, args):
    for path, raw in [*args.edits, *((key, None) for key in args.unset)]:
        check(path.startswith("/") and path.split("/")[1] != "name", "Use /field paths or rename.")
        parts = path[1:].split("/")
        obj = settings
        for key in parts[:-1]:
            check(isinstance(obj, dict) and key in obj, "Unknown path. Add the parent object first.")
            obj = obj[key]
        check(isinstance(obj, dict) and parts[-1], "Select a field. Replace arrays as a whole.")
        if raw is None:
            check(parts[-1] in obj, "Cannot remove an absent setting.")
            del obj[parts[-1]]
        else:
            obj[parts[-1]] = parse(raw)
    if args.group == "profile":
        check(not set(args.enable).intersection(args.disable), "Conflicting provider flags.")
        providers = settings.get("providers")
        check(isinstance(providers, list), "Expected a provider list.")
        for key in args.enable:
            if key not in providers:
                providers.append(key)
        settings["providers"] = [p for p in providers if p not in args.disable]
        if args.lean:
            check(isinstance(settings.get("localLean"), dict), "Missing Lean settings.")
            settings["localLean"]["enabled"] = args.lean == "on"


def execute(args):
    with Store(args.config_dir or config_home()) as store:
        kind, action = args.group, args.action
        if kind == "run":
            if action == "show":
                return store.historical(args.id)
            edits = {k: vars(args)[k] for k in ("profileId", "teamId", "researchMode", "searchStrategy")
                     if vars(args)[k] is not None}
            document = parse(args.file.read_bytes()) if args.file else None
            check(not args.file or isinstance(document, dict), "Expected a run document.")
            return store.bind(edits, action=action, document=document,
                              unavailable=args.unavailable_provider, models=args.unavailable_model,
                              limit=args.limit)
        if action == "list":
            return {"items": store.listing(kind)}
        if action == "new":
            base = EMPTY if kind == "profile" else TEMPLATES["team"]["solo"]
            return store.save(kind, dict(base, name=args.name))
        if action == "import":
            return {"imported": store.import_data(kind, parse(args.file.read_bytes()), args.name)}
        item = store.get(kind, args.id)
        settings = item["settings"]
        if action == "show":
            return item
        if action == "export":
            data = ({"profiles": {args.id: settings}} if kind == "profile"
                    else dict(settings, id=args.id))
            data["schemaVersion"] = item["schemaVersion"]
            with args.file.open("x", encoding="utf-8") as file:
                json.dump(data, file, indent=2)
            return {"exported": args.id, "revision": item["revision"]}
        if action == "delete":
            return store.delete(kind, args.id, args.revision, args.confirm)
        if action == "explain":
            if kind == "team":
                return resolve_team(settings, args.unavailable_model, args.limit)
            plan = resolve_profile(settings, unavailable=args.unavailable_provider)
            if args.role is not None:
                check(args.role in plan["roles"], "Role unavailable in this profile.")
                plan["roles"] = {args.role: plan["roles"][args.role]}
                plan["schemas"] = schemas(plan, args.role)
            return plan
        if action in ("save-as", "duplicate"):
            apply_edits(settings, args)
            return store.save(kind, dict(settings, name=args.name), source=item["source"])
        if action == "rename":
            settings["name"] = args.name
        elif action == "reset":
            if item["source"] is not None:
                base = TEMPLATES[kind][item["source"]]
            else:
                base = EMPTY if kind == "profile" else TEMPLATES["team"]["solo"]
            settings = dict(base, name=settings["name"])
        else:
            apply_edits(settings, args)
        return store.save(kind, settings, key=args.id, expected=args.revision)
