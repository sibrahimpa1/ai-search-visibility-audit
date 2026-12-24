"""The service around the audit: weekly crawls, AI answer tracking, approvals that ship to
WordPress, verification by re-crawl and drift alerts, as background jobs with roles and a
hash-chained audit log.

- Every week a job crawls the site and runs the checks. Findings are compared with the last crawl
  by fingerprint (rule and page): what is new, what is gone. A new high-severity finding on a page
  that a buyer question depends on (a noindex, a robots block, a redirect) raises an alert the same
  morning, before assistants re-read the page.
- Every week a job per assistant asks each buyer question many times. Code reads every answer: is
  the site cited, are the facts right, and which findings explain a lost answer. A job that fails
  part way continues from the last question it finished.
- Experiments ship one change and hold the answers it can reach against the ones it cannot. While
  one runs, no other change to the pages it measures can ship.
- The fact registry says what is true. A new value needs a second person before it counts.
- Fixes ship only after the approvals they need, each through its own job with idempotency keys,
  so a WordPress timeout retries without writing twice. An hour later a re-crawl checks that every
  finding the fix was meant to clear is gone; if one is not, the fix is marked as not holding.
"""
from __future__ import annotations

import calendar
import csv
import io
import logging
import re
import threading
import time

from datetime import date

from . import answers as A, audit as audit_mod, checks, crawl as C, experiments as X, facts as R, fixes as F, forecast as FC, panel as P, plan as PL, sources as SRC
from .platform.adapters import Mock
from .platform.audit import Audit
from .platform.auth import Forbidden, Roles
from .platform.jobs import Jobs, Permanent
from .platform.store import Store
from .review import Board
from .site import ORIGIN, FakeWeb

log = logging.getLogger("sightline")

USERS = {"maya": {"name": "Maya Chen", "role": "SEO lead"}, "owen": {"name": "Owen Park", "role": "Web lead"},
         "dana": {"name": "Dana Ruiz", "role": "Client"}, "iris": {"name": "Iris Novak", "role": "Admin"}}
PERMISSIONS = {
    "crawl.run": ["SEO lead", "Web lead", "Admin"], "fix.approve": ["SEO lead", "Web lead"], "fix.ship": ["SEO lead", "Web lead"],
    "ticket.assign": ["SEO lead"], "errors.manage": ["Admin"], "settings.edit": ["Admin"],
    "read": ["SEO lead", "Web lead", "Client", "Admin"], "ops.read": ["SEO lead", "Web lead", "Admin"],
    "experiment.run": ["SEO lead", "Web lead"], "fact.change": ["SEO lead", "Client"], "correction.send": ["SEO lead"],
}
DEFAULT_SETTINGS = {"crawl_weekday": "Mon", "crawl_hour": 6, "poll_hour": 12, "verify_after_min": 60, "runs": P.RUNS, "demand": {q["id"]: q["asks"] for q in A.QUESTIONS},
                    "alert_channel": "#seo-alerts", "alert_rules": ["noindex", "blocked_ai_crawler", "redirect_chain", "broken_link", "js_only"]}
ENGINE_ADAPTER = {"chatgpt": "ChatGPT search", "perplexity": "Perplexity", "google_aio": "Google AI Overviews", "claude": "Claude"}
ENV = {"Site crawler": ["SITE_ORIGIN"], "WordPress": ["WP_BASE_URL", "WP_USER", "WP_APP_PASSWORD"],
       "ChatGPT search": ["OPENAI_API_KEY"], "Perplexity": ["PERPLEXITY_API_KEY"],
       "Google AI Overviews": ["SERPAPI_KEY"], "Claude": ["ANTHROPIC_API_KEY"], "Slack": ["SLACK_WEBHOOK_URL"]}


def fmt(ts):
    t = time.gmtime(ts)
    return f"{time.strftime('%a', t)} {t.tm_mday} {time.strftime('%b', t)} {t.tm_hour:02d}:{t.tm_min:02d}"


def day(ts):
    t = time.gmtime(ts)
    return f"{t.tm_mday} {time.strftime('%b', t)}"


