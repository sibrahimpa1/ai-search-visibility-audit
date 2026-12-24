"""Repeated sampling, real changes against noise, experiments, the planner, facts and sources."""
import itertools
import math
import random

import pytest

from sightline import answers as A, experiments as X, facts as R, panel as P, plan as PL, service as S, sources as SRC, stats
from sightline.platform.auth import Forbidden
from sightline.story import at, story


@pytest.fixture(scope="module")
def month():
    return story()


def fresh():
    clock = [float(S.T0)]
    from sightline.platform.store import Store
    svc = S.demo_service(Store(clock=lambda: clock[0]))
    return svc, clock


def drain(svc, clock, until):
    while clock[0] < until:
        svc.jobs.run_due()
        clock[0] = min(until, clock[0] + 300)
    svc.jobs.run_due()


# ------------------------------------------------------------------ statistics
def test_fisher_against_known_values():
    assert stats.fisher(3, 4, 1, 4) == pytest.approx(0.4857142857)  # Fisher's tea tasting, two-sided
    assert stats.fisher(1, 10, 11, 14) == pytest.approx(0.0027594562)
    assert stats.fisher(5, 10, 5, 10) == 1.0 and stats.fisher(0, 5, 0, 9) == 1.0


def test_benjamini_hochberg_worked_example():
    ps = [0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205, 0.212, 0.216]
    assert sum(stats.real(ps, 0.05)[0]) == 2
    assert stats.real([0.5, 0.9])[0] == [False, False]


def _aa(weeks=40):
    """Forty weeks in which nothing changes: every answer keeps its state."""
    lost = {c: "lost" if c[0] in ("q3", "q7") else "won" for c in P.CELLS}
    good = {q: {i for i, x in enumerate(b["entries"]) if x["good"]} for q, b in P.BOOK.items()}
    return [{"iso": f"aa-{w}", "ts": w * 7 * 86400.0, "cells": {c: (sum(i in good[c[0]] for i in P.draw(*c, f"aa-{w}", 20, lost[c])), 20) for c in P.CELLS}} for w in range(weeks)]


def test_quiet_weeks_raise_few_alarms_where_a_plain_comparison_raises_many():
    weeks = _aa()
    sigs = {c: [frozenset()] * len(weeks) for c in P.CELLS}
    moved = [P.movement(weeks, sigs, i - 1, i) for i in range(1, len(weeks))]
    alarmed = sum(any(m["real"] for m in w.values()) for w in moved)
    plain = sum(abs(m["delta"]) >= 0.2 for w in moved for m in w.values())
    assert alarmed / len(moved) <= 0.15
    assert plain >= 3 * len(moved)  # three or more answers "moved" by 20 points in a typical quiet week


def test_a_real_change_is_caught():
    weeks, caught = _aa(12), 0
    sigs = {c: [frozenset()] * 13 for c in P.CELLS}
    for c in [c for c in P.CELLS if c[0] in ("q3", "q7")]:
        good = {i for i, x in enumerate(P.BOOK[c[0]]["entries"]) if x["good"]}
        after = {"iso": "z", "ts": 12 * 7 * 86400.0, "cells": dict(weeks[-1]["cells"], **{})}
        after["cells"][c] = (sum(i in good for i in P.draw(*c, "z", 20, "won")), 20)
        caught += P.movement(weeks + [after], sigs, 11, 12)[c]["real"]
    assert caught >= 7  # of 8


def test_the_count_that_would_be_real_is_the_first_one_that_is():
    for up in (True, False):
        k = stats.needed((10, 20), 20, 1.0, up)
        p = [stats.fisher(10, 20, x, 20) for x in (k, k - 1 if up else k + 1)]
        assert p[0] <= 0.01 < p[1]
    assert stats.needed((20, 20), 20, 1.0, up=True) is None


def test_permutation_is_exact_when_it_can_be():
    p, ways = stats.permutation([5.0, 6.0], [1.0, 2.0, 3.0, 4.0], None)
    assert ways == 15 and p == pytest.approx(2 / 15)


