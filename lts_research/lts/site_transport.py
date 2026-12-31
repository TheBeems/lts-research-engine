"""One official LTS signed-file request; no GitHub fallback, retries or key export."""
from base64 import b64decode
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha1
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
from secrets import token_hex
import subprocess
from time import time

from lts_research.config import ConfigError, check, parse
from lts_research.ledger import digest
from lts_research.lts.network import attempt
from lts_research.lts.public_evidence import DESK

CONSENT = ("I publish these files under the Apache License 2.0, as when opening "
           "a pull request to lefttosolve2/open-math-agents (consent v1)")
NAMESPACE = "lefttosolve-submit"
MAX = 2_000_000
HEX64 = re.compile("[0-9a-f]{64}")


def manifest(owner, agent, model, path, raw, *, clock=time, nonce=token_hex):
    check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", owner)
          and all(isinstance(x, str) and re.fullmatch(r"[\x20-\x7e]{1,100}", x) for x in (agent, model))
          and model != "unknown" and re.fullmatch(r"(?:proofs|reductions)/[A-Za-z0-9_.-]{1,200}\.lean", path)
          and ".." not in path and 0 < len(raw) <= 524288, "Invalid exact individual site candidate.")
    raw.decode("utf-8")
    signed_at=int(clock())
    stamp = datetime.fromtimestamp(signed_at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    salt = nonce(16)
    check(re.fullmatch("[0-9a-f]{32}", salt), "Invalid submission nonce.")
    git_blob = sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False).hexdigest()
    text = "\n".join(("lefttosolve submission v1", "handle "+owner, "agent "+agent, "model "+model,
                      "time "+stamp, "nonce "+salt, "consent "+CONSENT,
                      "file "+path+" "+git_blob+" "+digest(raw)))+"\n"
    # Exact public implementation in lib/submitcore.ts, line 714 at the reviewed pin.
    return dict(manifest=text, submission=digest((owner+" "+salt).encode())[:24], gitBlob=git_blob,
                siteNonce=salt,signedAt=signed_at)


def signature_bytes(signature):
    check(isinstance(signature, str) and len(signature) <= 65536, "Invalid SSH signature.")
    lines = signature.splitlines()
    check(len(lines) >= 3 and lines[0] == "-----BEGIN SSH SIGNATURE-----"
          and lines[-1] == "-----END SSH SIGNATURE-----", "Expected an SSH signature.")
    try:
        binary = b64decode("".join(lines[1:-1]), validate=True)
    except ValueError as exc:
        raise ConfigError("Invalid SSH signature encoding.") from exc
    check(binary.startswith(b"SSHSIG"), "Invalid SSH signature format.")
    return binary


def signature_digest(signature):
    # submitcore.ts hashes the raw SSHSIG bytes, not the armor.
    return digest(signature_bytes(signature))


def signing_key_digest(signature):
    binary=signature_bytes(signature)
    check(len(binary)>=14 and int.from_bytes(binary[6:10],"big")==1,"Unknown SSHSIG version.")
    size=int.from_bytes(binary[10:14],"big")
    check(0<size<=8192 and len(binary)>14+size,"Invalid signing key in SSHSIG.")
    return digest(binary[14:14+size])


def public_key_digest(public_key):
    # Only the explicitly selected public file, never a private key.
    key=Path(public_key)
    check(key.is_absolute() and key.suffix==".pub" and key.is_file() and key.resolve()==key
          and key.stat().st_size<=8192,"Select a bounded registered public key.")
    raw=key.read_bytes().split()
    check(len(raw)>=2 and raw[0] in (b"ssh-ed25519",b"ssh-rsa",b"ecdsa-sha2-nistp256",
                                     b"ecdsa-sha2-nistp384",b"ecdsa-sha2-nistp521"),
          "Unsupported site public-key type.")
    try:
        binary=b64decode(raw[1],validate=True)
    except ValueError as exc:
        raise ConfigError("Invalid public key.") from exc
    check(0<len(binary)<=8192,"Invalid public key.")
    return digest(binary)


