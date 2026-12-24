"""One test per fault found in the security and reliability review, so none of them comes back."""
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from sightline import checks, crawl as C, service as S
from sightline.platform import netguard
from sightline.platform.adapters import Mock
from sightline.platform.audit import Audit
from sightline.platform.auth import Tokens, new_token
from sightline.platform.jobs import Jobs
from sightline.platform.store import Store
from sightline.site import FakeWeb


def make(path=":memory:", clock=None, web=None):
    clock = clock or [float(S.T0)]
    return S.Service(web or FakeWeb(), Store(path, clock=lambda: clock[0]), {k: Mock(k) for k in S.ENV}), clock


def drain(svc, clock, minutes):
    for _ in range(minutes):
        svc.jobs.run_due()
        clock[0] += 60
    svc.jobs.run_due()


def approve(svc, fid):
    for role in svc.fixes[fid]["approvals"]:
        svc.approve({"seo": "maya", "web": "owen"}[role], fid)


# ------------------------------------------------------------------ the crawler and hostile sites
class Pages:
    def __init__(self, pages):
        self.pages, self.seen = pages, []

    def get(self, url, ua=None):
        self.seen.append(url)
        return self.pages.get(url, (404, {}, ""))

    def head_size(self, url):
        return 0


HTML = {"content-type": "text/html"}


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://example.com/x", "gopher://x/", "http://user:pw@example.com/", "http:///x"])
def test_only_plain_web_urls_are_fetched(url):
    with pytest.raises(netguard.Blocked):
        netguard.fetch("GET", url)
    assert C.HttpWeb().get(url) == (0, {}, "")


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.8", "169.254.169.254", "192.168.1.1", "0.0.0.0", "100.64.0.1", "::1", "fe80::1", "fc00::1",
                                "::ffff:169.254.169.254", "64:ff9b::a00:1", "224.0.0.1"])
def test_private_addresses_are_not_public(ip):
    assert not netguard.is_public(ip)


def test_a_host_with_one_private_address_is_blocked(monkeypatch):
    rows = [(2, 1, 6, "", ("93.184.216.34", 80)), (2, 1, 6, "", ("10.0.0.5", 80))]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: rows)
    with pytest.raises(netguard.Blocked):
        netguard.fetch("GET", "http://rebind.example/")


def test_the_checked_address_is_the_one_connected_to(monkeypatch):
    seen = []
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 80))])

    def connect(addr, timeout=None):
        seen.append(addr)
        raise OSError("stop here")
    monkeypatch.setattr(socket, "create_connection", connect)
    assert C.HttpWeb().get("http://site.example/")[0] == 0 and seen == [("93.184.216.34", 80)]


def test_redirect_to_another_site_is_recorded_not_followed():
    w = Pages({"https://a.example/": (200, HTML, '<a href="/r">r</a>'), "https://a.example/r": (302, {"location": "file:///etc/passwd"}, "")})
    c = C.crawl(w, "https://a.example")
    assert c["pages"]["/r"]["status"] == "external" and c["pages"]["/r"]["final"] == "file:///etc/passwd"
    assert not [u for u in w.seen if not u.startswith("https://a.example/")]


def test_a_lookalike_domain_is_not_part_of_the_site():
    w = Pages({"https://a.example/": (200, HTML, '<a href="https://a.example.evil.test/x">x</a><a href="http://[bad">y</a>')})
    assert list(C.crawl(w, "https://a.example")["pages"]) == ["/"]


def test_real_http_redirects_sizes_and_dead_pages():
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/big":
                self.send_response(200)
                self.end_headers()
                try:
                    self.wfile.write(b"x" * 5_000_000)
                except OSError:
                    pass
            elif self.path == "/gone":
                self.connection.close()
            else:
                self.send_response(301)
                self.send_header("Location", "/big")
                self.end_headers()

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    try:
        assert C.HttpWeb().get(base + "/big")[0] == 0  # private address
        w = C.HttpWeb(allow_private=True)
        assert w.get(base + "/r")[0] == 301  # returned, not followed
        assert len(w.get(base + "/big")[2]) == 3_000_000
        assert w.get(base + "/gone")[0] == 0
    finally:
        srv.shutdown()


def test_robots_wildcards_and_ties():
    g = C.robots_rules("User-agent: *\nDisallow: /*.pdf$\nDisallow: /search*sort=\nDisallow: /a\nAllow: /a\n")
    assert not C.allowed(g, "x", "/files/a.pdf") and C.allowed(g, "x", "/files/a.pdf?x=1")
    assert not C.allowed(g, "x", "/search?q=1&sort=up") and C.allowed(g, "x", "/search?q=1")
    assert C.allowed(g, "x", "/a")