# ------------------------------------------------------------------ sampling in the service
def test_every_question_is_asked_many_times_and_every_run_is_counted(month):
    for c in month.last_cells():
        assert c["n"] == 20 == sum(c["counts"].values()) == sum(a["n"] for a in c["answers"])
    assert month.weeks()[-1]["iso"] == "2026-12-21" and len(month.weeks()) == 11


def test_a_poll_that_fails_part_way_does_not_ask_again_for_what_it_has():
    svc, clock = fresh()
    api = svc.adapters["Perplexity"]
    ask, asked = api.responses["ask"], []

    def flaky(**kw):
        asked.append((kw["qid"], kw["run"]))
        if len(asked) == 50:
            raise ConnectionError("reset")
        return ask(**kw)
    api.responses["ask"] = flaky
    svc.poll_answers(None, ["perplexity"])
    drain(svc, clock, clock[0] + 1200)
    assert svc.s.get("poll", "perplexity:2026-12-03")["_status"] == "done"
    assert not [q for q, _ in asked[50:] if q in ("q1", "q2")]  # both were finished before the failure
    assert len(asked) == 8 * 20 + 10


def test_the_month_reads_as_it_should(month):
    since = {(c["q"], c["engine"]): c for c in month.movement("2026-11-02")["cells"]}
    assert since[("q6", "chatgpt")]["real"] and since[("q4", "google_aio")]["real"]
    assert not any(since[(q, "claude")]["real"] for q in ("q1", "q2", "q5", "q6"))  # nothing changed for these
    week = month.movement()["cells"]
    assert [c for c in week if abs(c["delta"]) >= 0.15] and not [c for c in week if c["real"]]


def test_comparing_weeks_checks_its_input(month):
    with pytest.raises(KeyError):
        month.movement("2026-01-01")
    with pytest.raises(ValueError):
        month.movement("2026-12-21", "2026-11-02")


def test_csv_cannot_run_formulas(month):
    assert S.csv_safe("=1+1") == "'=1+1" and S.csv_safe(" @x") == "' @x" and S.csv_safe("\t=1") == "'\t=1" and S.csv_safe(5) == 5
    assert month.answers_csv().count("\n") == 33


# ------------------------------------------------------------------ experiments
def test_the_two_experiments(month):
    worked, nothing = month.experiments()
    assert worked["result"]["verdict"] == "worked" and worked["result"]["low"] > 0.4 and worked["result"]["p"] < 0.01
    assert nothing["result"]["verdict"] == "no effect" and nothing["result"]["low"] < 0 < nothing["result"]["high"]
    assert S.iso(worked["decide"]) == "2026-12-21"


def test_answers_another_change_reached_are_left_out(month):
    out = {(x["q"], x["engine"]): x["why"] for x in month.experiments()[0]["result"]["excluded"]}
    assert {c for c in out if c[0] == "q8"} == {("q8", e) for e in A.ENGINES}  # the other experiment
    assert out[("q4", "claude")] == "depends on the page but was not lost to this"
    # the xero page was hidden and restored before any assistant re-read it, so its answers still count
    assert not [c for c in out if c[0] == "q6"]


def test_no_verdict_before_the_decision_date(month):
    x = dict(month.experiments()[0])
    weeks, site = month.weeks(), month.site_log()
    early = X.analyse(x, weeks[:-1], site, month.bases)
    assert early["verdict"] == "running" and early["effect"] is not None
    assert X.analyse(dict(x, ended=x["started"] + 86400), weeks, site, month.bases)["verdict"] == "stopped"
    later = weeks + [dict(weeks[-1], iso="2026-12-28", ts=weeks[-1]["ts"] + 7 * 86400, cells={c: (0, 20) for c in P.CELLS})]
    assert X.analyse(x, later, site, month.bases)["effect"] == X.analyse(x, weeks, site, month.bases)["effect"]