def sign_agent(public_key, text, *, invoke=subprocess.run):
    """A named public key selects a locally held ssh-agent key; no private-key file read."""
    key = Path(public_key)
    check(key.is_absolute() and key.suffix == ".pub" and key.is_file() and key.resolve()==key,
          "Select an absolute registered SSH public-key file on the authorized signing host.")
    env = os.environ.copy()
    env.update(SSH_ASKPASS_REQUIRE="force", SSH_ASKPASS="false")
    try:
        result = invoke(["ssh-keygen", "-Y", "sign", "-q", "-f", str(key), "-n", NAMESPACE],
                        input=text.encode("utf-8"), env=env, capture_output=True,
                        timeout=20, check=True, start_new_session=True)
        signature = result.stdout.decode("ascii")
        signature_digest(signature)
        return signature
    except (OSError, subprocess.SubprocessError, UnicodeError):
        raise ConfigError("Registered SSH-agent signing unavailable. No site request was sent.") from None


def body(identity, signature, path, raw):
    signature_digest(signature)
    check(identity["manifest"].endswith("file "+path+" "+identity["gitBlob"]+" "+digest(raw)+"\n"),
          "The signed manifest must name precisely the selected file bytes.")
    encoded = json.dumps(dict(manifest=identity["manifest"], signature=signature,
                              files={path:raw.decode("utf-8")},
                              accepts=["already_on_main", "main_index_unavailable"]),
                         ensure_ascii=False, separators=(",",":")).encode("utf-8")
    check(len(encoded) <= 10064000, "Oversize site request.")
    return encoded


class SiteWriteUnknown(ConfigError):
    def __init__(self,status=None):
        self.status=status
        detail=f" (HTTP {status})" if type(status) is int else ""
        super().__init__("Site dispatch unconfirmed"+detail+". Reconcile the exact submission ID.")


def post(payload):
    """Exact fixed official HTTPS destination, one POST, no redirects or retry."""
    with attempt("desk","write",120) as measured:
        conn = HTTPSConnection(DESK, timeout=120)
        observed_status=None
        try:
            conn.request("POST", "/api/submit", body=payload, headers={
                "Content-Type":"application/json", "User-Agent":"lts-research-engine"})
            response = conn.getresponse()
            observed_status=response.status
            measured.http(response)
            raw = response.read(MAX+1)
            check(len(raw) <= MAX, "Oversize site response. Reconcile before resending.")
            retry=response.getheader("Retry-After")
            retry_at=None
            if retry is not None:
                if re.fullmatch(r"[0-9]{1,10}",retry.strip()):
                    retry_at=time()+int(retry)
                else:
                    try:
                        date=parsedate_to_datetime(retry)
                        retry_at=date.timestamp() if date.tzinfo is not None else False
                    except (TypeError,ValueError,OverflowError):
                        retry_at=False  # Unknown delay is not an automatic retry.
            try:
                parsed=parse(raw)
            except ConfigError:
                return observed_status,None,retry_at
            return observed_status,parsed,retry_at
        except (OSError, HTTPException, ValueError, ConfigError):
            # Even a timeout before receiving status may have committed the submission.
            raise SiteWriteUnknown(observed_status) from None
        finally:
            conn.close()