def iso(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _slot(ts, weekday, hour):
    """The first moment at or after ts that falls on this weekday and hour."""
    t = int(ts // 86400) * 86400 + hour * 3600
    while t < ts or WEEKDAYS[time.gmtime(t).tm_wday] != weekday:
        t += 86400
    return float(t)


def csv_safe(x):
    """Answers are written by other people's models. A cell that a spreadsheet would run as a formula is quoted."""
    return "'" + x if isinstance(x, str) and x.lstrip()[:1] in tuple("=+-@") or isinstance(x, str) and x[:1] in ("\t", "\r", "\n") else x


def _whole(lo, hi):
    def check(v):
        if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
            raise ValueError(f"must be a whole number from {lo} to {hi}")
    return check


def _one_of(allowed):
    def check(v):
        if v not in allowed:
            raise ValueError("must be one of " + ", ".join(allowed))
    return check


def _channel(v):
    if not isinstance(v, str) or not re.fullmatch(r"#[a-z0-9_-]{1,79}", v):
        raise ValueError("must be a channel name such as #seo-alerts")


def _rules(v):
    if not isinstance(v, list) or not v or not all(isinstance(r, str) and r in checks.RULES for r in v):
        raise ValueError("must be a list of known rules")


def _demand(v):
    """How often buyers ask each question in a month. The planner weighs fixes by it."""
    if not isinstance(v, dict) or set(v) != {q["id"] for q in A.QUESTIONS}:
        raise ValueError("needs a number for every question")
    if any(isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 1000000 for n in v.values()):
        raise ValueError("must be whole numbers from 0 to 1000000")


VALID = {"demand": _demand, "crawl_weekday": _one_of(WEEKDAYS), "crawl_hour": _whole(0, 23), "poll_hour": _whole(0, 23),
         "verify_after_min": _whole(5, 1440), "runs": _whole(5, 50), "alert_channel": _channel, "alert_rules": _rules}


def fp(f):
    return f"{f['rule']}:{f['path']}"


class WordPressOut:
    """Board ships through this: every REST call goes through the WordPress adapter first, so a
    timeout fails the job before anything is recorded. Each call that went through is stored, so a
    retry skips it, also after a restart in the middle of a fix."""

    def __init__(self, adapter, inner, store):
        self.adapter, self.inner, self.s = adapter, inner, store

    @property
    def calls(self):
        return self.inner.calls

    def send(self, method, endpoint, body, key):
        if key in self.inner.keys or self.s.get("wp_call", key):
            return {"status": "duplicate", "key": key}
        self.adapter.call("request", method=method, endpoint=endpoint, key=key)
        self.s.put("wp_call", key, {"method": method, "endpoint": endpoint})
        return self.inner.send(method, endpoint, body, key)


class Service:
    def __init__(self, web=None, store=None, adapters=None, base=None):
        self.s = store or Store()
        self.audit = Audit(self.s)
        self.jobs = Jobs(self.s, self.audit, base_delay=300)
        self.mutex = threading.RLock()  # guards the review board and the site copy, shared by the API and the worker
        self.roles = Roles(USERS, PERMISSIONS)
        self.web = web or FakeWeb()
        self.base = base or audit_mod.run(self.web.copy())
        self.board = Board(self.web, self.base["fixes"])
        self.fixes = {f["id"]: f for f in self.base["fixes"]}
        self.adapters = adapters or {k: Mock(k) for k in ENV}
        self.board.wp = WordPressOut(self.adapters["WordPress"], self.board.wp, self.s)
        self.site_versions = [(self.s.clock(), self.web.copy(), "as audited")]
        self.base_keys = {fp(f) for f in self.base["findings"]} | self._missing(self.base["crawl"])
        self.bases = {(c["q"], c["engine"]): P.causes(c) for c in self.base["cells"]}
        self.outside = SRC.outside()
        for k, v in DEFAULT_SETTINGS.items():
            if self.s.setting(k) is None:
                self.s.set_setting(k, v)
        self.jobs.handler("crawl.run")(lambda p, j: self._crawl(p))
        self.jobs.handler("answers.poll")(lambda p, j: self._poll(p, j))
        self.jobs.handler("fix.ship")(lambda p, j: self._ship(p))
        self.jobs.handler("notify")(lambda p, j: self.adapters["Slack"].call("send", channel=self.s.setting("alert_channel"), text=p["text"]))
        self._restore()

    def _restore(self):
        """After a restart: approvals, rejections and what has shipped come back from the store."""
        for r in self.s.list("review"):
            if r["id"] in self.board.state:
                self.board.state[r["id"]].update({k: v for k, v in r.items() if k != "id" and not k.startswith("_")})
        for sh in sorted(self.s.list("shipped"), key=lambda x: x["ts"]):
            if sh["id"] in self.fixes:
                self.board.state[sh["id"]]["shipped"] = True
                if F.still_applies(self.web, self.fixes[sh["id"]]):
                    F.apply(self.web, self.fixes[sh["id"]])
                    self.site_versions.append((sh["ts"], self.web.copy(), f"{sh['id']} shipped"))

    def _save(self, fid):
        self.s.put("review", fid, dict(self.board.state[fid], id=fid))

    def _require(self, user, perm):
        try:
            return self.roles.require(user, perm)
        except Forbidden as e:
            self.audit.record(user, "refused", perm, {"why": str(e)}, USERS.get(user, {}).get("role"))
            raise

    def allow(self, user, perm):
        """The check for anything the API does without a service method of its own."""
        return self._require(user, perm)

    def _refuse(self, user, perm, why):
        self.audit.record(user, "refused", perm, {"why": why}, USERS[user]["role"])
        raise Forbidden(why)

    def notify(self, text, key):
        self.jobs.enqueue("notify", {"text": text}, key=key)

    def _site(self):
        with self.mutex:
            return self.web.copy()

    def site_changed(self, why):
        """Every change to the live site is versioned, so a crawl or an answer can be traced to it."""
        self.site_versions.append((self.s.clock(), self.web.copy(), why))

    # ---------------------------------------------------------------- crawls
    def run_crawl(self, user, reason="weekly"):
        if user is not None:  # None is the scheduler
            self._require(user, "crawl.run")
        now = self.s.clock()
        if reason not in ("weekly", "baseline"):  # a second click while one waits is the same crawl
            waiting = self.jobs.pending("crawl.run", reason=reason)
            if waiting:
                return {"id": waiting["id"], "status": waiting["status"], "duplicate": True}
        key = f"crawl:{reason}:{iso(now)}" if reason in ("weekly", "baseline") else f"crawl:{reason}:{int(now)}"
        r = self.jobs.enqueue("crawl.run", {"reason": reason, "by": user}, key=key)
        self._again(r, user)
        if not r["duplicate"]:
            self.audit.record(user or "scheduler", "crawl.queued", key, {"reason": reason}, USERS.get(user, {}).get("role"))
        return r

    def _again(self, r, user):
        """A person asking again for work that failed for good gets a new try. The schedule does not."""
        if user is not None and r["duplicate"] and r["status"] == "dead":
            self.jobs.retry(r["id"], user)
            r["status"] = "queued"

    def _crawl(self, p):
        now = self.s.clock()
        c = C.crawl(self._site(), ORIGIN)
        self.adapters["Site crawler"].call("crawl", origin=ORIGIN, pages=len(c["pages"]))
        found = checks.run(c)
        prev = self.s.last("crawl")
        before = set(prev["fingerprints"]) if prev else {fp(f) for f in self.base["findings"]}
        now_fp = {fp(f): f for f in found}
        new = [now_fp[k] for k in sorted(set(now_fp) - before)]
        gone = sorted(before - set(now_fp))
        cid = f"C-{self.s.total('crawl') + 1:02d}"
        rec = {"id": cid, "at": fmt(now), "ts": now, "reason": p["reason"], "by": p.get("by"), "pages": len(c["pages"]),
               "health": checks.health(found), "fingerprints": sorted(now_fp), "missing": sorted(self._missing(c)), "new": new, "gone": gone,
               "site_version": len(self.site_versions)}
        self.s.put("crawl", cid, rec)
        # shipped fixes are verified by this crawl: every finding the fix was meant to clear must be gone
        for sh in self.s.list("shipped"):
            if sh["_status"] in ("verifying", "holding", "regressed"):
                left = [k for k in sh["resolves"] if k in now_fp]
                status = "regressed" if left else "holding"
                if status != sh["_status"] or sh.get("verified_by") is None:
                    sh.update(verified_by=cid, verified_at=fmt(now), left=left)
                    self.s.put("shipped", sh["id"], {k: v for k, v in sh.items() if not k.startswith("_")}, status=status)
                    if status == "regressed":
                        self.notify(f"{sh['id']} no longer holds: {', '.join(left)}", f"regressed:{sh['id']}:{cid}")
        # drift: a new finding of an alerting rule on a page that buyer questions depend on
        watched = {q["target"] for q in A.QUESTIONS} | {"/robots.txt"}
        rules = self.s.setting("alert_rules")
        for f in new:
            if f["rule"] in rules and f["severity"] == "high" and (f["path"] in watched or f["rule"] == "blocked_ai_crawler"):
                qs = [q["id"] for q in A.QUESTIONS if q["target"] == f["path"]] or [q["id"] for q in A.QUESTIONS]
                was = [c for c in self.last_cells() if c["q"] in qs and c["status"] == "cited"]
                aid = f"A-{fp(f)}"
                self.s.put("alert", aid, {"id": aid, "finding": f, "raised_at": fmt(now), "crawl": cid, "questions": qs,
                                          "at_risk": [f"{c['q']}:{c['engine']}" for c in was],
                                          "change": self.site_versions[-1][2]}, status="open")
                self.notify(f"New {f['rule']} on {f['path']}: {f['evidence']}. {len(was)} cited answers depend on it.", f"alert:{aid}:{cid}")
        for a in self.s.list("alert", status="open"):
            if fp(a["finding"]) not in now_fp:
                a.update(resolved_at=fmt(now), resolved_by_crawl=cid)
                self.s.put("alert", a["id"], {k: v for k, v in a.items() if not k.startswith("_")}, status="resolved")
                self.audit.record("system", "alert.resolved", a["id"], {"crawl": cid})
        for x in self.s.list("correction", status="sent"):  # did the publisher put it right?
            if not self._outside_wrong(x["url"]):
                self.s.put("correction", x["url"], dict({k: v for k, v in x.items() if not k.startswith("_")}, corrected_at=fmt(now)), status="corrected")
                self.audit.record("system", "correction.seen", x["url"], {"crawl": cid})
        log.info("crawl done", extra={"ctx": {"crawl": cid, "health": rec["health"], "new": len(new), "gone": len(gone)}})
        return {"crawl": cid, "health": rec["health"], "new": [fp(f) for f in new], "gone": gone}

    # ---------------------------------------------------------------- AI answers
    def poll_answers(self, user, engines=None):
        if user is not None:
            self._require(user, "crawl.run")
        d = day(self.s.clock())
        rs = [self.jobs.enqueue("answers.poll", {"engine": e, "week": d, "iso": iso(self.s.clock())}, key=f"poll:{e}:{iso(self.s.clock())}") for e in (engines or A.ENGINES)]
        for r in rs:
            self._again(r, user)
        return [r["id"] for r in rs]

    def last_cells(self):
        latest = {}
        for r in self.s.list("poll", status="done", limit=5000):
            latest[r["engine"]] = r
        if not latest:
            return self.base["cells"]
        return [c for e in A.ENGINES for c in (latest[e]["cells"] if e in latest else [x for x in self.base["cells"] if x["engine"] == e])]

    def _poll(self, p, job=None):
        eng, now = p["engine"], self.s.clock()
        api, rid = self.adapters[ENGINE_ADAPTER[eng]], f"{eng}:{p['iso']}"
        part = self.s.get("poll", rid)
        if part and part["_status"] == "done":
            return {"engine": eng, "cited": part["cited"], "changed": len(part["changed"])}
        got = part["got"] if part else {}
        for q in A.QUESTIONS:  # each finished question is saved, so a retry does not ask (and pay) again
            if q["id"] in got:
                continue
            runs = []
            for i in range(self.s.setting("runs")):
                r = api.call("ask", question=q["text"], qid=q["id"], engine=eng, run=i)
                runs.append([str(r["text"])[:4000], [str(u) for u in r["citations"]][:20]])
            got[q["id"]] = runs
            self.s.put("poll", rid, {"id": rid, "engine": eng, "got": got}, status="partial")
            if job:
                self.jobs.beat(job)
        c = C.crawl(self._site(), ORIGIN)
        cells = A.analyse(c, checks.run(c), {(q, eng): [(t, u) for t, u in runs] for q, runs in got.items()}, self.facts())
        prev = {x["q"]: x["status"] for x in self.last_cells() if x["engine"] == eng}
        rec = {"id": rid, "engine": eng, "week": p["week"], "iso": p["iso"], "ts": now, "at": fmt(now), "cells": cells,
               "cited": sum(x["status"] == "cited" for x in cells), "changed": [{"q": x["q"], "from": prev.get(x["q"]), "to": x["status"]}
                                                                               for x in cells if prev.get(x["q"]) != x["status"]]}
        self.s.put("poll", rid, rec, status="done")
        log.info("answers polled", extra={"ctx": {"engine": eng, "week": p["week"], "cited": rec["cited"]}})
        for x in self.experiments() if self.s.total("experiment") else []:
            if x["result"]["verdict"] not in ("running", "stopped", "not shipped"):
                rec = self.s.get("experiment", x["id"])
                if rec["_status"] == "running":
                    self.s.put("experiment", x["id"], {k: v for k, v in rec.items() if not k.startswith("_")}, status="decided")
                self.notify(f"{x['id']} is decided: {x['result']['verdict']}", f"decided:{x['id']}")
        return {"engine": eng, "cited": rec["cited"], "changed": len(rec["changed"])}

    # ---------------------------------------------------------------- what the runs say
    @staticmethod
    def _missing(c):
        return {f"missing_page:{q['target']}" for q in A.QUESTIONS if (c["pages"].get(q["target"]) or {}).get("status") != 200}

    def site_log(self):
        """The findings open after each crawl, oldest first: what an assistant could have read, and when."""
        return [(0.0, self.base_keys)] + [(c["ts"], set(c["fingerprints"]) | set(c.get("missing", ()))) for c in self.s.list("crawl", limit=5000) if "ts" in c]

    def weeks(self):
        """Weeks in which every assistant answered: [{iso, week, ts, cells: {(q, engine): (cited, runs)}}]."""
        by = {}
        for r in self.s.list("poll", status="done", limit=5000):
            w = by.setdefault(r["iso"], {"iso": r["iso"], "week": r["week"], "ts": r["ts"], "cells": {}, "engines": 0})
            w["ts"], w["engines"] = max(w["ts"], r["ts"]), w["engines"] + 1
            w["cells"].update({(c["q"], c["engine"]): (c["counts"]["cited"], c["n"]) for c in r["cells"]})
        return [by[k] for k in sorted(by) if by[k]["engines"] == len(A.ENGINES)]

    def _measured(self):
        weeks, site = self.weeks(), self.site_log()
        sigs = P.signatures(site, weeks, self.bases)
        return weeks, site, sigs, P.spreads(weeks, sigs)

    def movement(self, since=None, until=None):
        """Each answer between two weeks, and whether the difference is real. Defaults to the last two weeks."""
        weeks, _, sigs, phi = self._measured()
        ix = {w["iso"]: i for i, w in enumerate(weeks)}
        for name in (since, until):
            if name is not None and name not in ix:
                raise KeyError(name)
        if len(weeks) < 2:
            raise ValueError("two weeks of answers are needed to compare")
        b = ix[until] if until else len(weeks) - 1
        a = ix[since] if since else b - 1
        if a >= b:
            raise ValueError("compare an earlier week with a later one")
        moved = P.movement(weeks, sigs, a, b)
        return {"since": weeks[a]["iso"], "until": weeks[b]["iso"], "spread": phi,
                "cells": [{"q": c[0], "engine": c[1], "before": list(weeks[a]["cells"][c]), "after": list(weeks[b]["cells"][c]), **moved[c]} for c in P.CELLS]}

    def cited_sources(self):
        """The pages cited in the latest answers, and for each page not ours what it offers that our page lacks."""
        cells, today, web = self.last_cells(), date.fromisoformat(iso(self.s.clock())), self._site()
        out = []
        for r in SRC.cited([c for c in cells if c.get("answers")]):
            gaps = []
            if r["kind"] != "ours" and r["url"] in self.outside:
                for q in A.QUESTIONS:
                    if not any(k.startswith(q["id"] + "|") for k in r["by"]):
                        continue
                    body = SRC.target_body(web, q["target"])
                    ours = SRC.profile(body, q["text"], today) if body else None
                    gaps.append({"q": q["id"], "page": q["target"] if body else None,
                                 "features": SRC.compare(ours, SRC.profile(self.outside[r["url"]], q["text"], today))})
            out.append(dict(r, gaps=gaps))
        return out

    def answers_csv(self):
        """The latest answers, one row per cell, safe to open in a spreadsheet."""
        q = {x["id"]: x["text"] for x in A.QUESTIONS}
        rows = [["question", "assistant", "runs", "cited", "wrong", "named", "not mentioned", "most frequent answer", "sources"]]
        rows += [[q[c["q"]], A.ENGINES[c["engine"]][0], c["n"], *(c["counts"][s] for s in P.STATUSES), c["text"], " ".join(c["citations"])] for c in self.last_cells()]
        buf = io.StringIO()
        csv.writer(buf).writerows([[csv_safe(x) for x in r] for r in rows])
        return buf.getvalue()

    # ---------------------------------------------------------------- facts
    def facts(self):
        return {f["id"]: (self.s.get("fact", f["id"]) or f)["value"] for f in R.REGISTRY}

    def facts_report(self):
        values, stated = self.facts(), R.statements(C.crawl(self._site(), ORIGIN), self.outside)
        cells = [c for c in self.last_cells() if c.get("answers")]
        out = []
        for f in R.REGISTRY:
            rec, mine = self.s.get("fact", f["id"]) or {}, [s for s in stated if s["fact"] == f["id"]]
            said, wrong = R.said(cells, f["id"], values)
            out.append({"id": f["id"], "label": f["label"], "value": values[f["id"]], "proposed": rec.get("proposed"), "version": rec.get("_version", 0),
                        "stated": [dict(s, ok=s["value"] == values[f["id"]]) for s in mine], "said": sorted(said.items(), key=lambda x: -x[1]),
                        "wrong": R.origins(wrong, mine)})
        return out

    def _fact(self, fid):
        if fid not in R.BY_ID:
            raise KeyError(fid)
        rec = self.s.get("fact", fid)
        return ({k: v for k, v in rec.items() if not k.startswith("_")}, rec["_version"]) if rec else ({"id": fid, "value": R.BY_ID[fid]["value"], "was": R.BY_ID[fid]["was"], "proposed": None}, 0)

    def propose_fact(self, user, fid, value):
        """Step one of a change. Returns what would become out of date if it is confirmed."""
        self._require(user, "fact.change")
        rec, version = self._fact(fid)
        R.check(fid, value)
        if value == rec["value"]:
            raise ValueError("that is already the value")
        if rec["proposed"] and rec["proposed"]["by"] != user:
            raise ValueError(f"{USERS[rec['proposed']['by']]['name']} has already proposed a value; confirm or withdraw it first")
        rec["proposed"] = {"value": value, "by": user, "at": fmt(self.s.clock())}
        self.s.put("fact", fid, rec, expect_version=version)
        self.audit.record(user, "fact.proposed", fid, {"from": rec["value"], "to": value}, USERS[user]["role"])
        return R.impact(fid, value, R.statements(C.crawl(self._site(), ORIGIN), self.outside), [c for c in self.last_cells() if c.get("answers")])

    def settle_fact(self, user, fid, accept, value):
        """Step two, by someone else. value is what they saw, so a proposal swapped in between is not confirmed blind."""
        self._require(user, "fact.change")
        rec, version = self._fact(fid)
        p = rec["proposed"]
        if not p or p["value"] != value:
            raise ValueError("the proposal changed; look at it again")
        if accept and p["by"] == user:
            self._refuse(user, "fact.change", "a new value needs a second person")
        if accept:
            rec.update(value=value, was=[rec["value"]] + [w for w in rec["was"] if w != value])
        rec["proposed"] = None
        self.s.put("fact", fid, rec, expect_version=version)
        self.audit.record(user, "fact.confirmed" if accept else "fact.withdrawn", fid, {"value": value, "by": p["by"]}, USERS[user]["role"])
        return rec

    def _outside_wrong(self, url):
        values = self.facts()
        return [s for s in R.statements({"pages": {}}, {url: self.outside[url]}) if s["value"] != values[s["fact"]]]

    def correction(self, user, url, send=False):
        """The request to an outside publisher to put wrong facts right. Sending is recorded once."""
        self._require(user, "correction.send" if send else "read")
        if url not in self.outside:
            raise KeyError(url)
        values, wrong = self.facts(), self._outside_wrong(url)
        if not wrong:
            raise ValueError("nothing on this page contradicts the registry")
        text = R.letter(url, wrong, values)
        if send:
            if (self.s.get("correction", url) or {}).get("_status") == "sent":
                raise ValueError("a request to this publisher is already open")
            self.s.put("correction", url, {"url": url, "by": user, "at": fmt(self.s.clock()), "facts": [s["fact"] for s in wrong]}, status="sent")
            self.audit.record(user, "correction.sent", url, {"facts": len(wrong)}, USERS[user]["role"])
        return {"url": url, "wrong": wrong, "text": text, "sent": (self.s.get("correction", url) or {}).get("_status") == "sent"}

    # ---------------------------------------------------------------- plan
    def open_fixes(self):
        here = P.open_at(self.site_log(), self.s.clock())
        return [{"id": f["id"], "hours": PL.hours(f), "clears": PL.clears(f)} for f in self.base["fixes"]
                if not self.board.state[f["id"]]["shipped"] and not self.board.state[f["id"]]["rejected"] and any(k in here for k in PL.clears(f))]

    def plan(self, budget):
        """The fixes that win the most correct answers a month in this many hours."""
        if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not 0 <= budget <= 400:
            raise ValueError("hours must be from 0 to 400")
        weeks = self.weeks()
        if not weeks:
            raise ValueError("there are no answers yet")
        here, rates = P.open_at(self.site_log(), self.s.clock()), weeks[-1]["cells"]
        causes = {c: [k for k in self.bases[c] if k in here] for c in P.CELLS}
        settled = {c: (causes[c] or P.relevant(*c, self.bases[c], P.open_at(self.site_log(), weeks[-1]["ts"] - P.LAG[c[1]] * 86400)) & set(self.bases[c])) for c in P.CELLS}
        r = PL.best(rates, causes, PL.clean_rates(rates, settled), self.open_fixes(), budget, asks=self.s.setting("demand"), locked=self.locked())
        return dict(r, now=PL.correct_a_month(rates, self.s.setting("demand")), locked=sorted(self.locked()))

    def forecast(self, budget=None):
        """The next four weeks for each assistant if nothing changes or, given hours, if the plan ships
        today, with how often earlier forecasts landed."""
        weeks, site = self.weeks(), self.site_log()
        if not weeks:
            raise ValueError("there are no answers yet")
        fixes = [f for s in self.plan(budget)["steps"] for f in s["fixes"]] if budget is not None else []
        now, high = self.s.clock(), {r for r, v in checks.RULES.items() if v[0] == "high"}
        known = (weeks, site, self.bases, self.base_keys, high)
        changes = [(now + (PL.TICKET_DAYS * 86400 if self.fixes[f]["ticket"] else 0), PL.clears(self.fixes[f])) for f in fixes]
        return {"fixes": fixes, "weeks": [dict(w, iso=iso(w["ts"])) for w in FC.ahead(*known, changes)], "record": FC.record(*known)}

    # ---------------------------------------------------------------- experiments
    def experiments(self):
        weeks, site = self.weeks(), self.site_log()
        return [dict({k: v for k, v in x.items() if not k.startswith("_")}, result=self._result(x, weeks, site)) for x in self.s.list("experiment")]

    def _live(self, x):
        """When the last of the experiment's changes went live; None while one is on its way, False if one failed for good."""
        done = [self.s.get("shipped", f) for f in x["fixes"]]
        if all(done):
            return max(d["ts"] for d in done)
        return None if all(d or self.jobs.pending("fix.ship", fix=f) for d, f in zip(done, x["fixes"])) else False

    def _result(self, x, weeks, site):
        """Measured from the moment the change went live. A change that never shipped has no result."""
        live = self._live(x)
        r = X.analyse(dict(x, started=live or x["started"]), weeks, site, self.bases)
        if not live and not x["ended"]:
            r.update(verdict="running" if live is None else "not shipped", effect=None, low=None, high=None, p=None)
        return r

    def running(self):
        """Experiments that are still being measured, on time or waiting for a week an assistant missed."""
        out = []
        for x in self.s.list("experiment", status="running"):
            if self._live(x) is not False and (self.s.clock() < x["decide"] or self._result(x, self.weeks(), self.site_log())["verdict"] == "running"):
                out.append(x)
        return out

    def locked(self):
        """Fixes that would disturb a running experiment: they touch an answer it treats."""
        out = {}
        for x in self.running():
            treated = {tuple(c) for c in x["treated"]}
            for f in self.base["fixes"]:
                if f["id"] not in x["fixes"] and any(P.relevant(*c, self.bases[c], PL.clears(f)) for c in treated):
                    out[f["id"]] = x["id"]
        return out

    def design(self, fids):
        keys = sorted({k for f in fids for k in PL.clears(self.fixes[f])})
        weeks, site, _, _ = self._measured()
        return dict(X.design(keys, weeks, site, self.bases, self.s.clock()), keys=keys)

    def start_experiment(self, user, fids):
        """Fixes the decision date and the two groups, then ships the change."""
        self._require(user, "experiment.run")
        fids = sorted(set(fids))
        if not fids:
            raise ValueError("choose a fix to test")
        with self.mutex:
            for f in fids:
                if self.fixes[f]["ticket"]:
                    raise ValueError("a ticket can't be shipped on a date, so it can't be tested")
                if self.board.state[f]["shipped"]:
                    raise ValueError(f"{f} has already shipped")
                if not self.board.ready(f):
                    raise ValueError(f"{f} still needs its approvals")
                if self.jobs.pending("fix.ship", fix=f):
                    raise ValueError(f"{f} is already being shipped")
                if f in self.locked():
                    raise ValueError(f"{f} touches answers that {self.locked()[f]} is measuring")
            d = self.design(fids)
            if d["problem"]:
                raise ValueError(d["problem"])
            for f in self.base["fixes"]:  # queued before the experiment, landing in the middle of it
                if f["id"] not in fids and any(P.relevant(c["q"], c["engine"], self.bases[(c["q"], c["engine"])], PL.clears(f)) for c in d["treated"]) and self.jobs.pending("fix.ship", fix=f["id"]):
                    raise ValueError(f"{f['id']} is being shipped and touches the same answers")
            now = self.s.clock()
            xid = f"E-{self.s.total('experiment') + 1}"
            rec = {"id": xid, "fixes": fids, "keys": d["keys"], "by": user, "started": now, "at": fmt(now), "ended": None,
                   "decide": _slot(now + d["decide_days"] * 86400 - 7 * 86400, self.s.setting("crawl_weekday"), self.s.setting("poll_hour")), "detectable": d["detectable"],
                   "treated": [[c["q"], c["engine"]] for c in d["treated"]]}
            self.s.put("experiment", xid, rec, status="running")
            self.audit.record(user, "experiment.started", xid, {"fixes": fids, "decide": iso(rec["decide"])}, USERS[user]["role"])
            for f in fids:
                self.ship(user, f)
        return rec

    def stop_experiment(self, user, xid):
        self._require(user, "experiment.run")
        x = self.s.get("experiment", xid)
        if x is None:
            raise KeyError(xid)
        if xid not in [y["id"] for y in self.running()]:
            raise ValueError("this experiment is over")
        self.s.put("experiment", xid, dict({k: v for k, v in x.items() if not k.startswith("_")}, ended=self.s.clock()), status="stopped", expect_version=x["_version"])
        self.audit.record(user, "experiment.stopped", xid, {}, USERS[user]["role"])

    # ---------------------------------------------------------------- approvals and shipping
    def approve(self, user, fid):
        self._require(user, "fix.approve")
        try:
            with self.mutex:
                ready = self.board.approve(fid, user)
                self._save(fid)
        except PermissionError as e:
            self._refuse(user, "fix.approve", str(e))
        self.audit.record(user, "fix.approved", fid, {"ready": ready}, USERS[user]["role"])
        return {"fix": fid, "ready": ready}

    def reject(self, user, fid, reason):
        self._require(user, "fix.approve")
        with self.mutex:
            if self.jobs.pending("fix.ship", fix=fid):
                raise ValueError("this fix is being shipped")
            self.board.reject(fid, user, reason)
            self._save(fid)
        self.audit.record(user, "fix.rejected", fid, {"why": reason}, USERS[user]["role"])

    def reopen(self, user, fid):
        self._require(user, "fix.approve")
        with self.mutex:
            self.board.reopen(fid, user)
            self._save(fid)
        self.audit.record(user, "fix.reopened", fid, {}, USERS[user]["role"])

    def assign(self, user, fid, to):
        self._require(user, "ticket.assign")
        if not self.fixes[fid]["ticket"]:
            raise ValueError("only tickets are assigned; fixes are approved")
        with self.mutex:
            self.board.assign(fid, user, to)
            self._save(fid)
        self.audit.record(user, "ticket.assigned", fid, {"to": to}, USERS[user]["role"])

    def ship(self, user, fid):
        self._require(user, "fix.ship")
        with self.mutex:  # an experiment that starts at the same moment sees this ship, or locks it
            return self._queue(user, fid)

    def _queue(self, user, fid):
        if not self.board.ready(fid):
            st, fx = self.board.state[fid], self.fixes[fid]
            missing = [r for r in fx["approvals"] if r not in st["approved_by"]]
            self._refuse(user, "fix.ship", "not approved yet: needs the " + " and ".join({"seo": "SEO lead", "web": "web lead"}[m] for m in missing)
                         if missing else "this fix can't ship")
        if fid in self.locked():
            raise ValueError(f"{fid} touches answers that experiment {self.locked()[fid]} is measuring; it can ship after the experiment")
        r = self.jobs.enqueue("fix.ship", {"fix": fid, "by": user}, key=f"ship:{fid}")
        if r["duplicate"] and r["status"] == "dead":  # it failed for good last time; a new click is a new try
            self.jobs.retry(r["id"], user)
            r["status"] = "queued"
        if not r["duplicate"]:
            self.audit.record(user, "fix.ship_queued", fid, {"job": r["id"]}, USERS[user]["role"])
        return r

    def _ship(self, p):
        fid = p["fix"]
        try:
            with self.mutex:
                res = self.board.ship(fid, p["by"])
                self._save(fid)
        except (ValueError, PermissionError) as e:  # the page changed, or the approval was withdrawn: retrying will not help
            raise Permanent(str(e))
        if res["status"] == "already shipped" and self.s.get("shipped", fid):
            return res
        calls = len(res.get("calls", ()))
        now = self.s.clock()
        self.site_changed(f"{fid} shipped by {USERS[p['by']]['name']}")
        fx = self.fixes[fid]
        self.s.put("shipped", fid, {"id": fid, "title": fx["title"], "by": p["by"], "at": fmt(now), "ts": now,
                                    "resolves": [f"{r}:{pa}" for r, pa in fx["resolves"]], "calls": calls,
                                    "verified_by": None}, status="verifying")
        self.audit.record(p["by"], "fix.shipped", fid, {"calls": calls}, USERS[p["by"]]["role"])
        after = 60 * self.s.setting("verify_after_min")
        waiting = self.jobs.pending("crawl.run", reason="verify")  # one crawl verifies everything shipped well before it
        if not waiting or waiting["status"] != "queued" or waiting["run_after"] < now + after / 2:
            self.jobs.enqueue("crawl.run", {"reason": "verify", "by": None}, key=f"crawl:verify:{fid}:{int(now)}", delay=after)
        return {"fix": fid, "calls": calls}

    # ---------------------------------------------------------------- admin
    def error_action(self, user, job_id, what):
        self._require(user, "errors.manage")
        (self.jobs.retry if what == "retry" else self.jobs.drop)(job_id, user)

    def update_setting(self, user, k, v):
        self._require(user, "settings.edit")
        if k not in DEFAULT_SETTINGS:
            raise KeyError(k)
        try:
            VALID[k](v)
        except ValueError as e:
            raise ValueError(f"{k} {e}")
        old = self.s.setting(k)
        self.s.set_setting(k, v)
        self.audit.record(user, "setting.changed", f"setting:{k}", {"from": old, "to": v}, USERS[user]["role"])

    def tick(self):
        """The schedule. Called every few seconds by the worker; the date in each key makes it once a day.
        A week missed because the server was off is caught up as soon as it is back."""
        now, weekday = self.s.clock(), self.s.setting("crawl_weekday")
        today = WEEKDAYS[time.gmtime(now).tm_wday] == weekday
        for like, hour, run in (("crawl:%ly:%", "crawl_hour", lambda: self.run_crawl(None, "weekly")), ("poll:%", "poll_hour", lambda: self.poll_answers(None))):
            due = _slot(now, weekday, self.s.setting(hour))
            due -= 7 * 86400 if due > now else 0
            last = self.s.x("SELECT MAX(created_at) FROM jobs WHERE idempotency_key LIKE ? OR idempotency_key LIKE ?", (like, like.replace("%ly", "baseline"))).fetchone()[0]
            missed = last is not None and not today and now - last >= 7 * 86400
            if (last or 0) < due and (now - due < 86400 if today else missed):
                run()

    def integrations(self):
        return [dict(a.status(), env=ENV[k]) for k, a in self.adapters.items()]

    def share(self):
        """Answer share per assistant and week: the share of buyer questions whose answer cites a correct page."""
        out = {}
        for r in self.s.list("poll", status="done", limit=5000):
            out.setdefault(r["week"], {})[r["engine"]] = r["cited"]
        return out


# ---------------------------------------------------------------- the demo month
T0 = calendar.timegm((2026, 12, 3, 9, 0, 0))  # Thursday 3 December, 09:00
LAG = P.LAG


def at(d, h, m=0):
    """Timestamp for December day d at h:m."""
    return calendar.timegm((2026, 12, d, h, m, 0))


class Assistants:
    """Stands in for the four assistants: each answers from the site as it was when it last read it,
    LAG days ago, and not the same way every time. An answer comes back once every cause the audit
    named is gone from that copy of the site, and is lost again if the page it relies on breaks."""

    def __init__(self, svc):
        self.svc, self.crawled, self.drawn = svc, {}, {}
        self.base = {(c["q"], c["engine"]): c for c in svc.base["cells"]}
        self.high = {r for r, v in checks.RULES.items() if v[0] == "high"}

    def seen(self, eng):
        cutoff = self.svc.s.clock() - LAG[eng] * 86400
        versions = [v for v in self.svc.site_versions if v[0] <= cutoff] or self.svc.site_versions[:1]
        web = versions[-1][1]
        if id(web) not in self.crawled:
            c = C.crawl(web, ORIGIN)
            self.crawled[id(web)] = {fp(f) for f in checks.run(c)} | Service._missing(c)
        return self.crawled[id(web)]

    def ask(self, question, qid, engine, run=0):
        day_key, runs = iso(self.svc.s.clock()), self.svc.s.setting("runs")
        key = (qid, engine, day_key, runs)
        if key not in self.drawn:
            st = P.state(self.base[(qid, engine)], self.svc.bases[(qid, engine)], self.seen(engine), self.svc.base_keys, self.high)
            fixed = [x["url"] for x in self.svc.s.list("correction", status="corrected")]
            self.drawn[key] = P.draw(qid, engine, day_key, runs, st, fixed)
        x = P.BOOK[qid]["entries"][self.drawn[key][run]]
        return {"text": x["text"], "citations": x["citations"]}


def demo_service(store):
    """The service on the demo site, with stand-ins for WordPress, Slack and the assistants."""
    svc = Service(FakeWeb(), store, {k: Mock(k) for k in ENV})
    bots = Assistants(svc)
    for name in ENGINE_ADAPTER.values():
        svc.adapters[name].responses["ask"] = bots.ask
    return svc


def demo_run():
    """Four weeks on the demo site with a fake clock.

    Thu 3 Dec: the baseline crawl and the first answer poll (Perplexity rate-limits once and
    retries). Maya and Owen approve; Dana, the client, can look but is refused when she tries to
    approve or ship, and Maya cannot ship a robots change before Owen signs it. Everything ships at
    15:00 through WordPress (one 502, retried with the same keys) and a re-crawl an hour later
    checks each fix holds. Mon 7 Dec: assistants have not re-read the site yet. Thu 10 Dec at night
    a plugin update sets noindex on /security; Monday's crawl raises the alert at 06:00, Owen
    restores the page and a re-crawl closes it, a week before assistants would have read the
    broken page. Mon 14 and 21 Dec: answers come back as each assistant re-reads the site."""
    from .platform import logs
    logs.setup()
    clock = [float(T0)]
    svc = demo_service(Store(clock=lambda: clock[0]))
    web, adapters = svc.web, svc.adapters
    svc.site_versions[0] = (T0 - 30 * 86400, svc.site_versions[0][1], "as audited")

    def attempt(fn, *a):
        try:
            return fn(*a)
        except (Forbidden, ValueError, KeyError) as e:
            log.info("refused", extra={"ctx": {"action": fn.__name__, "why": str(e)}})

    def until(ts):
        while clock[0] < ts:
            svc.jobs.run_due()
            clock[0] += 60
        svc.jobs.run_due()

    # Thursday 3 December
    svc.run_crawl("maya", "baseline")
    until(at(3, 9, 30))
    adapters["Perplexity"].fail_next(1, RuntimeError("429 Too Many Requests from Perplexity"))
    svc.poll_answers("maya")
    until(at(3, 14))
    attempt(svc.approve, "dana", "F-robots")
    code = [f for f in svc.base["fixes"] if not f["ticket"]]
    for f in code:
        svc.approve("maya", f["id"])
    attempt(svc.ship, "maya", "F-robots")
    until(at(3, 14, 20))
    for f in code:
        if "web" in f["approvals"]:
            svc.approve("owen", f["id"])
    svc.assign("maya", "T-ssr-features-expenses", "owen")
    svc.assign("maya", "T-content-integrations-xero", "writer")
    svc.assign("maya", "T-compare", "writer")
    until(at(3, 15))
    attempt(svc.ship, "dana", "F-noindex")
    adapters["WordPress"].fail_next(1, ConnectionError("502 Bad Gateway from WordPress"))
    for f in code:
        svc.ship("owen" if "web" in f["approvals"] else "maya", f["id"])
    svc.ship("maya", "F-robots")  # a second click: the same job
    until(at(3, 17))
    attempt(svc.update_setting, "maya", "verify_after_min", 30)

    # weekly from here: crawl at 06:00, answers at 12:00
    for d in (7, 14, 21, 28):
        if d == 14:
            until(at(10, 22, 15))
            st, hd, body = web.routes["/security"]
            web.routes["/security"] = (st, hd, body.replace("<title>", '<meta name="robots" content="noindex, follow"><title>', 1))
            svc.site_changed("plugin update: SEO plugin 21.4 reset /security to noindex")
        until(at(d, 6))
        svc.run_crawl(None, "weekly")
        if d == 14:
            until(at(14, 9, 30))
            web.routes["/security"] = (st, hd, body)
            svc.site_changed("Owen restored indexing on /security")
            svc.run_crawl("owen", "confirm")
        until(at(d, 12))
        svc.poll_answers(None)
        until(at(d, 12, 30))
    svc.update_setting("iris", "alert_channel", "#tallyworks-seo")
    return svc


def _dump(svc):  # pragma: no cover - debugging aid
    import json
    print(json.dumps({"crawls": [{k: v for k, v in c.items() if k != "fingerprints"} for c in svc.s.list("crawl")],
                      "share": svc.share(), "alerts": svc.s.list("alert"), "shipped": svc.s.list("shipped")}, indent=1, default=str))
