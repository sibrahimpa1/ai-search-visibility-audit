"""One audit, end to end: crawl, findings, root causes, AI answer panel, fixes proved by re-crawl."""
import json
from pathlib import Path

from . import answers as A, checks, crawl as C, fixes as F
from .site import FakeWeb, ORIGIN

DRAFTS = json.loads((Path(__file__).parent / "recorded.json").read_text())


def run(web=None, origin=ORIGIN, drafts=None):
    web = web or FakeWeb()
    c = C.crawl(web, origin)
    findings = checks.run(c)
    cells = A.analyse(c, findings)
    fx = F.prove(web, F.propose(c, findings, drafts if drafts is not None else DRAFTS), c, findings)
    w2, c2, f2 = F.apply_all(web, fx, {x["id"] for x in fx}, c)
    return {"web": web, "crawl": c, "findings": findings, "causes": checks.group(findings), "cells": cells, "fixes": fx,
            "health": checks.health(findings), "visibility": A.visibility(cells),
            "after": {"findings": f2, "health": checks.health(f2), "llms_txt": c2.get("llms_txt") or F.llms_txt(c)}}


def expected_cells(cells, resolved_keys):
    """Which lost answers have every cause fixed. Answers are re-asked after the next crawl, not predicted."""
    out = []
    for c in cells:
        if c["status"] == "cited" or not c["causes"]:
            out.append(False)
            continue
        out.append(all((k["rule"], k["path"]) in resolved_keys for k in c["causes"] if k["rule"] != "missing_page")
                   and not any(k["rule"] == "missing_page" for k in c["causes"]))
    return out
