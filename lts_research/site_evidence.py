"""Explicit GET for a known LTS site receipt. No inference from PRs or shadow uploads."""
import re

from .config import check, parse
from .github_evidence import authorize_read
from .public_evidence import desk_get
from .verification import positive, valid_path


def inspect(access, submission, seq, path, sha256, *, get=desk_get):
    authorize_read(access)
    check(re.fullmatch("[A-Za-z0-9_-]{1,128}", submission) and positive(seq) and valid_path(path)
          and re.fullmatch("[a-f0-9]{64}", sha256), "Supply an exact public site receipt and file digest.")
    url = "/api/submissions/" + submission
    result = dict(provenance="lts-site", submission=submission, seq=seq, path=path, sha256=sha256,
                  evidence="https://lefttosolve.com"+url, verdict="unconfirmed", merge=None, credit=None, points=None)
    data = parse(get(url))
    if (not isinstance(data, dict) or data.get("mode") != "live" or data.get("ok") is not True
            or data.get("submission") != submission or not isinstance(data.get("receipts"), list)):
        return result
    matches = [r for r in data["receipts"] if isinstance(r, dict) and (r.get("seq") == seq or r.get("path") == path)]
    if len(matches) != 1:
        return result
    row = matches[0]
    if (not positive(row.get("seq")) or row["seq"] != seq or row.get("path") != path
            or row.get("sha256") != sha256 or any(row.get(k, path) != path for k in ("filename", "file"))):
        return result
    # Receipt, queue, deduplication, a main hint or landing alone never proves acceptance.
    verdict = row.get("verdict")
    if verdict in ("accepted", "rejected") and row.get("status") == "completed":
        result.update(verdict=verdict)
    elif row.get("status") in ("queued", "pending") and verdict is None:
        result.update(verdict="pending")
    return result