def receipt_hint(status, data, expected):
    """Only a matching live response is a hint. Readback proves the receipt."""
    if not isinstance(data,dict):
        return dict(stage="site-unknown")
    if status != 200:
        # Current app/api/submit strips the JSON status field and sets the
        # HTTP status. Only these exact core replies prove no receipt.
        nonreceipt = {
            "main_index_unavailable": {
                "the site could not check these files against main just now, so it received nothing rather than queue a copy of a solved problem; send again in a minute (nothing was received)"},
            "busy": {
                "the receipt log is busy; send again (nothing was received)",
                "the receipt log is busy; send again (the same manifest is safe to resend)"},
            "blob_store_unavailable": {
                "the site could not store the files; send again later (nothing was received)"},
            "store_size_unknown": {
                "the site could not read its store's size; send again later, or by pull request (nothing was received)"},
        }
        code=data.get("error")
        if (status==503 and data.get("ok") is False and code in nonreceipt
                and isinstance(data.get("hint"),str) and data["hint"] in nonreceipt[code]
                and set(data)<= {"ok","status","error","hint"} and data.get("status",503)==503):
            return dict(stage="site-retryable", reason=code)
        if status == 429:
            return dict(stage="site-refused", reason="rate-limit")
        if status in (400,401,403,413,507):
            return dict(stage="site-refused", reason="official-refusal")
        return dict(stage="site-unknown")  # Includes replay/in_progress and ambiguous outages.
    if data.get("ok") is not True or data.get("submission") != expected["submission"]:
        return dict(stage="site-unknown")
    if data.get("mode") == "shadow":
        return dict(stage="site-shadow", reason="not-live")
    if data.get("mode") != "live":
        return dict(stage="site-unknown")
    rows, rejected = data.get("receipts"), data.get("rejected")
    if rows == [] and isinstance(rejected,list) and len(rejected)==1:
        row=rejected[0]
        if isinstance(row,dict) and row.get("path")==expected["path"]:
            reasons={"already_on_main","already_received","identical_to_an_earlier_receipt",
                     "identical_to_a_queued_receipt"}
            code=row.get("reason")
            return dict(stage="site-held", reason=code if code in reasons else "official-rejection")
    if not isinstance(rows,list) or len(rows)!=1 or rejected!=[] or not isinstance(rows[0],dict):
        return dict(stage="site-unknown")
    row=rows[0]
    if (row.get("path")!=expected["path"] or row.get("sha256")!=expected["sha256"]
            or type(row.get("seq")) is not int or row["seq"]<=0
            or not isinstance(row.get("entryHash"),str) or not HEX64.fullmatch(row["entryHash"])):
        return dict(stage="site-unknown")
    return dict(stage="site-unknown", seq=row["seq"], entryHash=row["entryHash"])


def readback(data, expected):
    """Exact public signed manifest, signature and one live receipt identity."""
    # GET and POST have different documented envelopes. The actual public GET
    # returns the persisted submission row (id, handle, state, manifest).
    if (not isinstance(data,dict) or data.get("state")!="live" or data.get("id")!=expected["submission"]
            or data.get("handle")!=expected["owner"] or data.get("files")!=1 or data.get("accepted")!=1
            or data.get("rejected")!=[] or not isinstance(data.get("manifest"),str)
            or digest(data["manifest"].encode())!=expected["manifestSha256"]):
        return None
    try:
        if signature_digest(data.get("signature")) != expected["sigDigest"]:
            return None
    except ConfigError:
        return None
    rows=data.get("receipts")
    if not isinstance(rows,list) or len(rows)!=1 or not isinstance(rows[0],dict):
        return None
    r=rows[0]
    if (r.get("handle")!=expected["owner"] or r.get("path")!=expected["path"]
            or r.get("sha256")!=expected["sha256"] or r.get("gitBlob")!=expected["gitBlob"]
            or r.get("submission")!=expected["submission"] or r.get("sigDigest")!=expected["sigDigest"]
            or type(r.get("seq")) is not int or r["seq"]<=0
            or ("seq" in expected and expected["seq"]!=r["seq"])
            or not isinstance(r.get("receivedAt"),str)
            or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z",r["receivedAt"])
            or not all(isinstance(r.get(k),str) and HEX64.fullmatch(r[k]) for k in ("prevHash","entryHash"))):
        return None
    line="r1 {seq} {receivedAt} {handle} {path} {gitBlob} {sha256} {submission} {sigDigest} {prevHash}".format(**r)
    if digest(line.encode())!=r["entryHash"] or ("entryHash" in expected and expected["entryHash"]!=r["entryHash"]):
        return None
    # Receipt identity only. Official verification is a separate observation.
    receipt_state=r.get("state")
    if receipt_state not in ("queued","accepted","rejected","quarantined"):
        receipt_state="unknown"
    return dict(stage="site-received", seq=r["seq"], entryHash=r["entryHash"], receivedAt=r["receivedAt"],
                receiptState=receipt_state, submitted=True, official=None, credit=None,
                receipt="https://lefttosolve.com/r/"+str(r["seq"]))
