"""Explicit GET for a known LTS site receipt. No inference from PRs or shadow uploads."""
import re

from lts_research.config import check, parse
from lts_research.lts.github_evidence import authorize_read
from lts_research.lts.public_evidence import desk_get
from lts_research.lts.verification import positive, valid_path


def inspect(access, submission, seq, path, sha256, *, get=desk_get):
    authorize_read(access)
    check(re.fullmatch("[A-Za-z0-9_-]{1,128}", submission) and positive(seq) and valid_path(path)
          and re.fullmatch("[a-f0-9]{64}", sha256), "Supply an exact public site receipt and file digest.")
    url = "/api/submissions/" + submission
    result = dict(provenance="lts-site", submission=submission, seq=seq, path=path, sha256=sha256,
                  evidence="https://lefttosolve.com"+url, verdict="unconfirmed", merge=None, credit=None, points=None)
    data = parse(get(url))
    if not isinstance(data, dict) or not isinstance(data.get("receipts"),list):
        return result
    persisted = (data.get("state")=="live" and data.get("id")==submission
                 and isinstance(data.get("handle"),str))
    legacy = data.get("mode")=="live" and data.get("ok") is True and data.get("submission")==submission
    if not persisted and not legacy:
        return result
    matches = [r for r in data["receipts"] if isinstance(r, dict) and (r.get("seq") == seq or r.get("path") == path)]
    if len(matches) != 1:
        return result
    row = matches[0]
    if (not positive(row.get("seq")) or row["seq"] != seq or row.get("path") != path
            or row.get("sha256") != sha256 or any(row.get(k, path) != path for k in ("filename", "file"))):
        return result
    if persisted:
        # The current GET endpoint is a stored submission, not POST's receipt response.
        # Verify the actual receipt chain identity and report its queue state separately.
        from lts_research.ledger import digest
        keys=("seq","receivedAt","handle","path","gitBlob","sha256","submission","sigDigest","prevHash")
        if (not all(k in row for k in keys) or row.get("handle")!=data["handle"]
                or row.get("submission")!=submission
                or not all(isinstance(row.get(k),str) and re.fullmatch("[a-f0-9]{64}",row[k])
                           for k in ("sigDigest","prevHash","entryHash"))
                or not isinstance(row.get("gitBlob"),str) or not re.fullmatch("[a-f0-9]{40}",row["gitBlob"])
                or not isinstance(row.get("receivedAt"),str)
                or digest(("r1 "+" ".join(str(row[k]) for k in keys)).encode())!=row["entryHash"]):
            return result
        state=row.get("state")
        if state in ("queued","accepted","rejected","quarantined"):
            result.update(receiptState=state,entryHash=row["entryHash"])
            if state=="queued":
                result["verdict"]="pending"
        # An acceptance can be provisional; do not promote this to an official
        # completed verdict or award merely from queue/mirror state.
        return result
    # Receipt, queue, deduplication, a main hint or landing alone never proves acceptance.
    verdict = row.get("verdict")
    if verdict in ("accepted", "rejected") and row.get("status") == "completed":
        result.update(verdict=verdict)
    elif row.get("status") in ("queued", "pending") and verdict is None:
        result.update(verdict="pending")
    return result
