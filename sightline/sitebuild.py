"""Builds site/index.html: one self-contained page (inline CSS, JS and font, no CDN) from ten weeks run on
the real service (story.py). From there the page carries on by itself with web/engine.js, which
tests/test_parity.py keeps equal to the Python rules."""
import base64
import hashlib
import json
import re
from datetime import date
from pathlib import Path

from . import answers as A, checks, crawl as C, evals, facts as R, panel as P, plan as PL, review as RV, sources as SRC
from .crawl import SEARCH_BOTS
from .site import BRAND, DOMAIN, ORIGIN
from .story import story

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


def tidy(x):
    if isinstance(x, float):
        return int(round(x)) if abs(x) >= 1e6 else float(f"{x:.6g}")  # timestamps stay whole seconds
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
            "rate": P.BASE, "ticket_days": PL.TICKET_DAYS, "book": book, "asks": svc.s.setting("demand"), "mix": PL.MIX, "facts": svc.facts(),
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


SHORT = {"q1": "Best for agencies", "q2": "What it costs", "q3": "Against Ledgerly", "q4": "Late payment reminders", "q5": "Free template", "q6": "Xero",
         "q7": "Expenses with receipts", "q8": "SOC 2"}


def ops(svc):
    """Jobs, access, audit and logs, for the Settings view."""
    from .platform import logs
    from .service import USERS, fmt
    errors = {}
    for line in logs.RECENT:
        if line.get("msg") == "job failed" and line.get("job") not in errors:
            errors[line["job"]] = line.get("error")
    jobs = [{"id": j["id"], "kind": j["kind"], "what": j["payload"].get("fix") or j["payload"].get("engine") or j["payload"].get("reason") or "", "attempts": j["attempts"],
             "status": j["status"], "error": errors.get(j["id"]), "at": fmt(j["created_at"])} for j in svc.jobs.list(limit=500)]
    rows = [{"at": fmt(e["at"]), "actor": e["actor"], "action": e["action"], "target": e["target"], "detail": e["detail"].get("why") or e["detail"].get("error") or "",
             "hash": e["hash"][:10]} for e in svc.audit.entries(limit=500)]
    return {"users": USERS, "jobs": jobs, "roles": svc.roles.matrix(), "integrations": svc.integrations(), "audit": rows, "verify": svc.audit.verify(),
            "settings": {k: svc.s.setting(k) for k in ("crawl_weekday", "crawl_hour", "poll_hour", "runs", "verify_after_min", "alert_channel")}}


def gaps(svc, today):
    """For every question and every outside page cited for it: what that page offers and what ours does."""
    web, out = svc.web, {}
    for q in A.QUESTIONS:
        body = SRC.target_body(web, q["target"])
        ours = SRC.profile(body, q["text"], today) if body else None
        urls = {u for x in P.BOOK[q["id"]]["entries"] for u in x["citations"] if u in svc.outside}
        out[q["id"]] = {"page": q["target"] if body else None, "ours": SRC.marks(ours) if ours else None,
                        "theirs": {u: SRC.marks(SRC.profile(svc.outside[u], q["text"], today)) for u in sorted(urls)}}
    return out


