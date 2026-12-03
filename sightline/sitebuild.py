"""Builds site/index.html: one self-contained page (inline CSS and JS, no CDN) from the same audit
the tests run. The page recalculates only what changes as fixes are approved and shipped; the
score it uses is web/score.js, kept equal to checks.health by tests/test_parity.py."""
import json
import re
from pathlib import Path

from . import answers as A, audit, checks, evals, review as R
from .crawl import SEARCH_BOTS
from .site import BRAND, COMPETITORS, DOMAIN, FACTS, ORIGIN

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


def tidy(x):
    if isinstance(x, float):
        return float(f"{x:.6g}")
    if isinstance(x, dict):
        return {k: tidy(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [tidy(v) for v in (sorted(x) if isinstance(x, set) else x)]
    return x


def payload():
    res = audit.run()
    pages = {}
    for path, r in res["crawl"]["pages"].items():
        keep = {k: r.get(k) for k in ("status", "final", "chain", "depth", "in_sitemap", "title", "desc", "robots", "canonical", "lang", "h1",
                                      "imgs", "hreflang", "scripts", "words", "page_bytes", "inlinks")}
        keep["jsonld"] = [{"raw": j[:1400], "problems": checks.schema_problems(j)} for j in r.get("jsonld", [])]
        keep["lead"] = (r.get("lead") or "")[:220]
        pages[path] = keep
    fixes = []
    for f in res["fixes"]:
        d = {k: v for k, v in f.items() if k != "apply"}
        d["payloads"] = [] if f["ticket"] else [{"method": m, "endpoint": e, "body": b} for m, e, b in R.payloads(f)]
        fixes.append(d)
    every = {k for f in res["fixes"] for k in f["resolves"]}
    return {
        "brand": BRAND, "domain": DOMAIN, "origin": ORIGIN, "competitors": COMPETITORS, "facts": FACTS, "crawled": "2026-12-03",
        "pages": pages, "robots": res["crawl"]["robots"], "sitemap": res["crawl"]["sitemap"], "bots": SEARCH_BOTS,
        "findings": res["findings"], "causes": res["causes"], "rules": {k: {"severity": v[0], "title": v[1], "why": v[2]} for k, v in checks.RULES.items()},
        "questions": A.QUESTIONS, "engines": {k: {"name": v[0], "bot": v[1]} for k, v in A.ENGINES.items()}, "cells": res["cells"],
        "expected_all": audit.expected_cells(res["cells"], every), "fixes": fixes, "people": R.PEOPLE,
        "health": res["health"], "visibility": res["visibility"], "after": {"health": res["after"]["health"], "llms_txt": res["after"]["llms_txt"]},
        "evals": evals.run(),
    }


def build(out=ROOT / "site" / "index.html"):
    html = (WEB / "index.html").read_text()
    data = json.dumps(tidy(payload()), separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    for key, val in (("/*CSS*/", (WEB / "style.css").read_text()), ("/*DATA*/", "window.SIGHT = " + data + ";"),
                     ("/*SCORE*/", (WEB / "score.js").read_text()), ("/*APP*/", (WEB / "app.js").read_text())):
        html = html.replace(key, val)
    assert not re.search(r"<script[^>]+src=|<link[^>]+href=\"http", html), "the demo page must be self-contained"
    Path(out).parent.mkdir(exist_ok=True)
    Path(out).write_text(html)
    return str(Path(out).relative_to(ROOT))
