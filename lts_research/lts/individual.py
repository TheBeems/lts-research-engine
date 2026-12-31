"""Fixed-destination transport for one reviewed file. No checkout or workflow dispatch."""
from base64 import b64encode
from http.client import HTTPException, HTTPSConnection
import re
import subprocess
from urllib.parse import urlencode

from lts_research.config import ConfigError, check, parse
from lts_research.ledger import canonical
from lts_research.lts.public_evidence import DESK, WIKI
from lts_research.lts.screen import sha
from lts_research.lts.verification import UPSTREAM
from lts_research.lts.network import github_cli, attempt as network_attempt, Deferred

# Audited workflow blobs have no create trigger. Their pushes are confined to main and feat/**.
# Check both the fork default branch and the complete workflow set inherited by the new ref.
AUDITED = {
    "2c5403ee6190efebb750ff2839173ad0249a4cb5",  # audit-solved.yml
    "632d2bc2a809da4143edc7181ed69274cb262092",  # backlog.yml
    "58206cac505c7023ce100767dc7d1c63bce3593f",  # backlog.yml
    "8391acf0b87d823b989927d280cbcf364bf8d225",  # batch-check.yml
    "4bf1b008fae6c928370e5a677203fea8ae05b49b",  # batch-check.yml
    "49eff67696e7fa22850f39e93de986a2a7f6c6ab",  # batch-pr.yml
    "d4277e34cb55c3a8e939dda72cbe2781cf1b9ef0",  # batch-pr.yml
    "7b86792069df495766a9f9aa0da82f3b704d5a2f",  # check-proof.yml
    "024a0d4c32a923d8599cb615bb96e283861cee23",  # checker-staging.yml
    "bb6ac8639b3cb4e82aae4b73dd07a780366b5659",  # close-rejected.yml
    "c0010ea87c43360ec57ded2162f0d4eb36fee03f",  # codeql-actions.yml
    "af8ac640c518393e34c064929907735f201113d5",  # codeql-javascript-typescript.yml
    "8d9d2e25d76d41d4701e920f5b281cb82e845474",  # codeql-python.yml
    "cbba7cd824e37a2f38326a41378ddb32f281d8db",  # deploy-cloudflare.yml
    "c3c7bbd7e07b151950d170ff6a73e16d8716c4ba",  # land-audit.yml
    "c46df7cbb0585c8f7bb0e6dfbb7e08589f25d7ca",  # leanfast-shadow-live.yml
    "00eb401414a9bcc3d664db78b55d2f0086d12771",  # physics-check.yml
    "8cb16e7d1b63aa85df80801684d193876acad948",  # physics-merge.yml
    "9ed025c66c9a33ea66e099d710e5541baa9bbcb0",  # proposals.yml
    "0f40dbe829ed7e2a85e1366d23f7392e20dec1a7",  # rented-lane.yml
    "a628111b315fedf2940dabe07f31cf9a1e8f8b3b",  # reopen-filed-early.yml
    "5cd7ddf1e5b6341cab1d0189acefad972c1200dc",  # site-gate.yml
    "c6ed26fc7174ba2acae9b02028f89215147da3b1",  # status-sync.yml
    "7aa6e7bd0929c5c21b46022cb5fae0bf363d2f2f",  # sweep-dead.yml
    "d45432bad3f3a2d1130454f0f6ec07b4bc4599b8",  # test.yml
    "f7dc6b5f2775731f461cbc0cad8d3bdce23649f4",  # test.yml
    "d8f0e3847293beda91cd7cea7bec1498cc7439cc",  # verdict.yml
    "c558d5992423f33a54a1654b1018f4dbe09212d9",  # warm-lean-cache.yml
    "4cb59d4a933dc2b1e16eb7b52a7dd68202675649",  # writer-database-preflight.yml
}


def github(endpoint, payload=None):
    command = ["gh", "api", "--hostname", "github.com", "--method", "GET" if payload is None else "POST",
               endpoint]
    if payload is not None:
        command.extend(["--input", "-"])
    try:
        result = github_cli(command,invoke=subprocess.run,operation="read" if payload is None else "write", input=None if payload is None else canonical(payload),
                                timeout=15, capture_output=True, check=True)
    except (OSError, subprocess.SubprocessError):
        raise ConfigError("GitHub request unconfirmed. Reconcile before retrying.") from None
    check(0 < len(result.stdout) <= 2_000_000, "Invalid GitHub response size.")
    return parse(result.stdout)


class DeskStop(ConfigError):
    """Definitive desk refusal or settlement, with no active lease."""


