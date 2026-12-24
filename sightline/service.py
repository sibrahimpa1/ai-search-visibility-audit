"""The service around the audit: weekly crawls, AI answer tracking, approvals that ship to
WordPress, verification by re-crawl and drift alerts, as background jobs with roles and a
hash-chained audit log.

- Every week a job crawls the site and runs the checks. Findings are compared with the last crawl
  by fingerprint (rule and page): what is new, what is gone. A new high-severity finding on a page
  that a buyer question depends on (a noindex, a robots block, a redirect) raises an alert the same
  morning, before assistants re-read the page.
- Every week a job per assistant asks the buyer questions again. Code reads each answer: is the
  site cited, are the facts right, and which findings explain a lost answer. A rate limit retries.
- Fixes ship only after the approvals they need, each through its own job with idempotency keys,
  so a WordPress timeout retries without writing twice. An hour later a re-crawl checks that every
  finding the fix was meant to clear is gone; if one is not, the fix is marked as not holding.
"""
from __future__ import annotations

import calendar
import logging
import re
import threading
import time

from . import answers as A, audit as audit_mod, checks, crawl as C, fixes as F
from .platform.adapters import Mock
from .platform.audit import Audit
from .platform.auth import Forbidden, Roles
from .platform.jobs import Jobs, Permanent
from .platform.store import Store
from .review import Board
from .site import BRAND, ORIGIN, FakeWeb

log = logging.getLogger("sightline")

USERS = {"maya": {"name": "Maya Chen", "role": "SEO lead"}, "owen": {"name": "Owen Park", "role": "Web lead"},
         "dana": {"name": "Dana Ruiz", "role": "Client"}, "iris": {"name": "Iris Novak", "role": "Admin"}}
PERMISSIONS = {
    "crawl.run": ["SEO lead", "Web lead", "Admin"], "fix.approve": ["SEO lead", "Web lead"], "fix.ship": ["SEO lead", "Web lead"],
    "ticket.assign": ["SEO lead"], "errors.manage": ["Admin"], "settings.edit": ["Admin"],
    "read": ["SEO lead", "Web lead", "Client", "Admin"], "ops.read": ["SEO lead", "Web lead", "Admin"],
}
DEFAULT_SETTINGS = {"crawl_weekday": "Mon", "crawl_hour": 6, "poll_hour": 12, "verify_after_min": 60,
                    "alert_channel": "#seo-alerts", "alert_rules": ["noindex", "blocked_ai_crawler", "redirect_chain", "broken_link", "js_only"]}
ENGINE_ADAPTER = {"chatgpt": "ChatGPT search", "perplexity": "Perplexity", "google_aio": "Google AI Overviews", "claude": "Claude"}
ENV = {"Site crawler": ["SITE_ORIGIN"], "WordPress": ["WP_BASE_URL", "WP_USER", "WP_APP_PASSWORD"],
       "ChatGPT search": ["OPENAI_API_KEY"], "Perplexity": ["PERPLEXITY_API_KEY"],
       "Google AI Overviews": ["SERPAPI_KEY"], "Claude": ["ANTHROPIC_API_KEY"], "Slack": ["SLACK_WEBHOOK_URL"]}
QUESTIONS = {q["id"]: q for q in A.QUESTIONS}


def fmt(ts):
    t = time.gmtime(ts)
    return f"{time.strftime('%a', t)} {t.tm_mday} {time.strftime('%b', t)} {t.tm_hour:02d}:{t.tm_min:02d}"


def day(ts):
    t = time.gmtime(ts)
    return f"{t.tm_mday} {time.strftime('%b', t)}"


