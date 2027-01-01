"""One selected checkpoint for a trusted, authenticated external coordinator.

No network, credentials, public submissions or archive modifications here.
"""
import argparse
import base64
from datetime import datetime, timezone
from pathlib import Path
import re
import stat
import sys
from tempfile import TemporaryDirectory

from lts_research.research import witness_contract
from lts_research.memory.archive_remote import blob_id, name, oid
from lts_research.config import ConfigError, check, fields, parse
from lts_research.ledger import canonical, digest
from lts_research.project import local, project_root

BRANCH = "main"
from . import problems
LIMIT = 48 * 1024
PACKET_LIMIT = 70 * 1024
HEX64 = re.compile(r"[0-9a-f]{64}")
# Match the existing shared archive, observer and navigation target limit.
TARGET_LIMIT = 2048
TARGET = re.compile(r"(?:catalogue|extra|proofs|reductions|statements)/[A-Za-z0-9_-]+(?:[./][A-Za-z0-9_-]+)*")
ARTIFACT = re.compile(r"(?:proofs/([A-Za-z0-9_.-]+\.lean)|experiments/([A-Za-z0-9_.-]+\.json))")
from .shared import OBSERVATIONS

NOTES = ("claim", "blocker", "next")
DETAILS = ("method", *OBSERVATIONS)
SENSITIVE = re.compile(r"(?i)(?:gh[pousr]_|github[_-]pat_|bearer\s|sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{12,}|"
                       r"-----BEGIN |(?:token|secret|password|lease)[=:]|/home/|/Users/|[A-Z]:\\|"
                       r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,})")


# JSON object member syntax inserts quotes before the colon, so the text
# credential-label rule alone cannot recognize a structured credential field.
CREDENTIAL_FIELD = re.compile(
    r"(?i:(?:^|[\s_.-])(?:token|secret|password|lease|api[_-]?key|private[_-]?key|authorization)$)"
    r"|(?:Token|Secret|Password|Lease|ApiKey|PrivateKey)$")


def sensitive_text(text):
    return "\x00" in text or SENSITIVE.search(text) is not None


def sensitive_json(value):
    """Scan decoded JSON strings, keys and nested values, not escape syntax."""
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            if sensitive_text(item):
                return True
        elif isinstance(item, dict):
            for key, child in item.items():
                if sensitive_text(key) or CREDENTIAL_FIELD.search(key.strip()):
                    return True
                pending.append(child)
        elif isinstance(item, list):
            pending.extend(item)
    return False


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


def binding(root, settings=None):
    from lts_research.document import load
    data = (settings or load(root)).get("dotVault")
    fields(data, ("repo", "id", "branch"))
    name(data["repo"])
    check(type(data["id"]) is int and data["id"] > 0 and data["branch"] == BRANCH,
          "Invalid connector Vault binding.")
    return data


def bind(root, repo, repo_id):
    cfg = dict(repo=name(repo), id=repo_id, branch=BRANCH)
    check(type(repo_id) is int and repo_id > 0, "Use the verified numeric GitHub repository ID.")
    from lts_research.document import load, update
    if "dotVault" in load(root):
        check(binding(root) == cfg, "Existing binding differs; do not change it in place.")
    else:
        update(root, dotVault=cfg, create=("dotVault",))
    return cfg


def summary(value):
    fields(value, NOTES, DETAILS)
    check(all(isinstance(s, str) and 0 < len(s) <= 500 and s.isprintable()
              and not SENSITIVE.search(s) for s in value.values()), "Use short sanitized notes.")
    return value


class ConfidentialArtifact(ConfigError):
    """A private packet can be intact but unsuitable for search."""


def artifact_data(data, filename):
    check(0 < len(data) <= LIMIT, "Checkpoint size out of range.")
    text = data.decode("utf-8")
    if filename.endswith(".json"):
        sensitive = sensitive_json(parse(text))
    else:
        sensitive = sensitive_text(text)
    if sensitive:
        raise ConfidentialArtifact("Remove confidential metadata or credentials.")
    return data


