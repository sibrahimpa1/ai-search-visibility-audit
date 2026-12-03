import pytest

from sightline import answers as A, audit, checks, crawl as C, evals, fixes as F, review as R
from sightline.site import CONTROL, FakeWeb, ORIGIN, PLANTED


@pytest.fixture(scope="module")
def res():
    return audit.run()


def test_robots_groups_share_rules():
    g = C.robots_rules("User-agent: *\nDisallow: /app/\n\nUser-agent: GPTBot\nUser-agent: PerplexityBot\nDisallow: /\n")
    assert not C.allowed(g, "GPTBot", "/") and not C.allowed(g, "PerplexityBot", "/pricing")
    assert C.allowed(g, "ClaudeBot", "/") and not C.allowed(g, "ClaudeBot", "/app/x")


def test_robots_longest_rule_wins():
    g = C.robots_rules("User-agent: *\nDisallow: /blog/\nAllow: /blog/public/\n")
    assert C.allowed(g, "x", "/blog/public/a") and not C.allowed(g, "x", "/blog/private")


def test_redirect_chain_recorded_hop_by_hop(res):
    r = res["crawl"]["pages"]["/old-pricing"]
    assert [h["status"] for h in r["chain"]] == [301, 302] and r["final"] == "/pricing"


def test_redirect_loop_is_detected():
    w = FakeWeb()
    w.routes["/a"] = (301, {"location": ORIGIN + "/b"}, "")
    w.routes["/b"] = (301, {"location": ORIGIN + "/a"}, "")
    st, hd, body = w.routes["/about"]
    w.routes["/about"] = (st, hd, body.replace("</main>", '<a href="/a">x</a></main>'))
    c = C.crawl(w, ORIGIN)
    assert c["pages"]["/a"]["status"] == "loop"


def test_every_planted_fault_found_and_nothing_else(res):
    got = {(f["rule"], f["path"]) for f in res["findings"]}
    assert got == set(PLANTED)


def test_control_pages_are_clean(res):
    assert not [f for f in res["findings"] if f["path"] in CONTROL]


def test_template_faults_group_into_one_cause(res):
    tags = [g for g in res["causes"] if g["id"] == "missing_description:/blog/tag/*"]
    assert len(tags) == 1 and len(tags[0]["paths"]) == 2
    dup = [g for g in res["causes"] if g["rule"] == "duplicate_title"]
    assert sorted(len(g["paths"]) for g in dup) == [2, 3]


def test_schema_problems():
    assert checks.schema_problems('{"@type": "Article", "headline": "x"}') == ["Article is missing datePublished", "Article is missing author"]
    assert checks.schema_problems("{,}")[0].startswith("not valid JSON")


def test_price_conflict_names_both_prices(res):
    f = next(f for f in res["findings"] if f["rule"] == "conflicting_facts")
    assert "$19/month here, $24/month on /pricing" in f["evidence"]


def test_answer_claims_and_status(res):
    assert A.claims("Team $19/month and SOC 2 Type II") == {"price_team": 19, "soc2": "Type II"}
    cell = next(c for c in res["cells"] if c["q"] == "q2" and c["engine"] == "google_aio")
    assert cell["status"] == "wrong" and {k["rule"] for k in cell["causes"]} >= {"noindex", "conflicting_facts"}
    assert next(c for c in res["cells"] if c["q"] == "q2" and c["engine"] == "claude")["status"] == "cited"


def test_visibility_counts_only_correct_citations(res):
    assert res["visibility"] == round(100 * sum(c["status"] == "cited" for c in res["cells"]) / len(res["cells"]))


def test_each_fix_is_proved_by_recrawl(res):
    fx = {f["id"]: f for f in res["fixes"]}
    assert ("blocked_ai_crawler", "/robots.txt") in fx["F-robots"]["resolves"]
    assert set(fx["F-hero-features"]["resolves"]) == {("lcp_lazy", "/features"), ("image_dimensions", "/features"), ("page_weight", "/features")}
    assert all(not f["introduces"] for f in res["fixes"])


def test_all_fixes_leave_only_the_tickets(res):
    assert {(f["rule"], f["path"]) for f in res["after"]["findings"]} == {("js_only", "/features/expenses"), ("thin_content", "/integrations/xero")}
    assert res["after"]["health"] > res["health"]


def test_robots_fix_keeps_private_paths_blocked(res):
    new = next(f for f in res["fixes"] if f["id"] == "F-robots")["after"]
    g = C.robots_rules(new)
    assert C.allowed(g, "GPTBot", "/") and not C.allowed(g, "GPTBot", "/app/x")


def test_held_back_draft_replaced_by_code(res):
    sec = next(f for f in res["fixes"] if f["id"] == "F-desc-security")
    assert sec["source"] == "code" and "Type I report" in sec["after"] and sec["draft"]["problems"]


def test_draft_numbers_must_exist_on_site():
    assert F.check_draft("brief", "It syncs every 15 minutes.", "plans from $12") == ["the number 15 isn't on the site"]
    assert F.check_draft("brief", "Plans from $12.", "plans from $12/month") == []


def test_llms_txt_lists_only_indexable_pages(res):
    t = res["after"]["llms_txt"]
    assert "/pricing-2023" not in t and "/careers" not in t and "Recurring Invoices" in t


def test_two_keys_for_risky_changes(res):
    b = R.Board(FakeWeb(), res["fixes"])
    b.approve("F-noindex", "maya")
    with pytest.raises(PermissionError):
        b.ship("F-noindex", "maya")
    b.approve("F-noindex", "owen")
    out = b.ship("F-noindex", "owen")
    assert out["status"] == "shipped" and b.wp.calls[0]["body"] == {"meta": {"_yoast_wpseo_meta-robots-noindex": "0"}}
    assert "noindex" not in b.web.routes["/pricing"][2]


def test_web_lead_cannot_approve_content(res):
    b = R.Board(FakeWeb(), res["fixes"])
    with pytest.raises(PermissionError):
        b.approve("F-schema-faq", "owen")


def test_redirect_payloads(res):
    fx = next(f for f in res["fixes"] if f["id"] == "F-chain-old-pricing")
    calls = R.payloads(fx)
    assert [c[2]["url"] for c in calls] == ["/old-pricing", "/plans"] and all(c[2]["action_data"]["url"] == "/pricing" for c in calls)


def test_stale_page_refused(res):
    b = R.Board(FakeWeb(), res["fixes"])
    st, hd, body = b.web.routes["/faq"]
    b.web.routes["/faq"] = (st, hd, body.replace("FAQPage", "WebPage"))
    b.approve("F-schema-faq", "maya")
    with pytest.raises(ValueError):
        b.ship("F-schema-faq", "maya")


def test_expected_cells_need_every_cause_fixed(res):
    every = {k for f in res["fixes"] for k in f["resolves"]}
    exp = audit.expected_cells(res["cells"], every)
    by = {(c["q"], c["engine"]): e for c, e in zip(res["cells"], exp)}
    assert by[("q1", "chatgpt")] and not by[("q3", "claude")] and not by[("q7", "google_aio")]


def test_evals_pass():
    assert evals.run()["ok"]