def test_experiments_with_nothing_behind_them_rarely_claim_something():
    """The same experiment on forty quiet histories: no change was made, so any verdict but 'no effect' is wrong."""
    good = {q: {i for i, x in enumerate(b["entries"]) if x["good"]} for q, b in P.BOOK.items()}
    bases = {c: [] for c in P.CELLS}
    wrong = 0
    for seed in range(40):
        weeks = [{"iso": f"x{seed}-{w}", "ts": w * 7 * 86400.0, "cells": {c: (sum(i in good[c[0]] for i in P.draw(*c, f"x{seed}-{w}", 20, "won")), 20) for c in P.CELLS}} for w in range(10)]
        start = 4 * 7 * 86400.0 + 1
        x = {"id": f"E-{seed}", "keys": ["missing_description:/security"], "started": start, "decide": 8 * 7 * 86400.0, "ended": None,
             "treated": [["q8", e] for e in A.ENGINES]}
        site = [(0.0, {"missing_description:/security"}), (start, set())]
        wrong += X.analyse(x, weeks, site, bases)["verdict"] != "no effect"
    assert wrong <= 4


def test_a_running_experiment_protects_its_answers():
    svc, clock = fresh()
    for d in (3, 7, 14):
        drain(svc, clock, S.at(d, 12))
        svc.poll_answers(None)
    drain(svc, clock, S.at(14, 13))
    for who, fid in (("maya", "F-noindex"), ("owen", "F-noindex"), ("maya", "F-retire-pricing-2023"), ("owen", "F-retire-pricing-2023")):
        svc.approve(who, fid)
    with pytest.raises(ValueError, match="approvals"):
        svc.start_experiment("maya", ["F-desc-security"])
    with pytest.raises(ValueError, match="ticket"):
        svc.start_experiment("maya", ["T-compare"])
    with pytest.raises(Forbidden):
        svc.start_experiment("dana", ["F-noindex"])
    x = svc.start_experiment("maya", ["F-noindex"])
    with pytest.raises(ValueError, match="E-1 is measuring"):
        svc.ship("owen", "F-retire-pricing-2023")  # the same answers depend on it
    assert "F-retire-pricing-2023" in svc.plan(40)["locked"]
    svc.stop_experiment("maya", x["id"])
    assert svc.ship("owen", "F-retire-pricing-2023")["status"] == "queued"
    with pytest.raises(ValueError, match="over"):
        svc.stop_experiment("maya", x["id"])


def test_a_change_no_answer_depends_on_cannot_be_tested(month):
    assert "nothing to measure" in month.design(["F-hreflang"])["problem"]


# ------------------------------------------------------------------ the planner
def _brute(rates, causes, clean, fixes, budget):
    asks, top = {q["id"]: q["asks"] for q in A.QUESTIONS}, 0.0
    for r in range(len(fixes) + 1):
        for combo in itertools.combinations(fixes, r):
            if sum(f["hours"] for f in combo) > budget + 1e-9:
                continue
            gone = {k for f in combo for k in f["clears"]}
            top = max(top, sum(asks[c[0]] * PL.MIX[c[1]] * max(0.0, clean[c[1]] - rates[c][0] / rates[c][1]) for c in P.CELLS if causes[c] and set(causes[c]) <= gone))
    return top


def test_the_plan_is_the_best_there_is():
    rnd = random.Random(4)
    keys = [f"noindex:/{i}" for i in range(7)]
    for _ in range(25):
        causes = {c: rnd.sample(keys, rnd.choice([0, 1, 1, 2, 3])) for c in P.CELLS}
        rates = {c: (rnd.randint(0, 6) if causes[c] else rnd.randint(12, 20), 20) for c in P.CELLS}
        fixes = [{"id": f"F-{i}", "hours": rnd.choice([0.5, 1.0, 2.0, 5.0]), "clears": [k]} for i, k in enumerate(keys)]
        clean, budget = PL.clean_rates(rates, causes), rnd.choice([1, 3, 6])
        got = PL.best(rates, causes, clean, fixes, budget)
        # the planner looks at the sixteen best-paying sets; with seven causes there can be more
        best = _brute(rates, causes, clean, fixes, budget)
        assert got["gain"] <= best + 1e-6 and got["gain"] >= 0.97 * best
        assert got["hours"] <= budget + 1e-9 and got["gain"] == pytest.approx(sum(s["gain"] for s in got["steps"]))


