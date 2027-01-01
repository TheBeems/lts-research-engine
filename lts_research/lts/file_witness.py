"""Private, read-only CS package identity. Never run submitted data."""
from math import isfinite
import re
import stat

from lts_research import project
from lts_research.config import check, fields, fingerprint, parse
from lts_research.ledger import digest

LIMITS = {"README.md": 100_000, "answer.txt": 10_000_000, "claim.json": 20_000}
FOLDER = re.compile(r"evidence/cs/([a-z0-9][a-z0-9-]{2,70})/([A-Za-z0-9][A-Za-z0-9-]{0,38})-[1-9][0-9]{0,3}")


def identity(path, target, files):
    """Bind raw file hashes and the exact upstream folder using canonical JSON."""
    match = FOLDER.fullmatch(path)
    check(match and match[1] == target, "Wrong CS evidence folder or target.")
    fields(files, LIMITS)
    for value in files.values():
        check(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value), "Invalid file digest.")
    return fingerprint(dict(format="lts-cs-package-v1", path=path, files=files))


def file_check(path, target, data, artifact):
    """Check declared inventory and comparable integer measurements only."""
    fields(data, ("files", "direction", "record", "measured"))
    package = identity(path, target, data["files"])
    check(artifact is None or package == artifact, "Artifact digest does not cover this CS package.")
    direction, record, measured = data["direction"], data["record"], data["measured"]
    check(direction in ("above", "below") and type(record) is int and type(measured) is int,
          "Require a comparable record and independent integer measurement.")
    check(measured > record if direction == "above" else measured < record,
          "A file witness must strictly improve the current record.")
    return dict(data, files=dict(data["files"]))


def describe(directory, folder):
    """Hash the three regular files of an explicitly selected project workspace."""
    check(directory is not None, "Select the private project with --project.")
    root = project.project_root(directory)
    project.settings(root)
    parts = folder.split("/")
    check(parts[0] == "workspace" and len(parts) >= 5 and
          all(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", part) and not part.endswith(".")
              for part in parts), "Use a project-relative folder under workspace/.")
    path = "/".join(parts[-4:])
    match = FOLDER.fullmatch(path)
    check(match, "Expected evidence/cs/<id>/<login>-<n>.")
    target, login = match.groups()
    base = project.local(root, folder)
    check(base.is_dir() and {p.name for p in base.iterdir()} == LIMITS.keys(),
          "Expected exactly README.md, answer.txt and claim.json.")
    files = {}
    for name, limit in LIMITS.items():
        file = project.local(base, name)
        info = file.lstat()
        redirected = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        check(stat.S_ISREG(info.st_mode) and info.st_size <= limit and not redirected,
              "Expected a plain file within the CS size limit.")
        with file.open("rb") as stream:
            content = stream.read(limit + 1)
        check(len(content) == info.st_size and content.strip(), "Changed or empty CS file.")
        files[name] = digest(content)
        if name == "README.md":
            check(len(content.decode("utf-8").strip()) >= 200, "Explain method, tools and sources.")
        if name == "claim.json":
            claim = parse(content.decode("utf-8"))
            fields(claim, ("problem", "by", "value"), ("notes",))
            check(claim["problem"] == target and isinstance(claim["by"], str)
                  and claim["by"].lower() == login.lower(), "Claim does not match the CS folder.")
            value = claim["value"]
            check(type(value) in (int, float, str) and (type(value) is not float or isfinite(value))
                  and 1 <= len(str(value).strip()) <= 200 and str(value).isprintable(),
                  "Expected a number or short text claim.")
            notes = claim.get("notes", "")
            check(isinstance(notes, str) and len(notes) <= 5000, "Invalid claim notes.")
    return dict(target=target, path=path, files=files, artifactSha256=identity(path, target, files),
                status="identity-only", publicationAuthorized=False)
