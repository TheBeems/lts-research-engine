"""Synthetic local read timings. Run with python -B -m tools.vault_scale."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import json

from lts_research.memory import backfill, dossier, shared
from lts_research.research import context
from lts_research.memory.archive_remote import blob_id
from lts_research.ledger import canonical


def run(size):
    cfg = dict(id=1, repo="example/lts-research-vault", autoPR=False)
    permissions = dict(storage="vault-read")
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        (root/"vault").mkdir()
        (root/".lts").mkdir()
        from lts_research import document
        (root/".lts/config.toml").write_bytes(document.encode(dict(document.defaults(), archive=cfg)))
        with closing(shared.cache(root, cfg, True)) as db, db:
            db.execute("CREATE TABLE refs(branch,sha)")
            db.execute("CREATE TABLE research(path,sha,data)")
            db.execute("CREATE TABLE supplements(path,sha,data)")
            db.execute("CREATE TABLE records(path,sha,data)")
            for i in range(size):
                target = "common" if i%2 else "fixture"+str(i)
                data = canonical(dict(id=str(i), target=target, method="induction", verification="unknown"))
                db.execute("INSERT INTO records VALUES(?,?,?)",
                           (f"problems/unclassified/{target}/research/undated-{i}.md", blob_id(data), data))
            dossier.build(db)
        backfill.run(root, cfg, True)
        results = {}
        for name, fn in (("search", dossier.find), ("context", context.brief)):
            for kind in ("unique", "common"):
                samples = []
                for i in range(21):
                    query = "fixture"+str(2*i) if kind == "unique" else "common"
                    start = perf_counter()
                    result = fn(root, permissions, query)
                    samples.append((perf_counter()-start)*1000)
                    if not (result.get("matches") or result.get("exact")):
                        raise RuntimeError("Missing result")
                results[name+"_"+kind] = dict(first=samples[0], warmP95=sorted(samples[1:])[18])
        return results


if __name__ == "__main__":
    for count in (10000, 50000):
        print(count, json.dumps(run(count)), flush=True)
