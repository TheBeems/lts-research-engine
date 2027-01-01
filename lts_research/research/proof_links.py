"""Read only the explicitly selected, closed private round."""
import re

from lts_research.research import chat, proof_progress
from lts_research import project
from lts_research.config import check, fields, fingerprint, parse
from lts_research.research.proof_graph import bindings
from lts_research.research.proof_map import ident, sha


def resolve(root, state, request):
    fields(request, ("round", "number", "id", "binding", "work"))
    key, number, node = request["round"], request["number"], ident(request["id"])
    check(re.fullmatch("[0-9]{8}-[a-z0-9]{1,24}", key), "Invalid round.")
    record = parse(project.local(root, "vault/chat/"+key+".json").read_bytes())
    check(record["closed"] is True and type(number) is int and 1 <= number <= len(record["items"]),
          "Choose a completed assignment in a closed round.")
    item = record["items"][number-1]
    public = record.get("publicTargets", {}).get(str(number))
    if public:
        check(public == chat.public_binding(key, number, item), "Assignment changed.")
    chat.validate({k: v for k, v in item.items() if k not in ("end", "observed")},
                  public_target=item["target"] if public else None)
    check(item["stage"] != "skip" and all(item[k] == state["root"][k] for k in ("target", "revision")),
          "Assignment does not match this source.")
    check(sha(request["binding"]) == bindings(state).get(node), "Obligation changed.")
    check(sha(request["work"]) == fingerprint(item["report"]["work"]), "Attachment changed.")
    progress = item.get("observation", {}).get("proofProgress")
    return dict(**request, assignment=fingerprint(item), progress=progress)


def link(root, state, data):
    row = resolve(root, state, data)
    records = state.setdefault("links", {})
    key = row["round"]+"/"+str(row["number"])
    check(key not in records, "Assignment already linked.")
    records[key] = row


def summary(state):
    scopes = bindings(state)
    samples, stale = [], []
    for key, row in state.get("links", {}).items():
        if row["binding"] != scopes.get(row["id"]):
            stale.append(key)
            continue
        progress = row["progress"]
        samples.append(proof_progress.sample(round_id=row["round"], target=state["root"]["target"],
                                             revision=state["root"]["revision"], comparable=None,
                                             progress=progress, seconds=(progress or {}).get("researchSeconds")))
    return dict(observations=proof_progress.metrics(samples), stale=stale)
