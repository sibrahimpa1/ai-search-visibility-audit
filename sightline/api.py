"""The service API (FastAPI).

A caller sends `Authorization: Bearer <token>`; SIGHTLINE_TOKENS holds the token hashes
(python -m sightline token maya). With SIGHTLINE_DEMO_USERS=1 the X-User header names the person
instead, for trying the API on your own machine. The server refuses to start with neither.

    GET  /api/fixes                              every fix with its approvals and state
    POST /api/fixes/{id}/approve|ship|reopen     approvals by role; ship queues one WordPress job
    POST /api/fixes/{id}/reject {reason}
    POST /api/tickets/{id}/assign {to}           SEO lead only
    POST /api/crawls {reason}                    queue a crawl now (it also runs weekly)
    POST /api/answers/poll                       ask every assistant the buyer questions again
    GET  /api/crawls, /api/answers, /api/share, /api/alerts, /api/shipped
    GET  /api/movement?since=&until=             every answer between two weeks: real or noise
    GET  /api/sources, /api/answers.csv
    GET  /api/facts, POST /api/facts/{id}/propose|confirm|withdraw {value}
    GET  /api/corrections?url=, POST /api/corrections {url}
    GET  /api/plan?hours=                        the fixes that win the most in those hours
    GET  /api/forecast?hours=                    the next four weeks, as things stand or with that plan
    GET  /api/experiments, POST /api/experiments[/design] {fixes}, POST /api/experiments/{id}/stop
    GET  /api/jobs, /api/errors, /api/audit, /api/logs     not for the client
    POST /api/errors/{job}/retry|drop, PUT /api/settings/{key}, POST /api/worker/run
    GET  /healthz (process is up), /readyz (database and worker), /api/health
"""
from __future__ import annotations

import contextlib
import logging
import os
import threading
import time
from typing import Any, List, Optional

try:
    from fastapi import Depends, FastAPI, HTTPException, Request
    from fastapi.responses import JSONResponse, Response
    from pydantic import BaseModel, Field
except ImportError:  # pragma: no cover
    FastAPI = None

from .platform.auth import Forbidden, Tokens
from .platform.store import Conflict
from .service import USERS, demo_service