def checked_packet(raw, cfg, expected=None):
    check(len(raw) <= PACKET_LIMIT and (expected is None or digest(raw) == expected),
          "Checkpoint digest or size mismatch.")
    row = parse(raw)
    fields(row, ("version", "vault", "target", "upstream", "engine", "notes", "file", "bytes", "sha256"),
           ("witnessContract",))
    check(row["version"] == 1 and row["vault"] == cfg and canonical(row) + b"\n" == raw,
          "Unrecognized checkpoint encoding or Vault.")
    check(isinstance(row["target"], str) and len(row["target"]) <= TARGET_LIMIT
          and TARGET.fullmatch(row["target"]), "Use an exact target path.")
    oid(row["upstream"])
    oid(row["engine"])
    summary(row["notes"])
    if "witnessContract" in row:
        witness_contract.validate(row["witnessContract"])
        check(not sensitive_json(row["witnessContract"]),
              "Remove confidential witness metadata.")
    filename = row["file"]
    check(isinstance(filename, str) and ARTIFACT.fullmatch("proofs/" + filename)
          or isinstance(filename, str) and ARTIFACT.fullmatch("experiments/" + filename),
          "Unexpected checkpoint filename.")
    data = base64.b64decode(row["bytes"], validate=True)
    check(digest(data) == row["sha256"], "Artifact digest mismatch.")
    return row, artifact_data(data, filename)


def spool(root, subfolder, filename):
    directory = local(root, "vault/dot-connector/" + subfolder)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return local(directory, filename)


def prepare(root, target, upstream, engine, selected, notes, *, witness=None):
    cfg = binding(root)
    check(ARTIFACT.fullmatch(selected), "Select one proof or JSON calculation from the project.")
    filename = Path(selected).name
    content = artifact_data(bounded(local(root, selected), LIMIT), filename)
    row = dict(version=1, vault=cfg, target=target, upstream=upstream, engine=engine,
               notes=summary(notes), file=filename, sha256=digest(content),
               bytes=base64.b64encode(content).decode("ascii"))
    if witness is not None:
        row["witnessContract"] = witness_contract.validate(witness)
    raw = canonical(row) + b"\n"
    checked_packet(raw, cfg)
    key = digest(raw)
    packet = spool(root, "outbox", key + ".json")
    if packet.exists():
        check(bounded(packet, PACKET_LIMIT) == raw, "Local outbox conflict.")
    else:
        new_file(packet, raw)
    return dict(sha256=key, packet=str(packet), **cfg)



def inbox_packet(root, key, file):
    check(isinstance(key, str) and HEX64.fullmatch(key), "Invalid checkpoint identifier.")
    check(isinstance(file, str) and re.fullmatch(r"vault/dot-connector/inbox/[0-9a-f]{64}\.json", file)
          and Path(file).name == key + ".json", "Use the exact connector inbox packet.")
    return bounded(local(root, file), PACKET_LIMIT)


ORIGIN = "dot-checkpoint-v1"


def round_record(raw, cfg, key, commit=None, at=None, *, folders=None):
    """Project immutable checkpoint evidence, not an invented native session."""
    item, body = checked_packet(raw, cfg, key)
    check((commit is None) == (at is None), "Supply both verified creation commit and UTC date, or neither.")
    if commit is not None:
        oid(commit)
        stamp = datetime.fromisoformat(at)
        check(stamp.tzinfo is not None, "Checkpoint date must be timezone-aware.")
        at = stamp.astimezone(timezone.utc).isoformat()
    notes = item["notes"]
    details = {k: notes[k] for k in DETAILS if k in notes}
    key_id = checkpoint_id(key)
    return dict(id=key_id, target=item["target"], revision=item["upstream"], origin=ORIGIN,
                mode="research-only", profile="Dot", method="Dot checkpoint",
                started=None, ended=at, tokens=None, verification="unconfirmed",
                **({"details": details} if details else {}),
                outcome=notes["claim"], failure=notes["blocker"], next=notes["next"], lemmas=[],
                checkpoint=dict(path=problems.asset(item["target"],item["file"],item["sha256"], folders), sha256=key, artifact=item["file"],
                                blob=blob_id(body), artifactSha256=item["sha256"], engine=item["engine"],
                                creationCommit=commit, observedAt=at))


def round_projection(raw, cfg, key, commit=None, at=None, *, tree=()):
    folders = problems.layout(tree)
    row = round_record(raw, cfg, key, commit, at, folders=folders)
    packet, data = checked_packet(raw, cfg, key)
    if "witnessContract" in packet:
        row["witnessContract"] = packet["witnessContract"]
    files = problems.files(row, folders)
    # Replaying a moved packet must reproduce the original note byte for byte.
    physical = row["checkpoint"]["path"]
    if "/members/" in physical and isinstance(tree, dict):
        path = next(p for p in files if problems.NOTE.fullmatch(p))
        if path in tree and tree[path] != blob_id(files[path]):
            parts = physical.split("/")
            legacy = "/".join(parts[:2]+parts[4:])
            previous = problems.encode(dict(row,checkpoint=dict(row["checkpoint"],path=legacy)))
            if tree[path] == blob_id(previous):
                files[path] = previous
    files[row["checkpoint"]["path"]] = data
    return dict(id=row["id"], sha256=key, origin=ORIGIN, verifiedProof=False,
                files={p: b.decode("utf-8") for p, b in files.items()})


