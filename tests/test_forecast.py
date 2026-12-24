"""The forecast: what is already decided, what the plan adds, and an honest record of past forecasts."""
import pytest

from sightline import answers as A, checks, evals, forecast as FC, panel as P
from sightline.story import story

HIGH = {r for r, v in checks.RULES.items() if v[0] == "high"}


@pytest.fixture(scope="module")
def svc():
    return story()


def test_four_mondays_with_a_range_for_each_assistant(svc):
    f = svc.forecast()
    assert [w["iso"] for w in f["weeks"]] == ["2026-12-28", "2027-01-04", "2027-01-11", "2027-01-18"]
    for w in f["weeks"]:
        assert set(w["engines"]) == set(A.ENGINES)
        for b in [w["all"], *w["engines"].values()]:
            assert 0 <= b["low"] < b["p"] < b["high"] <= 1


def test_the_plan_pays_only_after_the_assistants_re_read(svc):
    now, plan = svc.forecast()["weeks"], svc.forecast(12)
    assert plan["fixes"] and plan["weeks"][0]["all"] == now[0]["all"]  # nobody has read it a week from the last reading
    assert plan["weeks"][3]["all"]["low"] > now[3]["all"]["p"]
    google = [w["engines"]["google_aio"]["p"] for w in plan["weeks"]]
    assert google[1] == google[0] < google[2]  # it re-reads in fourteen days, the others in seven


def test_a_page_that_broke_drops_before_the_answers_do(svc):
    weeks, site = svc.weeks(), svc.site_log()
    broke = site + [(weeks[-1]["ts"] + 60, set(site[-1][1]) | {"noindex:/security"})]
    was = FC.ahead(weeks, site, svc.bases, svc.base_keys, HIGH)
    f = FC.ahead(weeks, broke, svc.bases, svc.base_keys, HIGH)
    assert f[0]["engines"]["claude"] == was[0]["engines"]["claude"]
    assert f[1]["engines"]["claude"]["p"] < was[1]["engines"]["claude"]["p"] - 0.08


def test_the_record_uses_only_what_was_known_then(svc):
    """Changing the last week changes the grades, never the forecasts that came before it."""
    weeks, site = svc.weeks(), svc.site_log()
    r = FC.record(weeks, site, svc.bases, svc.base_keys, HIGH)
    assert r["made"] + r["overtaken"] == 88 and r["overtaken"] and r["landed"] >= 0.85 * r["made"]
    zero = weeks[:-1] + [dict(weeks[-1], cells={c: (0, 20) for c in P.CELLS})]
    z = FC.record(zero, site, svc.bases, svc.base_keys, HIGH)
    assert z["last"]["p"] == r["last"]["p"] and z["last"]["real"] == 0 and z["landed"] < r["landed"]


def test_ranges_hold_on_histories_they_were_not_built_on():
    landed, made = evals.forecasts()
    assert made > 500 and 0.92 <= landed / made <= 0.99


def test_no_answers_no_forecast_and_bad_hours_are_refused(svc):
    from sightline.platform.store import Store
    from sightline.service import demo_service
    with pytest.raises(ValueError):
        demo_service(Store()).forecast()
    with pytest.raises(ValueError):
        svc.forecast(-1)


def test_the_api_serves_it(svc):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from sightline.api import make_app
    api = TestClient(make_app(svc))
    r = api.get("/api/forecast?hours=12", headers={"X-User": "dana"})
    assert r.status_code == 200 and len(r.json()["weeks"]) == 4
    assert api.get("/api/forecast", headers={}).status_code == 401
    assert api.get("/api/forecast?hours=nan", headers={"X-User": "dana"}).status_code == 409