def test_fixes_that_only_pay_together_are_planned_together():
    causes = {c: (["blocked_ai_crawler:/robots.txt", "noindex:/pricing"] if c == ("q2", "chatgpt") else []) for c in P.CELLS}
    rates = {c: ((0, 20) if causes[c] else (16, 20)) for c in P.CELLS}
    fixes = [{"id": "F-a", "hours": 1.0, "clears": ["blocked_ai_crawler:/robots.txt"]}, {"id": "F-b", "hours": 1.0, "clears": ["noindex:/pricing"]}]
    p = PL.best(rates, causes, PL.clean_rates(rates, causes), fixes, 2)
    assert p["steps"][0]["fixes"] == ["F-a", "F-b"] and p["solo"] == {"F-a": 0, "F-b": 0} and p["part"]["F-a"] > 0
    assert PL.best(rates, causes, PL.clean_rates(rates, causes), fixes, 1)["gain"] == 0


def test_the_budget_is_checked(month):
    for bad in (-1, 5000, math.nan, "8"):
        with pytest.raises(ValueError):
            month.plan(bad)


def test_demand_steers_the_plan():
    svc = story()
    asks = dict(svc.s.setting("demand"))
    first = svc.plan(0.5)["steps"][0]["fixes"]
    with pytest.raises(Forbidden):
        svc.update_setting("maya", "demand", asks)
    for bad in ({}, dict(asks, q1=-1), dict(asks, q1=1.5), dict(asks, zz=1)):
        with pytest.raises(ValueError):
            svc.update_setting("iris", "demand", bad)
    svc.update_setting("iris", "demand", dict(asks, q5=0))
    assert svc.plan(0.5)["steps"][0]["fixes"] != first


# ------------------------------------------------------------------ facts and sources
def test_facts_are_read_wherever_they_are_stated(month):
    team = next(f for f in month.facts_report() if f["id"] == "price_team")
    parts = {(s["where"], s["part"]): s["ok"] for s in team["stated"]}
    assert parts[("/pricing", "description")] and parts[("/", "structured data")] and not parts[("/pricing-2023", "text")]
    assert not parts[(SRC.REVIEW, "text")]
    assert 29 not in {s["value"] for s in team["stated"]}  # the competitor's own Team price in the comparison table


def test_a_price_belongs_to_the_nearest_plan():
    text = "Tallyworks costs $19/month for the Team plan, and Starter is $9/month."
    assert {(f, v) for f, v, _ in R.read(text)} == {("price_team", 19), ("price_starter", 9)}
    assert A.claims(text) == {"price_team": 19, "price_starter": 9}


def test_a_wrong_answer_is_traced_to_the_page_that_feeds_it(month):
    wrong = next(f for f in month.facts_report() if f["id"] == "soc2")["wrong"]
    assert wrong[0]["value"] == "Type II" and wrong[0]["from"] == [(SRC.REVIEW, False)] and wrong[0]["cited"]


def test_a_new_value_needs_a_second_person():
    svc, _ = fresh()
    hit = svc.propose_fact("dana", "price_team", 29)
    assert {s["where"] for s in hit["site"]} >= {"/pricing", "/"} and hit["outside"]
    assert svc.facts()["price_team"] == 24  # not yet
    with pytest.raises(Forbidden, match="second person"):
        svc.settle_fact("dana", "price_team", True, 29)
    svc.propose_fact("dana", "price_team", 31)
    with pytest.raises(ValueError, match="changed"):
        svc.settle_fact("maya", "price_team", True, 29)  # what Maya saw is no longer the proposal
    svc.settle_fact("maya", "price_team", True, 31)
    assert svc.facts()["price_team"] == 31
    with pytest.raises(Forbidden):
        svc.propose_fact("owen", "price_team", 40)


@pytest.mark.parametrize("fact,value", [("price_team", "29"), ("price_team", 0), ("price_team", True), ("soc2", "Type III"), ("trial_days", 1000)])
def test_facts_have_types(fact, value):
    with pytest.raises(ValueError):
        R.check(fact, value)


