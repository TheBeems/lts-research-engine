"""General review prompts, explicitly separate from the Collatz lab."""
import re

from lts_research.config import check
from lts_research.skills.theorem_cards import card, knowledge
from lts_research.skills.wst_sources import REPO

REVISION = "13a091b69ba54aaa2946d7d44f739b412a96578d"
SOURCE = "revisions/rev57/Witness_State_Theory_Rev57_Manuscript.zip"
PDF = "49d8e4c8b312ad02d8004df1a02eb3a4120b81eee3797d62b95dacdf077bd655"


def search(query, limit=4):
    check(isinstance(query, str) and 0 < len(query) <= 160 and 1 <= limit <= 10,
          "Provide a short principle query.")
    words = set(re.findall("[a-z0-9]+", query.casefold()))
    check(words, "Expected a principle or tag.")
    entries = []
    for row in knowledge("principles"):
        name = row.pop("id")
        fit = words.intersection(row.pop("tags") + name.split("-"))
        if fit:
            entries.append(dict(id=name, fit=sorted(fit), pages=row.pop("pages"),
                                kind=row.pop("kind"), **card(REPO, REVISION, SOURCE,
                                status="manuscript", blob="24d48cdff2473a3b1f77b6c585956725322fee50",
                                **row)))
    entries.sort(key=lambda item: (item["id"] != query.casefold(), -len(item["fit"]), item["id"]))
    return dict(pdfSha256=PDF, entries=entries[:limit], networkUsed=False, applied=False)