def test_structured_data_in_the_shapes_real_sites_use():
    assert checks.schema_problems('{"@graph": [{"@type": ["Organization", "Brand"], "name": "x"}]}') == ["Organization is missing url"]
    assert checks.schema_problems("[" * 200_000) and checks.schema_problems('[1, null, {"@type": 5}]') == []


def test_noindex_sent_as_a_header_is_seen():
    w = FakeWeb()
    st, hd, body = w.routes["/faq"]
    w.routes["/faq"] = (st, dict(hd, **{"x-robots-tag": "noindex"}), body)
    assert ("noindex", "/faq") in {(f["rule"], f["path"]) for f in checks.run(C.crawl(w, S.ORIGIN))}


# ------------------------------------------------------------------ jobs
def test_a_job_whose_worker_died_is_claimed_again(tmp_path):
    clock = [1000.0]
    s = Store(str(tmp_path / "j.db"), clock=lambda: clock[0])
    j = Jobs(s, Audit(s), lease=60)
    runs = []
    j.handler("work")(lambda p, job: runs.append(job["attempts"]))
    j.enqueue("work", {}, max_attempts=2)
    assert j._claim()["attempts"] == 1  # the worker dies here
    assert j.run_due() == []
    clock[0] += 61
    assert j.run_due()[0]["status"] == "done" and runs == [2]


def test_a_job_that_keeps_killing_its_worker_is_parked():
    clock = [1000.0]
    s = Store(clock=lambda: clock[0])
    j = Jobs(s, Audit(s), lease=60)
    j.handler("work")(lambda p, job: None)
    j.enqueue("work", {}, max_attempts=2)
    for _ in range(2):
        j._claim()
        clock[0] += 61
    assert j.run_due() == [] and j.list("dead")[0]["last_error"] == "the worker stopped before the job finished"


def test_a_worker_that_lost_its_lease_cannot_overwrite_the_result():
    clock = [1000.0]
    s = Store(clock=lambda: clock[0])
    j = Jobs(s, lease=60)

    @j.handler("work")
    def work(p, job):
        if job["attempts"] == 1:
            clock[0] += 61
            j.run_due()
            return "late"
        return "on time"
    j.enqueue("work", {})
    assert j.run_due()[-1]["status"] == "superseded" and j.get(1)["result"] == "on time"


def test_two_workers_on_one_database_never_take_the_same_job(tmp_path):
    path, seen, lock = str(tmp_path / "j.db"), [], threading.Lock()
    stores = [Store(path), Store(path)]
    queues = [Jobs(s, Audit(s)) for s in stores]
    for q in queues:
        q.handler("n")(lambda p, job: (lock.acquire(), seen.append(p["n"]), lock.release()) and None)
    for n in range(60):
        queues[0].enqueue("n", {"n": n}, key=f"n:{n}")
    ts = [threading.Thread(target=q.run_due) for q in queues]
    [t.start() for t in ts], [t.join() for t in ts]
    assert sorted(seen) == list(range(60))


def test_audit_chain_holds_with_two_writers(tmp_path):
    path = str(tmp_path / "a.db")
    logs = [Audit(Store(path)), Audit(Store(path))]
    ts = [threading.Thread(target=lambda a=a: [a.record("u", "act", str(i)) for i in range(40)]) for a in logs]
    [t.start() for t in ts], [t.join() for t in ts]
    assert logs[0].verify()["ok"] and len(logs[0].entries(limit=100)) == 80