def test_a_correction_goes_out_once_and_closes_when_the_page_is_right():
    svc, clock = fresh()
    draft = svc.correction("dana", SRC.REVIEW)
    assert "$24 a month" in draft["text"] and "Type I:" in draft["text"] and not draft["sent"]
    with pytest.raises(Forbidden):
        svc.correction("dana", SRC.REVIEW, send=True)
    svc.correction("maya", SRC.REVIEW, send=True)
    with pytest.raises(ValueError, match="already open"):
        svc.correction("maya", SRC.REVIEW, send=True)
    svc.outside = dict(svc.outside, **{SRC.REVIEW: "<html><body><p>Tallyworks Team is $24 a month.</p></body></html>"})
    svc.run_crawl("maya", "manual")
    drain(svc, clock, clock[0] + 300)
    assert svc.s.get("correction", SRC.REVIEW)["_status"] == "corrected"


def test_a_corrected_source_stops_feeding_wrong_answers():
    entries = P.BOOK["q8"]["entries"]
    before = {entries[i]["text"] for i in P.draw("q8", "chatgpt", "x", 50, "lost")}
    after = {entries[i]["text"] for i in P.draw("q8", "chatgpt", "x", 50, "lost", [SRC.REVIEW])}
    assert any("Type II " in t for t in before) and not any("Type II " in t for t in after)


def test_sources_say_what_the_cited_page_has_that_ours_lacks(month):
    rows = {r["url"]: r for r in month.cited_sources()}
    ours = rows[SRC.L + "/compare/tallyworks"]["gaps"][0]
    assert ours["q"] == "q3" and ours["page"] is None and all(not f["ours"] for f in ours["features"])
    review = next(g for g in rows[SRC.REVIEW]["gaps"] if g["q"] == "q2")
    assert {f["id"] for f in review["features"] if f["theirs"] and not f["ours"]} >= {"table", "question_heading"}
    assert not next(f for f in review["features"] if f["id"] == "fresh")["theirs"]  # last updated in February 2025


def test_the_api_serves_it_all(month):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from sightline.api import make_app
    c, dana, maya = TestClient(make_app(story())), {"X-User": "dana"}, {"X-User": "maya"}
    assert c.get("/api/movement?since=2026-11-02", headers=dana).json()["until"] == "2026-12-21"
    assert c.get("/api/movement?since=nope", headers=dana).status_code == 404
    assert c.get("/api/answers.csv", headers=dana).headers["content-type"].startswith("text/csv")
    assert c.get("/api/plan?hours=12", headers=dana).json()["steps"] and c.get("/api/plan?hours=nan", headers=dana).status_code == 409
    assert [x["result"]["verdict"] for x in c.get("/api/experiments", headers=dana).json()] == ["worked", "no effect"]
    assert c.get("/api/sources", headers=dana).json()[0]["runs"] > 20
    assert c.post("/api/facts/price_team/propose", json={"value": 29}, headers=dana).json()["site"]
    assert c.post("/api/facts/price_team/confirm", json={"value": 29}, headers=dana).status_code == 403
    assert c.post("/api/facts/price_team/confirm", json={"value": 29}, headers=maya).json()["value"] == 29
    assert c.post("/api/facts/nope/propose", json={"value": 29}, headers=dana).status_code == 404
    assert c.post("/api/corrections", json={"url": "http://169.254.169.254/"}, headers=maya).status_code == 404
    assert c.post("/api/corrections", json={"url": SRC.REVIEW}, headers=maya).json()["sent"]
    d = c.post("/api/experiments/design", json={"fixes": ["F-title-invoice-template"]}, headers=maya).json()
    assert len(d["treated"]) == 2 and d["problem"] is None
    assert c.post("/api/experiments", json={"fixes": ["F-title-invoice-template"]}, headers=maya).status_code == 409  # not approved
    c.post("/api/fixes/F-title-invoice-template/approve", headers=maya)
    assert c.post("/api/experiments", json={"fixes": ["F-title-invoice-template"]}, headers=maya).json()["id"] == "E-3"
    assert c.post("/api/experiments/E-3/stop", headers=dana).status_code == 403
    assert c.post("/api/experiments/E-3/stop", headers=maya).json()["stopped"]


def test_the_story_ends_on_monday_the_21st(month):
    assert at(12, 21, 12) <= month.weeks()[-1]["ts"] < month.s.clock() == at(12, 21, 12, 30)
