"""Opt-in, read-only exact-head math verifier. No log parsing or archive extraction."""
from io import BytesIO
import re
from zipfile import BadZipFile, ZipFile

from lts_research.config import ConfigError, check, parse
from lts_research.lts.github_backoff import gh
from lts_research.ledger import digest
from lts_research.lts.verification import UPSTREAM, backoff, positive

MAX = 2_000_000


def github(path, *, repository=UPSTREAM):
    raw = gh(("--method", "GET", f"repos/{repository}/{path}"))
    check(len(raw) <= MAX, "Oversize evidence response.")
    return raw


def unpack(raw, info, scope):
    check(len(raw) == info["size_in_bytes"] <= MAX and "sha256:"+digest(raw) == info["digest"],
          "Artifact digest or size mismatch.")
    try:
        with ZipFile(BytesIO(raw)) as z:
            check(sorted(z.namelist()) == ["pr.txt", "verdict.json"]
                  and all(f.file_size <= MAX and not f.flag_bits & 1 for f in z.infolist()),
                  "Unexpected verdict archive.")
            check(z.read("pr.txt").strip() == str(scope.pr).encode(), "Artifact PR mismatch.")
            row = parse(z.read("verdict.json"))
            check(isinstance(row, dict), "Expected file verdict.")
            # check-proof can fail before writing a path. Only a single-file
            # PR verified by poll and an exact negative envelope can supply it.
            if (row.get("verdict") in ("rejected", "fault") and set(row) == {"verdict", "reason"}
                    and isinstance(row["reason"], str) and row["reason"].strip()):
                references = re.findall(r"(?:proofs|statements|reductions)/[A-Za-z0-9_.-]+\.lean", row["reason"])
                if all(path == scope.path for path in references):
                    row["path"] = scope.path
            return [row]
    except (BadZipFile, RuntimeError, NotImplementedError) as exc:
        raise ConfigError("Unreadable verdict archive.") from exc


def authorize_read(permissions):
    access = permissions() if callable(permissions) else permissions
    route = access["roles"].get("lead", {}).get("operations", {}).get("verification.read", {})
    check(access["network"] is True and access["providers"].get("github-evidence") == "eligible"
          and route.get("primary") == "github-evidence", "Enable verification.read for the lead.")


def refresh_inventory(permissions, evidence, get=github):
    """Refresh only enumerated PRs. Never infer candidate coverage from search results."""
    def read(path):
        authorize_read(permissions)
        return parse(get(path))

    def main():
        check(read("git/ref/heads/main")["object"]["sha"] == evidence["revision"],
              "Upstream main changed. Refresh the target snapshot.")

    def identity(pr):
        check(pr["base"]["repo"]["full_name"] == UPSTREAM and pr["number"] == number,
              "Wrong repository or PR number.")
        return dict(number=number, baseSha=pr["base"]["sha"], head=pr["head"]["sha"], base=pr["base"]["ref"],
                    state="merged" if pr["merged"] else pr["state"], changed=pr["changed_files"])

    main()
    for row in evidence["pulls"]:
        number = row["number"]
        check(positive(number), "Invalid PR number.")
        url = f"pulls/{number}"
        before = identity(read(url))
        check(before["head"] == row["head"] and before["state"] == row["state"]
              and before["base"] == row["base"] and positive(before["changed"])
              and before["changed"] <= 3000, "PR changed or file coverage unavailable.")
        files = []
        for offset in range(0, before["changed"], 100):
            batch = read(f"{url}/files?per_page=100&page={offset//100+1}")
            check(isinstance(batch, list) and len(batch) == min(100, before["changed"]-offset),
                  "Incomplete PR page.")
            files.extend({k: f[k] for k in ("filename", "status", "previous_filename") if k in f}
                         for f in batch)
        check(before == identity(read(url)), "PR changed during refresh.")
        row.update(before, filesBase=before["baseSha"], filesHead=before["head"], files=files)
    main()


class Pull:
    def __init__(self, permissions, scope, get=github):
        self.permissions = permissions
        self.authorize()
        self.scope = scope
        self.get = get
        self.requests = self.unchanged = 0
        self.previous = None
        self.checked_base = None

    def authorize(self):
        authorize_read(self.permissions)

    def read(self, path, *, binary=False):
        self.authorize()
        self.requests += 1
        data = self.get(path)
        return data if binary else parse(data)

    def verify_head(self):
        s = self.scope
        pr = self.read(f"pulls/{s.pr}")
        check(pr["number"] == s.pr and pr["base"]["repo"]["full_name"] == UPSTREAM
              and pr["base"]["ref"] == "main" and pr["head"]["sha"] == s.head
              and pr["changed_files"] == 1, "Changed PR or unsupported file set.")
        base = pr["base"]["sha"]
        check(base and (self.checked_base is None or self.checked_base == base), "Base changed. Revalidate.")
        if self.checked_base is None:
            files = self.read(f"pulls/{s.pr}/files")
            check(len(files) == 1 and files[0]["filename"] == s.path
                  and files[0]["status"] in ("added", "modified", "renamed"), "Wrong upstream file.")
            self.blob = files[0].get("sha")
            self.checked_base = base
        return pr


class GitHub(Pull):
    """One explicit poll per call. Reuse immutable file metadata within a pinned session."""
    def __init__(self, permissions, scope, run, attempt, get=github):
        super().__init__(permissions, scope, get)
        check(positive(run) and positive(attempt), "Select a run and attempt.")
        self.run, self.attempt = run, attempt

    def run_info(self):
        r = self.read(f"actions/runs/{self.run}")
        check(r["repository"]["full_name"] == UPSTREAM and r["head_sha"] == self.scope.head
              and r["id"] == self.run and r["run_attempt"] == self.attempt
              and r["event"] == "pull_request" and r["workflow_id"] == 430825582
              and r["path"] == ".github/workflows/check-proof.yml"
              and r["display_title"] == f"check-proof #{self.scope.pr}", "Wrong upstream run or attempt.")
        return r

    def poll(self):
        self.verify_head()
        r = self.run_info()
        s = self.scope
        pointer = f"https://github.com/{UPSTREAM}/actions/runs/{self.run}/attempts/{self.attempt}"
        event = dict(scope=vars(s), kind="proof", source="official_ci", run=self.run, attempt=self.attempt,
                     status=r["status"], conclusion=r["conclusion"], files=[], evidence=pointer)
        if r["status"] == "completed" and r["conclusion"] in ("success", "failure"):
            response = self.read(f"actions/runs/{self.run}/artifacts?name=verdict")
            if response["total_count"]:
                check(response["total_count"] == len(response["artifacts"]) == 1, "Ambiguous artifacts.")
                info = response["artifacts"][0]
                linked = info["workflow_run"]
                check(info["name"] == "verdict" and positive(info["id"]) and not info["expired"]
                      and linked["id"] == self.run and linked["head_sha"] == s.head
                      and 0 < info["size_in_bytes"] <= MAX
                      and r["run_started_at"] <= info["created_at"] <= r["updated_at"],
                      "Stale or unavailable verdict artifact.")
                raw = self.read(f"actions/artifacts/{info['id']}/zip", binary=True)
                event["files"] = unpack(raw, info, s)
                event["evidence"] += f"#artifact-{info['id']}"
                event["artifactDigest"] = info["digest"]
            self.verify_head()
            check(self.run_info()["updated_at"] == r["updated_at"], "Run changed during read.")
        self.unchanged = self.unchanged + 1 if self.previous == event else 0
        self.previous = event
        return event, backoff(self.unchanged)
