"""The service API (FastAPI). X-User stands in for your SSO.

    pip install "fastapi<0.130" "uvicorn<0.40"
    SIGHTLINE_SERVICE=1 SIGHTLINE_DB=var/service.db uvicorn sightline.api:app --port 8000

    GET  /api/fixes                              every fix with its approvals and state
    POST /api/fixes/{id}/approve|ship            approvals by role; ship queues one WordPress job
    POST /api/fixes/{id}/reject {reason}
    POST /api/tickets/{id}/assign {to}           SEO lead only
    POST /api/crawls {reason}                    queue a crawl now (it also runs weekly)
    POST /api/answers/poll                       ask every assistant the buyer questions again
    GET  /api/crawls, /api/answers, /api/share, /api/alerts, /api/shipped
    GET  /api/jobs, /api/errors, /api/audit, /api/logs, /api/health
    POST /api/errors/{job}/retry|drop, PUT /api/settings/{key}, POST /api/worker/run
"""
from __future__ import annotations

import os

try:
    from fastapi import Body, FastAPI, Header, HTTPException
except ImportError:  # pragma: no cover
    FastAPI = None

from .platform.auth import Forbidden
from .service import Service


def make_app(svc):
    from .platform.logs import RECENT

    app = FastAPI(title="Sightline", version="2.0")

    def guard(fn, *a):
        try:
            return fn(*a)
        except (Forbidden, PermissionError) as e:
            raise HTTPException(403, str(e))
        except KeyError:
            raise HTTPException(404, "Not found.")
        except ValueError as e:
            raise HTTPException(409, str(e))

    def read(who):
        guard(svc.roles.require, who, "read")

    @app.get("/api/fixes")
    def fixes(x_user: str = Header(...)):
        read(x_user)
        return [{"id": f["id"], "title": f["title"], "kind": f["kind"], "ticket": f["ticket"], "approvals": f["approvals"],
                 **svc.board.state[f["id"]]} for f in svc.base["fixes"]]

    @app.post("/api/fixes/{fid}/reject")
    def reject(fid: str, body: dict = Body(...), x_user: str = Header(...)):
        guard(svc.reject, x_user, fid, body.get("reason", ""))
        return svc.board.state[fid]

    @app.post("/api/fixes/{fid}/{what}")
    def act(fid: str, what: str, x_user: str = Header(...)):
        if what not in ("approve", "ship"):
            raise HTTPException(404, "Use approve or ship.")
        if fid not in svc.fixes:
            raise HTTPException(404, "Not found.")
        return guard(getattr(svc, what), x_user, fid)

    @app.post("/api/tickets/{fid}/assign")
    def assign(fid: str, body: dict = Body(...), x_user: str = Header(...)):
        guard(svc.assign, x_user, fid, body.get("to", ""))
        return svc.board.state[fid]

    @app.post("/api/crawls", status_code=202)
    def crawl(body: dict = Body(default={}), x_user: str = Header(...)):
        return guard(svc.run_crawl, x_user, body.get("reason", "manual"))

    @app.get("/api/crawls")
    def crawls(x_user: str = Header(...)):
        read(x_user)
        return [{k: v for k, v in c.items() if k != "fingerprints"} for c in svc.s.list("crawl")]

    @app.post("/api/answers/poll", status_code=202)
    def poll(x_user: str = Header(...)):
        return {"jobs": guard(svc.poll_answers, x_user)}

    @app.get("/api/answers")
    def answers(x_user: str = Header(...)):
        read(x_user)
        return svc.last_cells()

    @app.get("/api/share")
    def share(x_user: str = Header(...)):
        read(x_user)
        return svc.share()

    @app.get("/api/alerts")
    def alerts(x_user: str = Header(...)):
        read(x_user)
        return svc.s.list("alert")

    @app.get("/api/shipped")
    def shipped(x_user: str = Header(...)):
        read(x_user)
        return svc.s.list("shipped")

    @app.post("/api/worker/run")
    def worker(x_user: str = Header(...)):
        read(x_user)
        return svc.jobs.run_due()

    @app.get("/api/jobs")
    def jobs(x_user: str = Header(...)):
        read(x_user)
        return svc.jobs.list(limit=200)

    @app.get("/api/errors")
    def errors(x_user: str = Header(...)):
        read(x_user)
        return svc.jobs.list("dead")

    @app.post("/api/errors/{job_id}/{what}")
    def error_action(job_id: int, what: str, x_user: str = Header(...)):
        if what not in ("retry", "drop"):
            raise HTTPException(404, "Use retry or drop.")
        guard(svc.error_action, x_user, job_id, what)
        return svc.jobs.get(job_id)

    @app.put("/api/settings/{k}")
    def setting(k: str, body: dict = Body(...), x_user: str = Header(...)):
        guard(svc.update_setting, x_user, k, body.get("value"))
        return {"key": k, "value": svc.s.setting(k)}

    @app.get("/api/audit")
    def audit(x_user: str = Header(...)):
        read(x_user)
        return {"entries": svc.audit.entries(limit=200), "verify": svc.audit.verify()}

    @app.get("/api/logs")
    def logs(x_user: str = Header(...)):
        read(x_user)
        return list(RECENT)

    @app.get("/api/health")
    def health():
        return {"ok": True, "jobs": svc.jobs.counts(), "audit": svc.audit.verify(), "integrations": svc.integrations()}

    return app


def _service():
    from .platform.logs import setup
    from .platform.store import Store
    setup()
    os.makedirs("var", exist_ok=True)
    return make_app(Service(store=Store(os.environ.get("SIGHTLINE_DB", "var/service.db"))))


app = _service() if FastAPI and os.environ.get("SIGHTLINE_SERVICE") == "1" else None