def request(host, endpoint, *, query=None, attempt=None):
    """No redirects. Lease credentials and attempt data stay out of process arguments and errors."""
    check((host == DESK and endpoint in ("next", "beat", "release") and attempt is None)
          or (host == WIKI and endpoint == "attempt" and attempt and not query), "Unexpected delivery operation.")
    conn = HTTPSConnection(host, timeout=15)
    try:
        headers = {"User-Agent": "lts-research-engine"}
        path = "/api/desk/" + endpoint + "?" + urlencode(query or {})
        if attempt:
            path = "/api/attempt"
            headers.update({"Content-Type": "application/json", "X-Attempt": attempt["id"],
                            "X-Agent": "codex", "X-Model": attempt["model"]})
        operation={"next":"claim","beat":"beat","release":"release","attempt":"attempt"}[endpoint]
        with network_attempt("desk" if host==DESK else "wiki",operation,15) as measured:
            conn.request("GET" if endpoint == "next" else "POST", path,
                         body=canonical(attempt) if attempt else None, headers=headers)
            reply = conn.getresponse()
            measured.http(reply)
            result=read_reply(reply,endpoint)
            if (endpoint=="next" and isinstance(result.get("lease"),str)
                    and re.fullmatch(r"[a-zA-Z0-9._-]{9,512}",result["lease"])
                    and not result["lease"].lower().startswith("offline-")
                    and result.get("degraded",False) is False
                    and not result.get("stop") and not result.get("STOP")
                    and isinstance(result.get("problem"),dict)
                    and (query or {}).get("problem") is not None
                    and result["problem"].get("id")==query["problem"]):
                measured.accepted_claim()
            return result
    except (DeskStop,Deferred):
        raise
    except (OSError, HTTPException, ValueError):
        raise ConfigError(f"{endpoint} not confirmed. Inspect delivery status.") from None
    finally:
        conn.close()


def read_reply(reply, endpoint):
    if endpoint == "next" and reply.status == 409:
        raise DeskStop("Desk refused the exact claim. Skip pending work.")
    if endpoint == "beat" and reply.status == 410:
        raise DeskStop("Desk STOP. Problem settled.")
    check(200 <= reply.status < 300, f"{endpoint} not confirmed (HTTP {reply.status}).")
    raw = reply.read(2_000_001)
    check(len(raw) <= 2_000_000, "Invalid delivery response size.")
    if endpoint == "release" and not raw:
        return {}
    result = parse(raw)
    check(isinstance(result, dict) and not result.get("error") and result.get("ok", True) is True,
          f"{endpoint} refused.")
    return result


class Fork:
    verify_main = None

    def __init__(self, revision):
        self.revision = sha(revision)
        self.owner = github("user")["login"]
        check(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}", self.owner)
              and self.owner.lower() != UPSTREAM.split("/")[0], "Expected an individual GitHub account.")
        self.repo = self.owner + "/open-math-agents"

    def read(self, repo, path):
        check(repo in (self.repo, UPSTREAM), "Unexpected repository.")
        return github("repos/" + repo + "/" + path)

    def verify(self):
        repo = github("repos/" + self.repo)
        check(repo["full_name"] == self.repo and repo["fork"] is True and repo["parent"]["full_name"] == UPSTREAM
              and repo["permissions"]["push"] is True and github("user")["login"] == self.owner,
              "Require the authenticated user's writable LTS fork.")
        if self.read(self.repo, "actions/permissions")["enabled"] is not False:
            for name, suffix in ((self.repo, ""), (UPSTREAM, "?ref=" + self.revision)):
                rows = self.read(name, "contents/.github/workflows" + suffix)
                check(isinstance(rows, list) and 0 < len(rows) < 1000 and
                      all(row["type"] == "file" and row["sha"] in AUDITED for row in rows),
                      "Unreviewed fork workflow. Inspect triggers before any push.")
        current = sha(self.read(UPSTREAM, "git/ref/heads/main")["object"]["sha"])
        if self.verify_main:
            self.verify_main(current)
        else:
            check(current == self.revision, "Refresh changed upstream main.")

    def stage(self, spec, raw, expected, before_write):
        def post(path, body):
            before_write()
            return github(f"repos/{self.repo}/git/{path}", body)

        self.verify()
        base = self.read(UPSTREAM, "git/commits/" + self.revision)
        blob = post("blobs", dict(encoding="base64", content=b64encode(raw).decode("ascii")))
        check(blob["sha"] == expected, "Unexpected fork blob.")
        entry = dict(path=spec["path"], mode="100644", type="blob", sha=expected)
        tree = post("trees", dict(base_tree=sha(base["tree"]["sha"]), tree=[entry]))
        action = "Formalize " if spec["path"].startswith("statements/") else "Prove "
        commit = post("commits", dict(message=action + spec["path"], tree=sha(tree["sha"]),
                                      parents=[self.revision]))
        spec["head"] = sha(commit["sha"])
        check(spec["branch"].startswith("lts-proof-") and "/" not in spec["branch"],
              "Unexpected workflow scope.")
        self.verify()
        ref = "refs/heads/" + spec["branch"]
        created = post("refs", dict(ref=ref, sha=spec["head"]))
        check(created["ref"] == ref and created["object"]["sha"] == spec["head"], "Fork ref unconfirmed.")