def payload():
    from .platform import logs
    from .service import iso
    logs.setup()
    logs.RECENT.clear()
    svc = story()
    base, now = svc.base, svc.s.clock()
    pages, crawl = {}, C.crawl(svc._site(), ORIGIN)  # the site as it is now; findings go back to the first crawl
    for path, r in crawl["pages"].items():
        keep = {k: r.get(k) for k in ("status", "final", "chain", "depth", "in_sitemap", "title", "desc", "robots", "canonical", "h1",
                                      "imgs", "hreflang", "scripts", "words", "page_bytes", "inlinks")}
        keep["jsonld"] = [{"raw": j[:1400], "problems": checks.schema_problems(j)} for j in r.get("jsonld", [])]
        keep["lead"] = (r.get("lead") or "")[:220]
        pages[path] = keep
    fixes = []
    for f in base["fixes"]:
        d = {k: v for k, v in f.items() if k != "apply"}
        d.update(payloads=[] if f["ticket"] else [{"method": m, "endpoint": e, "body": b} for m, e, b in RV.payloads(f)], clears=PL.clears(f), hours=PL.hours(f))
        fixes.append(d)
    state = {fid: dict(st) for fid, st in svc.board.state.items()}
    for sh in svc.s.list("shipped"):
        state[sh["id"]].update(at=sh["at"].split(" ", 1)[1].rsplit(" ", 1)[0], ts=sh["ts"], by=sh["by"], verified=sh["verified_by"], held=sh["_status"])
    crawls = [{"id": c["id"], "at": c["at"], "reason": c["reason"], "health": c["health"], "pages": c["pages"],
               "new": [f"{f['rule']}:{f['path']}" for f in c["new"]], "gone": c["gone"]} for c in sorted(svc.s.list("crawl"), key=lambda c: -c["ts"])]
    evidence = {f"{f['rule']}:{f['path']}": f["evidence"] for f in checks.run(crawl)}
    data = {
        "brand": BRAND, "domain": DOMAIN, "origin": ORIGIN, "now": now, "since": "2026-11-02", "runs": svc.s.setting("runs"),
        "pages": pages, "robots": crawl["robots"], "sitemap": crawl["sitemap"], "bots": SEARCH_BOTS, "findings": [dict(f, evidence=evidence.get(f"{f['rule']}:{f['path']}", f["evidence"])) for f in base["findings"]],
        "rules": {k: {"severity": v[0], "title": v[1], "why": v[2]} for k, v in checks.RULES.items()},
        "questions": [dict(q, short=SHORT[q["id"]]) for q in A.QUESTIONS], "engines": {k: {"name": v[0], "bot": v[1]} for k, v in A.ENGINES.items()},
        "causes": {key((c["q"], c["engine"])): c["causes"] for c in base["cells"]}, "stale": sorted(A.stale_pages(base["findings"]) - {"/old-pricing"}),
        "fixes": fixes, "state": state, "people": dict(RV.PEOPLE, iris={"name": "Iris Novak", "role": "admin", "title": "Admin"}),
        "health": base["health"], "llms_txt": base["after"]["llms_txt"], "panel": engine_data(svc), "weeks": week_rows(svc), "site": site_rows(svc), "crawls": crawls,
        "experiments": [dict({k: x[k] for k in ("id", "fixes", "keys", "by", "started", "at", "ended", "decide", "detectable")}, at=x["at"].split(" ", 1)[1].rsplit(" ", 1)[0],
                             treated=[key(c) for c in x["treated"]]) for x in svc.s.list("experiment")],
        "alerts": [{"rule": a["finding"]["rule"], "path": a["finding"]["path"], "raised": a["raised_at"], "ts": svc.s.get("crawl", a["crawl"])["ts"], "resolved": a.get("resolved_at"), "change": a["change"],
                    "at_risk": len(a["at_risk"])} for a in svc.s.list("alert")],
        "registry": R.REGISTRY, "statements": R.statements(crawl, svc.outside), "sources": {u: SRC.kind(u) for u in svc.outside},
        "features": SRC.FEATURES, "gaps": gaps(svc, date.fromisoformat(iso(now))), "evals": evals.run(), "ops": ops(svc),
    }
    data = tidy(data)
    data["build"] = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:12]
    return data


def embed(data):
    """JSON that is safe inside a script element, whatever text it carries."""
    out = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    return out.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


SCRIPTS = ("score.js", "engine.js", "state.js", "app.js")


def build(out=ROOT / "site" / "index.html"):
    page = (WEB / "index.html").read_text()
    scripts = ["window.SIGHT = " + embed(payload()) + ";"] + [(WEB / f).read_text() for f in SCRIPTS]
    # only these scripts may run, whatever text ends up on the page
    allowed = " ".join("'sha256-" + base64.b64encode(hashlib.sha256(x.encode()).digest()).decode() + "'" for x in scripts)
    policy = f"default-src 'none'; script-src {allowed}; style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'"
    font = base64.b64encode((WEB / "fonts" / "figtree.woff2").read_bytes()).decode()
    face = f'@font-face{{font-family:"Figtree";src:url(data:font/woff2;base64,{font}) format("woff2");font-weight:300 900}}'
    for k, val in (("/*FONT*/", face), ("/*CSS*/", (WEB / "style.css").read_text()), ("%POLICY%", policy), ("<!--SCRIPTS-->", "\n".join(f"<script>{x}</script>" for x in scripts))):
        page = page.replace(k, val, 1)
    assert not re.search(r"<script[^>]+src=|<link[^>]+href=\"http", page), "the demo page must be self-contained"
    Path(out).parent.mkdir(exist_ok=True)
    Path(out).write_text(page)
    return str(Path(out).relative_to(ROOT)) if ROOT in Path(out).parents else str(out)
