"""One selected checkpoint for a trusted, authenticated external coordinator.

No network, credentials, public submissions or archive modifications here.
"""
import argparse
import base64
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory

from .archive_remote import name, oid
from .config import check, fields, parse
from .ledger import canonical, digest
from .project import local, project_root

BINDING = ".lts/dot-vault.json"
BRANCH = "research-vault"
PREFIX = "dot-checkpoints/v1/"
LIMIT = 48 * 1024
PACKET_LIMIT = 70 * 1024
HEX64 = re.compile(r"[0-9a-f]{64}")
TARGET = re.compile(r"(?:catalogue|extra|proofs|reductions|statements)/[A-Za-z0-9_-]+(?:[./][A-Za-z0-9_-]+){0,24}")
ARTIFACT = re.compile(r"(?:proofs/([A-Za-z0-9_.-]+\.lean)|experiments/([A-Za-z0-9_.-]+\.json))")
NOTES = ("claim", "blocker", "next")
SENSITIVE = re.compile(r"(?i)(?:gh[pousr]_|github[_-]pat_|bearer\s|sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{12,}|"
                       r"-----BEGIN |(?:token|secret|password|lease)[=:]|/home/|/Users/|[A-Z]:\\|"
                       r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,})")


def bounded(path, limit):
    info = path.lstat()
    check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "Use one regular, unlinked project file.")
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    check(0 < len(data) <= limit, "Checkpoint size out of range.")
    return data


def new_file(path, data):
    with path.open("xb") as f:
        f.write(data)
    path.chmod(0o600)


def binding(root):
    data = parse(bounded(local(root, BINDING), 4096))
    fields(data, ("repo", "id", "branch"))
    name(data["repo"])
    check(type(data["id"]) is int and data["id"] > 0 and data["branch"] == BRANCH,
          "Invalid connector Vault binding.")
    return data


def bind(root, repo, repo_id):
    cfg = dict(repo=name(repo), id=repo_id, branch=BRANCH)
    check(type(repo_id) is int and repo_id > 0, "Use the verified numeric GitHub repository ID.")
    p = local(root, BINDING)
    if p.exists():
        check(binding(root) == cfg, "Existing binding differs; do not change it in place.")
    else:
        new_file(p, canonical(cfg) + b"\n")
    return cfg


def summary(value):
    fields(value, NOTES)
    check(all(isinstance(s, str) and 0 < len(s) <= 500 and s.isprintable()
              and not SENSITIVE.search(s) for s in value.values()), "Use short sanitized notes.")
    return value


def artifact_data(data, filename):
    check(0 < len(data) <= LIMIT, "Checkpoint size out of range.")
    text = data.decode("utf-8")
    check("\x00" not in text and not SENSITIVE.search(text), "Remove confidential metadata or credentials.")
    if filename.endswith(".json"):
        parse(text)
    return data


def checked_packet(raw, cfg, expected=None):
    check(len(raw) <= PACKET_LIMIT and (expected is None or digest(raw) == expected),
          "Checkpoint digest or size mismatch.")
    row = parse(raw)
    fields(row, ("version", "vault", "target", "upstream", "engine", "notes", "file", "bytes", "sha256"))
    check(row["version"] == 1 and row["vault"] == cfg and canonical(row) + b"\n" == raw,
          "Unrecognized checkpoint encoding or Vault.")
    check(isinstance(row["target"], str) and TARGET.fullmatch(row["target"]), "Use an exact target path.")
    oid(row["upstream"])
    oid(row["engine"])
    summary(row["notes"])
    filename = row["file"]
    check(isinstance(filename, str) and ARTIFACT.fullmatch("proofs/" + filename)
          or isinstance(filename, str) and ARTIFACT.fullmatch("experiments/" + filename),
          "Unexpected checkpoint filename.")
    data = artifact_data(base64.b64decode(row["bytes"], validate=True), filename)
    check(digest(data) == row["sha256"], "Artifact digest mismatch.")
    return row, data


def spool(root, subfolder, filename):
    directory = local(root, "vault/dot-connector/" + subfolder)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return local(directory, filename)


def prepare(root, target, upstream, engine, selected, notes):
    cfg = binding(root)
    check(ARTIFACT.fullmatch(selected), "Select one proof or JSON calculation from the project.")
    filename = Path(selected).name
    content = artifact_data(bounded(local(root, selected), LIMIT), filename)
    raw = canonical(dict(version=1, vault=cfg, target=target, upstream=upstream, engine=engine,
                         notes=summary(notes), file=filename, sha256=digest(content),
                         bytes=base64.b64encode(content).decode("ascii"))) + b"\n"
    checked_packet(raw, cfg)
    key = digest(raw)
    packet = spool(root, "outbox", key + ".json")
    if packet.exists():
        check(bounded(packet, PACKET_LIMIT) == raw, "Local outbox conflict.")
    else:
        new_file(packet, raw)
    return dict(sha256=key, path=PREFIX + key + ".json", packet=str(packet), **cfg)


def restore(root, key, target, upstream, file):
    check(isinstance(key, str) and HEX64.fullmatch(key), "Invalid checkpoint identifier.")
    check(isinstance(file, str) and re.fullmatch(r"vault/dot-connector/inbox/[0-9a-f]{64}\.json", file)
          and Path(file).name == key + ".json", "Use the exact connector inbox packet.")
    row, body = checked_packet(bounded(local(root, file), PACKET_LIMIT), binding(root), key)
    check((row["target"], row["upstream"]) == (target, upstream), "Wrong target or revision.")
    directory = spool(root, "restored", key)
    # Stage the entire restore so a failed file write cannot leave a
    # half-restored checkpoint that blocks the next attempt.
    if directory.exists():
        raise FileExistsError(directory.name)
    with TemporaryDirectory(dir=directory.parent) as tmp:
        staged = Path(tmp) / "restore"
        artifact = staged / "artifact"
        artifact.mkdir(mode=0o700, parents=True)
        new_file(local(artifact, row["file"]), body)
        new_file(local(staged, "resume.json"), canonical(row["notes"]) + b"\n")
        if directory.exists():
            raise FileExistsError(directory.name)
        staged.rename(directory)
    return dict(restored=True, path=str(directory / "artifact" / row["file"]),
                sha256=row["sha256"], verifiedProof=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    cmds = parser.add_subparsers(dest="action", required=True)
    connector = cmds.add_parser("bind")
    connector.add_argument("repo")
    connector.add_argument("id", type=int)
    cmds.add_parser("status")
    stage = cmds.add_parser("prepare")
    for key in ("target", "upstream", "engine", "file", *NOTES):
        stage.add_argument("--" + key, required=True)
    recover = cmds.add_parser("restore")
    for key in ("key", "target", "upstream", "file"):
        recover.add_argument("--" + key, required=True)
    args = parser.parse_args(argv)
    try:
        root = project_root(args.project)
        bounded(local(root, ".lts/project.json"), 4096)
        if args.action == "bind":
            value = bind(root, args.repo, args.id)
        elif args.action == "status":
            value = binding(root)
        elif args.action == "prepare":
            value = prepare(root, args.target, args.upstream, args.engine, args.file,
                            {key: getattr(args, key) for key in NOTES})
        else:
            value = restore(root, args.key, args.target, args.upstream, args.file)
        print(canonical(value).decode())
        return 0
    except (OSError, ValueError, TypeError):
        parser.exit(1, "Connector checkpoint blocked: check the path, binding, scope and content.\n")


if __name__ == "__main__":
    raise SystemExit(main())