log = logging.getLogger("api")
MAX_BODY = 64 * 1024
HEADERS = [(b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"), (b"referrer-policy", b"no-referrer"),
           (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'"), (b"cache-control", b"no-store")]


class Guard:
    """Refuses oversized bodies, whether or not they declare their length, and adds the security headers."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started = False

        async def out(msg):
            nonlocal started
            if msg["type"] == "http.response.start":
                started = True
                names = {k for k, _ in HEADERS}
                msg = dict(msg, headers=[h for h in msg.get("headers", []) if h[0].lower() not in names] + HEADERS)
            await send(msg)

        body, more = b"", True
        while more:
            msg = await receive()
            if msg["type"] != "http.request":
                return
            body, more = body + msg.get("body", b""), msg.get("more_body", False)
            if len(body) > MAX_BODY:
                return await JSONResponse({"detail": "The request body is over 64 KB."}, 413)(scope, receive, out)
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}

        try:
            await self.app(scope, replay, out)
        except Exception:  # noqa: BLE001 - the caller gets no internals, the log gets them all
            log.exception("request failed")
            if not started:
                await JSONResponse({"detail": "Something went wrong on our side."}, 500)(scope, receive, out)


class Worker:
    """Runs the schedule and the job queue in the background. stop() lets the current job finish."""

    def __init__(self, svc, every=5.0):
        self.svc, self.every, self.beat, self._stop = svc, every, time.monotonic(), threading.Event()
        self.thread = threading.Thread(target=self._loop, name="worker", daemon=True)

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.svc.tick()
                while not self._stop.is_set() and self.svc.jobs.run_due(limit=1):
                    self.beat = time.monotonic()
            except Exception:  # noqa: BLE001 - a bad tick must not end the worker
                log.exception("worker tick failed")
            self.beat = time.monotonic()
            self._stop.wait(self.every)

    def start(self):
        self.thread.start()

    def stop(self, timeout=20.0):
        self._stop.set()
        self.thread.join(timeout)

    def alive(self):
        return self.thread.is_alive() and time.monotonic() - self.beat < 600


if FastAPI:
    class Reason(BaseModel):
        reason: str = Field("", max_length=500)

    class CrawlReason(BaseModel):
        reason: str = Field("manual", pattern=r"^[a-z]{1,20}$")

    class Assignee(BaseModel):
        to: str = Field("", max_length=80)

    class Value(BaseModel):
        value: Any = None

    class Url(BaseModel):
        url: str = Field(max_length=500)

    class Fixes(BaseModel):
        fixes: List[str] = Field(min_length=1, max_length=20)


def make_app(svc, tokens=None, worker=None):
    """tokens: a Tokens table. Without one, X-User is trusted: for tests and local use only."""
    from .platform.logs import RECENT

    @contextlib.asynccontextmanager
    async def life(app):
        if worker:
            worker.start()
        yield
        if worker:
            worker.stop()

    app = FastAPI(title="Sightline", version="3.0", docs_url=None, redoc_url=None, openapi_url=None, lifespan=life)
    app.add_middleware(Guard)

    def caller(request: Request):
        if tokens is None:
            if not request.headers.get("x-user"):
                raise HTTPException(401, "Say who you are in the X-User header.")
            return request.headers["x-user"]
        user = tokens.user(request.headers.get("authorization"))
        if user is None:
            raise HTTPException(401, "Send a valid bearer token.", {"WWW-Authenticate": "Bearer"})
        return user

    def guard(fn, *a):
        try:
            return fn(*a)
        except (Forbidden, PermissionError) as e:
            raise HTTPException(403, str(e))
        except KeyError:
            raise HTTPException(404, "Not found.")
        except (ValueError, Conflict) as e:
            raise HTTPException(409, str(e))

    Me = Depends(caller)

    def read(user, perm="read"):
        guard(svc.allow, user, perm)

    @app.get("/api/fixes")
    def fixes(me: str = Me):
        read(me)
        return [{"id": f["id"], "title": f["title"], "kind": f["kind"], "ticket": f["ticket"], "approvals": f["approvals"],
                 **svc.board.state[f["id"]]} for f in svc.base["fixes"]]

    @app.post("/api/fixes/{fid}/reject")
    def reject(fid: str, body: Reason, me: str = Me):
        guard(svc.reject, me, fid, body.reason)
        return svc.board.state[fid]

    @app.post("/api/fixes/{fid}/{what}")
    def act(fid: str, what: str, me: str = Me):
        if what not in ("approve", "ship", "reopen"):
            raise HTTPException(404, "Use approve, ship, reject or reopen.")
        if fid not in svc.fixes:
            raise HTTPException(404, "Not found.")
        return guard(getattr(svc, what), me, fid)

    @app.post("/api/tickets/{fid}/assign")
    def assign(fid: str, body: Assignee, me: str = Me):
        guard(svc.assign, me, fid, body.to)
        return svc.board.state[fid]

    @app.post("/api/crawls", status_code=202)
    def crawl(body: CrawlReason = CrawlReason(), me: str = Me):
        return guard(svc.run_crawl, me, body.reason)

    @app.get("/api/crawls")
    def crawls(me: str = Me):
        read(me)
        return [{k: v for k, v in c.items() if k != "fingerprints"} for c in svc.s.list("crawl")]

    @app.post("/api/answers/poll", status_code=202)
    def poll(me: str = Me):
        return {"jobs": guard(svc.poll_answers, me)}

    @app.get("/api/answers")
    def answers(me: str = Me):
        read(me)
        return svc.last_cells()

    @app.get("/api/share")
    def share(me: str = Me):
        read(me)
        return svc.share()

    @app.get("/api/answers.csv")
    def answers_csv(me: str = Me):
        read(me)
        return Response("\ufeff" + svc.answers_csv(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="answers.csv"'})

    @app.get("/api/movement")
    def movement(since: Optional[str] = None, until: Optional[str] = None, me: str = Me):
        read(me)
        return guard(svc.movement, since, until)

    @app.get("/api/sources")
    def sources(me: str = Me):
        read(me)
        return svc.cited_sources()

    @app.get("/api/facts")
    def facts(me: str = Me):
        read(me)
        return svc.facts_report()

    @app.post("/api/facts/{fact}/{what}")
    def fact(fact: str, what: str, body: Value, me: str = Me):
        if what == "propose":
            return guard(svc.propose_fact, me, fact, body.value)
        if what not in ("confirm", "withdraw"):
            raise HTTPException(404, "Use propose, confirm or withdraw.")
        return guard(svc.settle_fact, me, fact, what == "confirm", body.value)

    @app.get("/api/corrections")
    def correction(url: str, me: str = Me):
        return guard(svc.correction, me, url)

    @app.post("/api/corrections")
    def send_correction(body: Url, me: str = Me):
        return guard(svc.correction, me, body.url, True)

    @app.get("/api/plan")
    def plan(hours: float = 8, me: str = Me):
        read(me)
        return guard(svc.plan, hours)

    @app.get("/api/forecast")
    def forecast(hours: Optional[float] = None, me: str = Me):
        read(me)
        return guard(svc.forecast, hours)

    @app.get("/api/experiments")
    def experiments(me: str = Me):
        read(me)
        return svc.experiments()

    @app.post("/api/experiments/design")
    def design(body: Fixes, me: str = Me):
        read(me)
        return guard(svc.design, body.fixes)

    @app.post("/api/experiments", status_code=201)
    def start(body: Fixes, me: str = Me):
        return guard(svc.start_experiment, me, body.fixes)

    @app.post("/api/experiments/{xid}/stop")
    def stop(xid: str, me: str = Me):
        guard(svc.stop_experiment, me, xid)
        return {"id": xid, "stopped": True}

    @app.get("/api/alerts")
    def alerts(me: str = Me):
        read(me)
        return svc.s.list("alert")

    @app.get("/api/shipped")
    def shipped(me: str = Me):
        read(me)
        return svc.s.list("shipped")

    @app.post("/api/worker/run")
    def run_worker(me: str = Me):
        read(me, "crawl.run")
        return svc.jobs.run_due()

    @app.get("/api/jobs")
    def jobs(me: str = Me):
        read(me, "ops.read")
        return svc.jobs.list(limit=200)

    @app.get("/api/errors")
    def errors(me: str = Me):
        read(me, "ops.read")
        return svc.jobs.list("dead")

    @app.post("/api/errors/{job_id}/{what}")
    def error_action(job_id: int, what: str, me: str = Me):
        if what not in ("retry", "drop"):
            raise HTTPException(404, "Use retry or drop.")
        guard(svc.error_action, me, job_id, what)
        return svc.jobs.get(job_id)

    @app.put("/api/settings/{k}")
    def setting(k: str, body: Value, me: str = Me):
        guard(svc.update_setting, me, k, body.value)
        return {"key": k, "value": svc.s.setting(k)}

    @app.get("/api/audit")
    def audit(me: str = Me):
        read(me, "ops.read")
        return {"entries": svc.audit.entries(limit=200), "verify": svc.audit.verify()}

    @app.get("/api/integrations")
    def integrations(me: str = Me):
        read(me, "ops.read")
        return svc.integrations()

    @app.get("/api/logs")
    def logs(me: str = Me):
        read(me, "ops.read")
        return list(RECENT)

    checked = {"at": None, "audit": None}

    @app.get("/api/health")
    def health():
        if checked["at"] is None or time.monotonic() - checked["at"] > 60:  # open to anyone, so the full chain is not re-read each time
            checked.update(at=time.monotonic(), audit=svc.audit.verify())
        return {"ok": True, "jobs": svc.jobs.counts(), "audit": checked["audit"]}

    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    @app.get("/readyz")
    def readyz():
        try:
            svc.s.x("SELECT 1").fetchone()
            up = worker is None or worker.alive()
        except Exception:  # noqa: BLE001
            up = False
        return JSONResponse({"ok": up}, 200 if up else 503)

    return app


def _service():
    import sys

    from .platform.logs import setup
    from .platform.store import Store
    spec, demo = os.environ.get("SIGHTLINE_TOKENS", "").strip(), os.environ.get("SIGHTLINE_DEMO_USERS") == "1"
    if not spec and not demo:
        raise SystemExit("Set SIGHTLINE_TOKENS (python -m sightline token maya), or SIGHTLINE_DEMO_USERS=1 to try it locally without sign-in.")
    tokens = Tokens(spec, USERS) if spec else None
    setup(stream=sys.stdout)
    svc = demo_service(Store(os.environ.get("SIGHTLINE_DB", "var/service.db")))
    return make_app(svc, tokens, Worker(svc))


app = _service() if FastAPI and os.environ.get("SIGHTLINE_SERVICE") == "1" else None