def project_round(root, key, file, commit=None, at=None, *, tree=()):
    return round_projection(inbox_packet(root, key, file), binding(root), key, commit, at, tree=tree)



def checkpoint_id(key):
    return digest((ORIGIN + ":" + key).encode())[:24]


def recovery_packet(note, data, cfg, *, original_branch=None):
    """Reconstruct an inbox packet from two pinned files after a host reset."""
    row = problems.decode(note)
    cp = row["checkpoint"]
    check(row["origin"] == ORIGIN and cp["blob"] == blob_id(data)
          and cp["path"] == problems.asset(row["target"], cp["artifact"], digest(data), problems.location(cp["path"]))
          and cp["artifactSha256"] == digest(data), "Changed checkpoint contents.")
    packet = dict(version=1, vault=cfg, target=row["target"], upstream=row["revision"],
                  engine=cp["engine"], notes=dict(claim=row["outcome"], blocker=row["failure"],
                  next=row["next"]), file=cp["artifact"], sha256=digest(data),
                  bytes=base64.b64encode(data).decode("ascii"))
    if "details" in row:
        fields(row["details"], (), DETAILS)
        packet["notes"].update(row["details"])
    if "witnessContract" in row:
        packet["witnessContract"] = row["witnessContract"]
    raw = canonical(packet)+b"\n"
    checked_packet(raw,cfg)
    if digest(raw) != cp["sha256"]:
        # A migration changes the transport binding. Verify its original stamp
        # without routing any operation to the archived destination.
        check(original_branch and digest(canonical(dict(packet, vault=dict(
            cfg, branch=original_branch)))+b"\n") == cp["sha256"], "Wrong packet identity.")
    return raw


def restore(root, key, target, upstream, file):
    row, body = checked_packet(inbox_packet(root, key, file), binding(root), key)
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
        if "witnessContract" in row:
            new_file(local(staged, "witness-contract.json"), canonical(row["witnessContract"]) + b"\n")
        if directory.exists():
            raise FileExistsError(directory.name)
        staged.rename(directory)
    result = dict(restored=True, path=str(directory / "artifact" / row["file"]),
                  sha256=row["sha256"], verifiedProof=False)
    if "witnessContract" in row:
        # Advisory side-index of this exact admission. An unavailable index
        # must not make an otherwise successful restore fail.
        from lts_research.research import structural_recall
        result["structureIndexed"] = structural_recall.optional_restore(root, key, file, target=target, upstream=upstream)
    return result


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
    for key in DETAILS:
        stage.add_argument("--" + ("proof-status" if key == "proofStatus" else key), dest=key)
    stage.add_argument("--witness-contract", help="optional project-relative experiments JSON record")
    projection = cmds.add_parser("project-round")
    for key in ("key", "file"):
        projection.add_argument("--"+key, required=True)
    projection.add_argument("--commit")
    projection.add_argument("--at")
    for action in ("restore", "index-structure"):
        recover = cmds.add_parser(action)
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
            witness = None
            if args.witness_contract is not None:
                check(re.fullmatch(r"experiments/[A-Za-z0-9_.-]+\.json", args.witness_contract),
                      "Select one project experiment JSON contract.")
                witness = witness_contract.validate(parse(bounded(local(root, args.witness_contract),
                                                                    witness_contract.LIMIT)))
            value = prepare(root, args.target, args.upstream, args.engine, args.file,
                            {k: getattr(args, k) for k in NOTES + DETAILS if getattr(args, k) is not None},
                            witness=witness)
        elif args.action == "project-round":
            value = project_round(root, args.key, args.file, args.commit, args.at)
        elif args.action == "index-structure":
            from lts_research.research import structural_recall
            try:
                indexed = structural_recall.index_restored(root, args.key, args.file,
                                                            target=args.target, upstream=args.upstream)
            except structural_recall.SAFE:
                check(False, "Local structural index unavailable or exact restored checkpoint not admitted.")
            value = dict(indexed=indexed, verifiedProof=False)
        else:
            value = restore(root, args.key, args.target, args.upstream, args.file)
        sys.stdout.buffer.write(canonical(value) + b"\n")
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        parser.exit(1, "Connector checkpoint blocked: check the path, binding, scope and content.\n")


if __name__ == "__main__":
    raise SystemExit(main())