def test_an_older_database_gets_the_new_column(tmp_path):
    import sqlite3
    path = str(tmp_path / "old.db")
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE jobs (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, payload TEXT NOT NULL, idempotency_key TEXT UNIQUE,
        status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL DEFAULT 4, run_after REAL NOT NULL, last_error TEXT,
        result TEXT, created_at REAL NOT NULL, finished_at REAL)""")
    db.commit(), db.close()
    j = Jobs(Store(path))
    j.handler("x")(lambda p, job: 1)
    j.enqueue("x", {})
    assert j.run_due()[0]["status"] == "done"


# ------------------------------------------------------------------ the service
def test_approvals_and_shipped_fixes_survive_a_restart(tmp_path):
    path = str(tmp_path / "s.db")
    svc, clock = make(path)
    svc.approve("maya", "F-robots")
    approve(svc, "F-noindex")
    svc.ship("owen", "F-noindex")
    drain(svc, clock, 2)
    svc.s.close()
    again, clock = make(path, clock)
    assert again.board.state["F-robots"]["approved_by"] == {"seo": "maya"}
    assert again.board.state["F-noindex"]["shipped"] and "noindex" not in again.web.routes["/pricing"][2]
    drain(again, clock, 70)
    assert again.s.get("shipped", "F-noindex")["_status"] == "holding"


def test_a_restart_in_the_middle_of_a_fix_sends_no_call_twice(tmp_path):
    path = str(tmp_path / "s.db")
    svc, clock = make(path)
    approve(svc, "F-chain-old-pricing")
    svc.ship("owen", "F-chain-old-pricing")
    wp, sent = svc.adapters["WordPress"], []

    class Killed(BaseException):
        pass

    def die_on_second(**kw):
        sent.append(kw["key"])
        if len(sent) == 2:
            raise Killed()
    wp.responses["request"] = die_on_second
    with pytest.raises(Killed):
        svc.jobs.run_due()
    svc.s.close()
    clock[0] += 400  # past the lease
    again, clock = make(path, clock)
    drain(again, clock, 2)
    after = [c["key"] for c in again.adapters["WordPress"].calls]
    assert again.s.get("shipped", "F-chain-old-pricing") and after == [sent[1]]  # the first call is not repeated


def test_the_same_date_next_year_is_a_new_week():
    svc, clock = make()
    assert not svc.run_crawl(None, "weekly")["duplicate"]
    first = svc.poll_answers(None)
    clock[0] += 365 * 86400
    assert not svc.run_crawl(None, "weekly")["duplicate"]
    assert not set(first) & set(svc.poll_answers(None))


def test_every_shipped_fix_gets_a_verification_crawl_after_it():
    svc, clock = make()
    svc.update_setting("iris", "verify_after_min", 10)
    for fid in ("F-schema-faq", "F-title-invoice-template"):
        approve(svc, fid)
        svc.ship("maya", fid)
        drain(svc, clock, 15)  # both inside one clock hour
        assert svc.s.get("shipped", fid)["_status"] == "holding"


def test_crawl_history_keeps_growing_past_the_list_limit():
    svc, clock = make()
    for i in range(505):
        svc.s.put("crawl", f"C-{i + 1:02d}", {"id": f"C-{i + 1:02d}", "fingerprints": []})
    svc.run_crawl(None, "weekly")
    svc.jobs.run_due()
    assert svc.s.last("crawl")["id"] == "C-506" and svc.s.total("crawl") == 506


@pytest.mark.parametrize("k,v", [("verify_after_min", "soon"), ("verify_after_min", True), ("crawl_hour", 24), ("crawl_weekday", "Moonday"),
                                 ("alert_channel", "#x y"), ("alert_rules", ["nope"]), ("alert_rules", None)])
def test_settings_are_checked_before_they_are_saved(k, v):
    svc, _ = make()
    with pytest.raises(ValueError):
        svc.update_setting("iris", k, v)
    assert svc.s.setting(k) == S.DEFAULT_SETTINGS[k]


def test_shipped_and_rejected_fixes_cannot_change_state_by_the_back_door():
    svc, clock = make()
    approve(svc, "F-schema-faq")
    svc.reject("maya", "F-schema-faq", "schema plugin does this")
    with pytest.raises(ValueError, match="reopen"):
        svc.approve("maya", "F-schema-faq")
    svc.reopen("maya", "F-schema-faq")
    assert not svc.board.ready("F-schema-faq")  # the old approval does not come back
    approve(svc, "F-schema-faq")
    svc.ship("maya", "F-schema-faq")
    with pytest.raises(ValueError, match="being shipped"):
        svc.reject("maya", "F-schema-faq", "changed my mind today")
    drain(svc, clock, 2)
    with pytest.raises(ValueError, match="has shipped"):
        svc.reject("maya", "F-schema-faq", "changed my mind today")


def test_a_failed_ship_can_be_tried_again():
    svc, clock = make()
    approve(svc, "F-schema-faq")
    good = svc.web.routes["/faq"]
    svc.web.routes["/faq"] = (200, HTML, "<html><head></head></html>")
    svc.ship("maya", "F-schema-faq")
    drain(svc, clock, 2)
    assert svc.jobs.list("dead")
    svc.web.routes["/faq"] = good
    assert svc.ship("maya", "F-schema-faq")["status"] == "queued"
    drain(svc, clock, 2)
    assert svc.s.get("shipped", "F-schema-faq")


def test_the_schedule_runs_once_on_the_right_day():
    svc, clock = make()  # Thursday 09:00
    svc.tick()
    assert svc.jobs.list() == []
    clock[0] = S.at(7, 6)
    svc.tick(), svc.tick()
    assert [j["kind"] for j in svc.jobs.list()] == ["crawl.run"]
    clock[0] = S.at(7, 12)
    svc.tick(), svc.tick()
    assert sorted(j["kind"] for j in svc.jobs.list()) == ["answers.poll"] * 4 + ["crawl.run"]


# ------------------------------------------------------------------ the API
@pytest.fixture
def api():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from sightline.api import make_app
    svc, clock = make()
    maya, h1 = new_token()
    dana, h2 = new_token()
    return svc, TestClient(make_app(svc, Tokens(f"maya:{h1},dana:{h2}", S.USERS)), raise_server_exceptions=False), maya, dana


def bearer(t):
    return {"Authorization": "Bearer " + t}


def test_the_api_needs_a_token_and_ignores_claimed_names(api):
    svc, c, maya, dana = api
    assert c.get("/api/fixes").status_code == 401
    assert c.get("/api/fixes", headers={"X-User": "maya"}).status_code == 401
    assert c.get("/api/fixes", headers=bearer("sl_wrong")).status_code == 401
    assert c.post("/api/fixes/F-llms/approve", headers=dict(bearer(dana), **{"X-User": "maya"})).status_code == 403
    assert c.post("/api/fixes/F-llms/approve", headers=bearer(maya)).status_code == 200


def test_the_client_sees_results_not_operations(api):
    _, c, maya, dana = api
    for path in ("/api/jobs", "/api/errors", "/api/audit", "/api/logs", "/api/integrations"):
        assert c.get(path, headers=bearer(dana)).status_code == 403, path
        assert c.get(path, headers=bearer(maya)).status_code == 200, path
    assert c.post("/api/worker/run", headers=bearer(dana)).status_code == 403


def test_every_route_but_health_needs_a_caller(api):
    _, c, _, _ = api
    for r in c.app.routes:
        for m in r.methods - {"HEAD", "OPTIONS"}:
            path = r.path.replace("{job_id}", "1").replace("{what}", "retry").replace("{fid}", "F-llms").replace("{k}", "crawl_hour")
            code = c.request(m, path, json={} if m != "GET" else None).status_code
            assert code == (200 if r.path in ("/healthz", "/readyz", "/api/health") else 401), (m, r.path)


def test_bad_bodies_are_refused_not_crashed_on(api):
    _, c, maya, _ = api
    assert c.post("/api/fixes/F-llms/reject", json={"reason": 5}, headers=bearer(maya)).status_code == 422
    assert c.post("/api/fixes/F-llms/reject", content="x" * 70_000, headers=bearer(maya)).status_code == 413
    assert c.post("/api/fixes/F-llms/reject", content=iter([b"x" * 40_000] * 2), headers=bearer(maya)).status_code == 413
    assert c.post("/api/crawls", json={"reason": "../../x"}, headers=bearer(maya)).status_code == 422


def test_errors_give_nothing_away_and_headers_are_set(api, monkeypatch):
    svc, c, maya, _ = api
    monkeypatch.setattr(svc, "share", lambda: 1 / 0)
    r = c.get("/api/share", headers=bearer(maya))
    assert r.status_code == 500 and "division" not in r.text and r.headers["x-content-type-options"] == "nosniff"
    assert "integrations" not in c.get("/api/health").json()


def test_the_server_will_not_start_open(monkeypatch):
    pytest.importorskip("fastapi")
    from sightline import api
    monkeypatch.delenv("SIGHTLINE_TOKENS", raising=False)
    monkeypatch.delenv("SIGHTLINE_DEMO_USERS", raising=False)
    with pytest.raises(SystemExit):
        api._service()
    for bad in ("maya:abc", "nobody:" + "0" * 64, ","):
        with pytest.raises(ValueError):
            Tokens(bad, S.USERS)


def test_worker_runs_and_stops_cleanly(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from sightline.api import Worker, make_app
    svc = S.demo_service(Store(str(tmp_path / "w.db")))
    w = Worker(svc, every=0.01)
    with TestClient(make_app(svc, worker=w)) as c:
        c.post("/api/crawls", headers={"X-User": "maya"})
        for _ in range(300):
            if svc.s.total("crawl"):
                break
            threading.Event().wait(0.02)
        assert svc.s.total("crawl") == 1 and c.get("/readyz").status_code == 200
    assert not w.thread.is_alive()


def test_page_data_cannot_close_the_script():
    from sightline import sitebuild
    out = sitebuild.embed({"x": "</script><!--<script>\u2028"})
    assert "<" not in out and "\u2028" not in out and json.loads(out)["x"] == "</script><!--<script>\u2028"
