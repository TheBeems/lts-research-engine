"""GitHub transport for one explicitly selected private archive. No LTS writes."""
import base64
import hashlib
import re
import subprocess
from urllib.parse import urlencode

from lts_research.config import ConfigError, check, parse
from lts_research.ledger import canonical
from lts_research.lts.network import github_cli

MAIN = "main"
HISTORY = "research-vault"
LEAN = re.compile(r"(?:proofs|reductions|statements)/[A-Za-z0-9_][A-Za-z0-9_.-]*\.lean")


def name(repo):
    check(isinstance(repo, str) and re.fullmatch(r"[a-zA-Z0-9-]+/lts-research-vault", repo),
          "Select OWNER/lts-research-vault.")
    return repo


def oid(value):
    check(isinstance(value, str) and re.fullmatch("[0-9a-f]{40}", value), "Invalid Git identifier.")
    return value


def blob_id(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


class OversizedBlob(ConfigError):
    """Only unlinked optional data may be skipped on a size limit."""


class ArchiveUnavailable(ConfigError):
    """The outcome of a private request is unknown."""


class Remote:
    def __init__(self, repo, identity=None):
        self.repo = name(repo)
        self.verify(identity)

    def verify(self, identity):
        info = self.api("")
        check(info["full_name"] == self.repo and info["private"] is True and info["visibility"] == "private"
              and info["default_branch"] == MAIN and type(info["id"]) is int,
              "Expected the selected private Vault with main as its default branch.")
        check(identity is None or identity == info["id"], "Archive identity changed.")
        self.identity = info["id"]

    def api(self, path, body=None, *, method=None):
        cmd = ["gh", "api", "--hostname", "github.com", "repos/" + self.repo + path]
        if method:
            cmd.extend(["--method", method])
        if body is not None:
            cmd.extend(["--input", "-"])
        try:
            p = github_cli(cmd,invoke=subprocess.run,operation="read" if body is None and method in (None,"GET") else "write", input=canonical(body) if body is not None else b"",
                               capture_output=True, timeout=30, check=True)
            return parse(p.stdout)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ArchiveUnavailable("Private GitHub request failed. Check access and reconcile before retry.") from exc

    def head(self, branch):
        ref = self.api("/git/ref/heads/" + branch)
        check(ref["ref"] == "refs/heads/" + branch, "Unexpected reference.")
        return oid(ref["object"]["sha"])

    def tree(self, commit, *, full=False):
        data = self.api("/git/trees/" + oid(commit) + "?recursive=1")
        check(data["truncated"] is False, "Partial Git tree. Snapshot unchanged.")
        if full:
            # Include executables, links and submodules in the comparison.
            entries = [f for f in data["tree"] if f["mode"] != "040000"]
            tree = {f["path"]: (f["mode"], oid(f["sha"])) for f in entries}
            check(len(tree) == len(entries), "Duplicate Git path.")
            return tree
        return {f["path"]: oid(f["sha"]) for f in data["tree"] if f["mode"] == "100644"}

    def blob(self, sha, limit=524288):
        item = self.api("/git/blobs/" + oid(sha))
        check(type(item["size"]) is int and item["size"] >= 0, "Invalid archive object size.")
        if item["size"] > limit:
            raise OversizedBlob("Unsupported archive object size.")
        check(item["encoding"] == "base64", "Unsupported archive object.")
        raw = base64.b64decode(item["content"].replace("\n", ""), validate=True)
        check(len(raw) == item["size"] and blob_id(raw) == sha, "Git blob mismatch.")
        return raw

    def create_commit(self, parent, title, files, *, previous=None):
        entries = [dict(path=k, mode="100644", type="blob", content=v.decode()) for k, v in files.items()]
        root = self.api("/git/commits/" + oid(parent))["tree"]["sha"]
        tree = self.api("/git/trees", dict(base_tree=oid(root), tree=entries))
        parents = [oid(previous), parent] if previous else [parent]
        commit = self.api("/git/commits", dict(tree=oid(tree["sha"]), parents=parents, message=title))
        return oid(commit["sha"])

    def proposal(self, base, parent, branch, title, files):
        """Reconcile deterministic branches, including a lost response after a POST."""
        ref = "refs/heads/" + branch
        matches = self.api("/git/matching-refs/heads/" + branch)
        check(not matches or len(matches) == 1 and matches[0]["ref"] == ref, "Ambiguous archive ref.")
        query = urlencode(dict(state="all", head=self.repo.split("/")[0] + ":" + branch, base=base))
        prs = self.api("/pulls?" + query)
        check(len(prs) <= 1, "Duplicate archive PRs.")
        if matches:
            sha = oid(matches[0]["object"]["sha"])
            tree = self.tree(sha)
            check(all(tree.get(k) == blob_id(v) for k, v in files.items()), "Conflicting archive proposal.")
            commit = self.api("/git/commits/" + sha)
            check(len(commit["parents"]) == 1, "Unexpected topic history.")
            before = self.tree(commit["parents"][0]["sha"])
            check(tree == {**before, **{k: blob_id(v) for k, v in files.items()}}, "Unrelated changes.")
        else:
            check(not prs and self.head(base) == parent, "Reconcile prior PR or changed archive first.")
            sha = self.create_commit(parent, title, files)
            self.api("/git/refs", dict(ref=ref, sha=sha))
        if prs:
            pr = prs[0]
        else:
            pr = self.api("/pulls", dict(head=branch, base=base, title=title,
                                         body="Private research archive. Review the exact files and scope. No public delivery."))
        check(pr["head"]["sha"] == sha and pr["head"]["repo"]["full_name"] == self.repo
              and pr["base"]["ref"] == base and pr["state"] == "open", "Reconcile archive PR.")
        return dict(status="proposed", pr=pr["number"], head=sha)
