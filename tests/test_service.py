import pytest

from sightline import service as S
from sightline.platform.adapters import Mock
from sightline.platform.auth import Forbidden
from sightline.platform.store import Store
from sightline.site import FakeWeb


@pytest.fixture(scope="module")
def run():
    return S.demo_run()


def make():
    clock = [float(S.T0)]
    svc = S.Service(FakeWeb(), Store(clock=lambda: clock[0]), {k: Mock(k) for k in S.ENV})
    return svc, clock


def drain(svc, clock, minutes):
    for _ in range(minutes):
        svc.jobs.run_due()
        clock[0] += 60
    svc.jobs.run_due()


def approve_all(svc, fid):
    for role in svc.fixes[fid]["approvals"]:
        svc.approve({"seo": "maya", "web": "owen"}[role], fid)


def test_every_fix_ships_once_and_holds(run):
    shipped = run.s.list("shipped")
    assert len(shipped) == len([f for f in run.base["fixes"] if not f["ticket"]])
    assert {s["_status"] for s in shipped} == {"holding"}
    keys = [c["key"] for c in run.board.wp.calls]
    assert len(keys) == len(set(keys))


def test_wordpress_502_and_perplexity_429_retry(run):
    jobs = run.jobs.list(limit=300)
    retried = sorted(j["kind"] for j in jobs if j["attempts"] > 1)
    assert retried == ["answers.poll", "fix.ship"]
    assert all(j["status"] == "done" for j in jobs)


def test_verification_crawl_an_hour_after_shipping(run):
    c = run.s.list("crawl")
    assert [x["reason"] for x in c[:2]] == ["baseline", "verify"]
    assert c[0]["health"] == 41 and c[1]["health"] == 87 and c[1]["at"] == "Thu 3 Dec 16:00"


def test_drift_alert_raised_and_closed_the_same_morning(run):
    a = run.s.get("alert", "A-noindex:/security")
    assert a["_status"] == "resolved" and a["raised_at"] == "Mon 14 Dec 06:00" and a["resolved_at"] == "Mon 14 Dec 09:30"
    assert "plugin update" in a["change"] and a["at_risk"] == ["q8:google_aio", "q8:claude"]
    assert any("noindex on /security" in c["text"] for c in run.adapters["Slack"].calls)


def test_answers_come_back_as_each_assistant_rereads(run):
    sh = run.share()
    assert sum(sh["3 Dec"].values()) == 10 and sh["7 Dec"] == sh["3 Dec"]
    assert sh["14 Dec"]["chatgpt"] == 6 and sh["14 Dec"]["google_aio"] == 4  # Google re-reads later
    assert sum(sh["21 Dec"].values()) == 24
    q8 = [c for c in run.last_cells() if c["q"] == "q8" and c["engine"] == "claude"][0]
    assert q8["status"] == "cited"  # the drift was fixed before Claude re-read the page


def test_tickets_stay_open_and_explain_what_is_left(run):
    left = [c for c in run.last_cells() if c["status"] != "cited"]
    assert {c["q"] for c in left} == {"q3", "q7"}
    assert run.board.state["T-compare"]["assignee"] == "writer"


def test_refusals_are_audited(run):
    refused = [(e["actor"], e["target"]) for e in run.audit.entries(limit=500) if e["action"] == "refused"]
    assert ("dana", "fix.approve") in refused and ("dana", "fix.ship") in refused
    assert ("maya", "fix.ship") in refused and ("maya", "settings.edit") in refused
    assert run.audit.verify()["ok"]


def test_robots_change_needs_the_web_lead():
    svc, clock = make()
    svc.approve("maya", "F-robots")
    with pytest.raises(Forbidden, match="web lead"):
        svc.ship("maya", "F-robots")
    svc.approve("owen", "F-robots")
    assert svc.ship("maya", "F-robots")["status"] == "queued"
    assert svc.ship("owen", "F-robots")["duplicate"]


def test_a_page_changed_since_the_audit_is_not_shipped():
    svc, clock = make()
    approve_all(svc, "F-title-invoice-template")
    svc.web.routes["/blog/invoice-template"] = (200, {"content-type": "text/html"}, "<html><head><title>Rewritten</title></head><body>new</body></html>")
    svc.ship("maya", "F-title-invoice-template")
    drain(svc, clock, 2)
    j = [x for x in svc.jobs.list() if x["kind"] == "fix.ship"][0]
    assert j["status"] == "dead" and j["attempts"] == 1 and "re-crawl" in j["last_error"]
    assert svc.s.get("shipped", "F-title-invoice-template") is None


def test_regressed_fix_alerts():
    svc, clock = make()
    approve_all(svc, "F-noindex")
    svc.ship("owen", "F-noindex")
    drain(svc, clock, 70)
    assert svc.s.get("shipped", "F-noindex")["_status"] == "holding"
    st, hd, body = svc.web.routes["/pricing"]
    svc.web.routes["/pricing"] = (st, hd, body.replace("<title>", '<meta name="robots" content="noindex"><title>', 1))
    svc.run_crawl("owen", "manual")
    drain(svc, clock, 2)
    assert svc.s.get("shipped", "F-noindex")["_status"] == "regressed"


def test_weekly_crawl_once_per_day():
    svc, clock = make()
    assert not svc.run_crawl(None, "weekly")["duplicate"]
    assert svc.run_crawl(None, "weekly")["duplicate"]


@pytest.mark.parametrize("user,fn,args", [
    ("dana", "run_crawl", ("manual",)), ("dana", "approve", ("F-llms",)), ("iris", "approve", ("F-llms",)),
    ("owen", "assign", ("T-compare", "writer")), ("maya", "error_action", (1, "retry")),
    ("owen", "update_setting", ("crawl_hour", 4)), ("nobody", "poll_answers", ()),
])
def test_roles(user, fn, args):
    svc, _ = make()
    with pytest.raises(Forbidden):
        getattr(svc, fn)(user, *args)


def test_api():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from sightline.api import make_app
    svc, clock = make()
    c = TestClient(make_app(svc))
    assert c.get("/api/fixes", headers={"X-User": "nobody"}).status_code == 403
    assert len(c.get("/api/fixes", headers={"X-User": "dana"}).json()) == 20
    assert c.post("/api/fixes/F-robots/approve", headers={"X-User": "dana"}).status_code == 403
    assert c.post("/api/fixes/F-robots/approve", headers={"X-User": "maya"}).json()["ready"] is False
    assert c.post("/api/fixes/F-robots/ship", headers={"X-User": "maya"}).status_code == 403
    assert c.post("/api/fixes/F-robots/approve", headers={"X-User": "owen"}).json()["ready"] is True
    assert c.post("/api/fixes/F-robots/ship", headers={"X-User": "owen"}).json()["status"] == "queued"
    assert c.post("/api/fixes/F-nope/ship", headers={"X-User": "owen"}).status_code == 404
    assert c.post("/api/fixes/F-llms/reject", json={"reason": "no"}, headers={"X-User": "maya"}).status_code == 409
    assert c.post("/api/crawls", json={"reason": "manual"}, headers={"X-User": "owen"}).status_code == 202
    c.post("/api/worker/run", headers={"X-User": "owen"})
    assert c.get("/api/shipped", headers={"X-User": "dana"}).json()[0]["id"] == "F-robots"
    assert c.get("/api/health").json()["audit"]["ok"]
