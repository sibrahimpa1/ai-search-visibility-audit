"""Builds site/index.html: one self-contained page (inline CSS and JS, no CDN) from the same audit
the tests run. The page recalculates only what changes as fixes are approved and shipped; the
score it uses is web/score.js, kept equal to checks.health by tests/test_parity.py."""
import json
import re
from pathlib import Path

from . import answers as A, audit, checks, evals, facts as R, panel as P, plan as PL, review as RV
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


def key(c):
    return "|".join(c)


def engine_data(svc):
    """What web/engine.js needs to go on from here: the cells, their causes and the demo assistants."""
    book = {}
    for q, b in P.BOOK.items():
        book[q] = {"won": b["won"], "lost": b["lost"], "none": b["none"], "entries": [
            dict({k: x[k] for k in ("text", "citations", "claims")}, says=[[f, v] for f, v, _ in R.read(x["text"])],
                 **{k: v for k, v in A.judge(x["text"], x["citations"], set()).items() if k in ("ours", "mentioned", "competitors")}) for x in b["entries"]]}
    return {"cells": [key(c) for c in P.CELLS], "engines": list(A.ENGINES), "target": P.TARGET, "bases": {key(c): svc.bases[c] for c in P.CELLS},
            "base_keys": sorted(svc.base_keys), "high": sorted(r for r, v in checks.RULES.items() if v[0] == "high"), "lag": P.LAG, "wobble": P.WOBBLE,
            "rate": P.BASE, "book": book, "asks": {q["id"]: q["asks"] for q in A.QUESTIONS}, "mix": PL.MIX, "facts": svc.facts(),
            "weight": {r: checks.SEV_WEIGHT[v[0]] for r, v in checks.RULES.items()}}


def week_rows(svc):
    """Every week's answers as counts per catalogue entry."""
    out = {}
    for r in svc.s.list("poll", status="done", limit=5000):
        w = out.setdefault(r["iso"], {"iso": r["iso"], "ts": 0, "cells": {}, "runs": {}})
        w["ts"] = max(w["ts"], r["ts"])
        for c in r["cells"]:
            entries = [x["text"] for x in P.BOOK[c["q"]]["entries"]]
            w["cells"][f"{c['q']}|{c['engine']}"] = [c["counts"]["cited"], c["n"]]
            w["runs"][f"{c['q']}|{c['engine']}"] = [[entries.index(a["text"]), a["n"]] for a in c["answers"]]
    return [out[k] for k in sorted(out)]


def site_rows(svc):
    return [{"ts": t, "keys": sorted(k)} for t, k in svc.site_log()]