def iso(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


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


VALID = {"crawl_weekday": _one_of(WEEKDAYS), "crawl_hour": _whole(0, 23), "poll_hour": _whole(0, 23),
         "verify_after_min": _whole(5, 1440), "alert_channel": _channel, "alert_rules": _rules}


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
        for k, v in DEFAULT_SETTINGS.items():
            if self.s.setting(k) is None:
                self.s.set_setting(k, v)
        self.jobs.handler("crawl.run")(lambda p, j: self._crawl(p))
        self.jobs.handler("answers.poll")(lambda p, j: self._poll(p))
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
        if not r["duplicate"]:
            self.audit.record(user or "scheduler", "crawl.queued", key, {"reason": reason}, USERS.get(user, {}).get("role"))
        return r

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
               "health": checks.health(found), "fingerprints": sorted(now_fp), "new": new, "gone": gone,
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
        log.info("crawl done", extra={"ctx": {"crawl": cid, "health": rec["health"], "new": len(new), "gone": len(gone)}})
        return {"crawl": cid, "health": rec["health"], "new": [fp(f) for f in new], "gone": gone}

    # ---------------------------------------------------------------- AI answers
    def poll_answers(self, user, engines=None):
        if user is not None:
            self._require(user, "crawl.run")
        d = day(self.s.clock())
        return [self.jobs.enqueue("answers.poll", {"engine": e, "week": d}, key=f"poll:{e}:{iso(self.s.clock())}")["id"] for e in (engines or A.ENGINES)]

    def last_cells(self):
        latest = {}
        for r in self.s.list("poll"):
            latest[r["engine"]] = r
        if not latest:
            return self.base["cells"]
        return [c for e in A.ENGINES for c in (latest[e]["cells"] if e in latest else [x for x in self.base["cells"] if x["engine"] == e])]

    def _poll(self, p):
        eng = p["engine"]
        api = self.adapters[ENGINE_ADAPTER[eng]]
        answers = {k: v for k, v in A.ANSWERS.items()}
        for q in A.QUESTIONS:
            r = api.call("ask", question=q["text"], qid=q["id"], engine=eng)
            answers[(q["id"], eng)] = (r["text"], r["citations"])
        c = C.crawl(self._site(), ORIGIN)
        cells = [x for x in A.analyse(c, checks.run(c), answers) if x["engine"] == eng]
        prev = {x["q"]: x["status"] for x in self.last_cells() if x["engine"] == eng}
        rid = f"{eng}:{p['week']}"
        rec = {"id": rid, "engine": eng, "week": p["week"], "at": fmt(self.s.clock()), "cells": cells,
               "cited": sum(x["status"] == "cited" for x in cells), "changed": [{"q": x["q"], "from": prev.get(x["q"]), "to": x["status"]}
                                                                               for x in cells if prev.get(x["q"]) != x["status"]]}
        self.s.put("poll", rid, rec)
        log.info("answers polled", extra={"ctx": {"engine": eng, "week": p["week"], "cited": rec["cited"]}})
        return {"engine": eng, "cited": rec["cited"], "changed": len(rec["changed"])}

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
        if not self.board.ready(fid):
            st, fx = self.board.state[fid], self.fixes[fid]
            missing = [r for r in fx["approvals"] if r not in st["approved_by"]]
            self._refuse(user, "fix.ship", "not approved yet: needs the " + " and ".join({"seo": "SEO lead", "web": "web lead"}[m] for m in missing)
                         if missing else "this fix can't ship")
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
        """The schedule. Called every few seconds by the worker; the date in each key makes it once a day."""
        t = time.gmtime(self.s.clock())
        if WEEKDAYS[t.tm_wday] != self.s.setting("crawl_weekday"):
            return
        if t.tm_hour >= self.s.setting("crawl_hour"):
            self.run_crawl(None, "weekly")
        if t.tm_hour >= self.s.setting("poll_hour"):
            self.poll_answers(None)

    def integrations(self):
        return [dict(a.status(), env=ENV[k]) for k, a in self.adapters.items()]

    def share(self):
        """Answer share per assistant and week: the share of buyer questions whose answer cites a correct page."""
        out = {}
        for r in self.s.list("poll"):
            out.setdefault(r["week"], {})[r["engine"]] = r["cited"]
        return out


# ---------------------------------------------------------------- the demo month
T0 = calendar.timegm((2026, 12, 3, 9, 0, 0))  # Thursday 3 December, 09:00
LAG = {"chatgpt": 7, "perplexity": 7, "claude": 7, "google_aio": 14}  # days until an assistant answers from a change


def at(d, h, m=0):
    """Timestamp for December day d at h:m."""
    return calendar.timegm((2026, 12, d, h, m, 0))


class Assistants:
    """Stands in for the four assistants: each answers from the site as it was when it last read
    it, LAG days ago. An answer comes back once every cause the audit named is gone from that copy
    of the site, and is lost again if a page it relies on breaks."""

    def __init__(self, svc):
        self.svc, self.cache = svc, {}
        self.base = {(c["q"], c["engine"]): c for c in svc.base["cells"]}
        self.base_keys = {fp(f) for f in svc.base["findings"]}

    def seen(self, eng):
        cutoff = self.svc.s.clock() - LAG[eng] * 86400
        versions = [v for v in self.svc.site_versions if v[0] <= cutoff] or self.svc.site_versions[:1]
        web = versions[-1][1]
        if id(web) not in self.cache:
            c = C.crawl(web, ORIGIN)
            self.cache[id(web)] = (c, {fp(f): f for f in checks.run(c)})
        return self.cache[id(web)]

    def ask(self, question, qid, engine):
        text, cites = A.ANSWERS[(qid, engine)]
        cell, (c, keys) = self.base[(qid, engine)], self.seen(engine)
        bot = A.ENGINES[engine][1]
        target = QUESTIONS[qid]["target"]
        if cell["status"] == "cited":
            broke = [k for k, f in keys.items() if k not in self.base_keys and f["path"] == target and f["severity"] == "high"]
            if broke or c["robots"]["bots"].get(bot) is False:
                return {"text": f"I couldn't find a current page about this on the {BRAND} website.", "citations": []}
            return {"text": text, "citations": cites}

        def cleared(k):
            if k["rule"] == "blocked_ai_crawler":
                return c["robots"]["bots"].get(bot) is not False
            return k["rule"] != "missing_page" and f"{k['rule']}:{k['path']}" not in keys
        if cell["causes"] and all(cleared(k) for k in cell["causes"]):
            return {"text": A.ANSWERS[(qid, "claude")][0], "citations": [ORIGIN + (target if target != "/" else "/")]}
        return {"text": text, "citations": cites}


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