def svc_payload():
    """The month run on the service (sightline/service.py demo_run), for the Monitoring and Admin pages."""
    from .platform import logs
    from .service import ENGINE_ADAPTER, USERS as SUSERS, demo_run, fmt
    logs.RECENT.clear()
    svc = demo_run()
    jobs = sorted(svc.jobs.list(limit=500), key=lambda j: j["id"])
    errs = {}
    for l in logs.RECENT:
        if l.get("msg") == "job failed" and l.get("job") not in errs:
            errs[l["job"]] = l.get("error")
    kinds = {}
    for j in jobs:
        k = kinds.setdefault(j["kind"], {"kind": j["kind"], "done": 0, "retried": 0})
        k["done"] += j["status"] == "done"
        k["retried"] += j["attempts"] > 1
    notable = [{"id": j["id"], "kind": j["kind"], "what": j["payload"].get("fix") or j["payload"].get("engine"), "attempts": j["attempts"],
                "status": j["status"], "error": errs[j["id"]], "at": fmt(j["created_at"])} for j in jobs if j["id"] in errs]
    polls = [{"engine": r["engine"], "week": r["week"], "at": r["at"], "cited": r["cited"], "changed": r["changed"]} for r in svc.s.list("poll")]
    crawls = [{k: v for k, v in c.items() if k not in ("fingerprints", "ts")} for c in svc.s.list("crawl")]
    for c in crawls:
        c["new"] = [{"rule": f["rule"], "path": f["path"], "severity": f["severity"], "evidence": f["evidence"]} for f in c["new"]]
    shipped = [dict({k: v for k, v in x.items() if k not in ("ts", "_status", "_version")}, status=x["_status"]) for x in sorted(svc.s.list("shipped"), key=lambda x: (x["ts"], x["id"]))]
    audit_rows = [{"at": fmt(e["at"]), "actor": e["actor"], "action": e["action"], "target": e.get("target"), "detail": e.get("detail"), "hash": e["hash"][:10]}
                  for e in svc.audit.entries(limit=500)]
    return {"users": SUSERS, "share": svc.share(), "polls": polls, "crawls": crawls, "alerts": [dict({k: v for k, v in a.items() if not k.startswith("_")}, status=a["_status"]) for a in svc.s.list("alert")], "shipped": shipped,
            "versions": [{"at": fmt(t), "why": w} for t, _, w in svc.site_versions[1:]], "tickets": {f["id"]: svc.board.state[f["id"]]["assignee"]
                                                                                                for f in svc.base["fixes"] if f["ticket"]},
            "engine_names": ENGINE_ADAPTER, "counts": svc.jobs.counts(), "kinds": list(kinds.values()), "notable": notable,
            "roles": svc.roles.matrix(), "integrations": svc.integrations(), "audit": audit_rows, "verify": svc.audit.verify(),
            "settings": {k: svc.s.setting(k) for k in ("crawl_weekday", "crawl_hour", "poll_hour", "verify_after_min", "alert_channel")},
            "logs": [{k: v for k, v in l.items() if k != "ts"} for l in list(logs.RECENT)]}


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
        d["payloads"] = [] if f["ticket"] else [{"method": m, "endpoint": e, "body": b} for m, e, b in RV.payloads(f)]
        fixes.append(d)
    every = {k for f in res["fixes"] for k in f["resolves"]}
    return {
        "brand": BRAND, "domain": DOMAIN, "origin": ORIGIN, "competitors": COMPETITORS, "facts": FACTS, "crawled": "2026-12-03",
        "pages": pages, "robots": res["crawl"]["robots"], "sitemap": res["crawl"]["sitemap"], "bots": SEARCH_BOTS,
        "findings": res["findings"], "causes": res["causes"], "rules": {k: {"severity": v[0], "title": v[1], "why": v[2]} for k, v in checks.RULES.items()},
        "questions": A.QUESTIONS, "engines": {k: {"name": v[0], "bot": v[1]} for k, v in A.ENGINES.items()}, "cells": res["cells"],
        "expected_all": audit.expected_cells(res["cells"], every), "fixes": fixes, "people": RV.PEOPLE,
        "health": res["health"], "visibility": res["visibility"], "after": {"health": res["after"]["health"], "llms_txt": res["after"]["llms_txt"]},
        "evals": evals.run(), "svc": svc_payload(),
    }


def embed(data):
    """JSON that is safe inside a script element, whatever text it carries."""
    out = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    return out.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def build(out=ROOT / "site" / "index.html"):
    html = (WEB / "index.html").read_text()
    data = embed(tidy(payload()))
    for key, val in (("/*CSS*/", (WEB / "style.css").read_text()), ("/*DATA*/", "window.SIGHT = " + data + ";"),
                     ("/*SCORE*/", (WEB / "score.js").read_text()), ("/*APP*/", (WEB / "app.js").read_text())):
        html = html.replace(key, val)
    assert not re.search(r"<script[^>]+src=|<link[^>]+href=\"http", html), "the demo page must be self-contained"
    Path(out).parent.mkdir(exist_ok=True)
    Path(out).write_text(html)
    return str(Path(out).relative_to(ROOT))
