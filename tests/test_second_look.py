"""Things that went wrong when two people acted at once, a server was off, or WordPress stayed down."""
import calendar
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from sightline import answers as A, sources as SRC
from sightline.story import story

ROOT = Path(__file__).resolve().parent.parent
FIX = "F-title-invoice-template"


@pytest.fixture
def desk():
    svc = story()
    clock = svc.s.clock.__closure__[0].cell_contents

    def run(hours):
        end = clock[0] + hours * 3600
        while clock[0] < end:
            svc.jobs.run_due()
            clock[0] = min(end, clock[0] + 600)
        svc.jobs.run_due()

    def monday(month, d, year=2026, skip=()):
        run((calendar.timegm((year, month, d, 12, 0, 0)) - clock[0]) / 3600)
        svc.poll_answers(None, [e for e in A.ENGINES if e not in skip])
        run(1)
    svc.run, svc.monday, svc.hands = run, monday, clock
    return svc


def verdict(svc, xid):
    return next(x for x in svc.experiments() if x["id"] == xid)["result"]["verdict"]


def test_one_fix_is_tested_once_however_often_it_is_clicked(desk):
    desk.approve("maya", FIX)
    desk.start_experiment("maya", [FIX])
    with pytest.raises(ValueError):
        desk.start_experiment("owen", [FIX])
    assert len(desk.experiments()) == 3


def test_no_experiment_on_a_fix_that_is_already_on_its_way(desk):
    desk.approve("maya", FIX)
    desk.ship("maya", FIX)
    with pytest.raises(ValueError, match="being shipped"):
        desk.start_experiment("maya", [FIX])


def test_an_experiment_whose_change_never_shipped_has_no_result(desk):
    desk.approve("maya", FIX)
    desk.adapters["WordPress"].fail_next(4, ConnectionError("WordPress is down"))
    x = desk.start_experiment("maya", [FIX])
    desk.run(5)
    assert verdict(desk, x["id"]) == "not shipped" and x["id"] not in desk.locked().values()
    for m, d, y in ((12, 28, 2026), (1, 4, 2027), (1, 11, 2027)):
        desk.monday(m, d, y)
    assert verdict(desk, x["id"]) == "not shipped"


def test_a_late_ship_is_measured_from_the_day_it_went_live(desk):
    desk.approve("maya", FIX)
    desk.adapters["WordPress"].fail_next(4, ConnectionError("WordPress is down"))
    x = desk.start_experiment("maya", [FIX])
    desk.monday(12, 28)
    desk.ship("maya", FIX)
    desk.run(1)
    for d in (4, 11):
        desk.monday(1, d, 2027)
    assert verdict(desk, x["id"]) == "running"  # two weeks after the assistants read it, not after the click
    desk.monday(1, 18, 2027)
    assert verdict(desk, x["id"]) == "worked"


def test_an_experiment_waits_for_a_missed_week_and_still_decides(desk):
    desk.approve("maya", FIX)
    x = desk.start_experiment("maya", [FIX])
    desk.monday(12, 28)
    desk.monday(1, 4, 2027, skip=["perplexity"])  # that week is incomplete, so it is not counted
    desk.monday(1, 11, 2027)
    assert verdict(desk, x["id"]) == "running"
    desk.monday(1, 18, 2027)
    assert verdict(desk, x["id"]) == "worked"
    first = next(y for y in desk.experiments() if y["id"] == x["id"])["result"]
    desk.monday(1, 25, 2027)
    assert next(y for y in desk.experiments() if y["id"] == x["id"])["result"] == first


def test_an_experiment_ends_when_the_weeks_it_needs_never_come(desk):
    desk.approve("maya", FIX)
    x = desk.start_experiment("maya", [FIX])
    desk.run(24 * 90)
    for d in (22, 29):
        desk.monday(3, d, 2027)
    assert verdict(desk, x["id"]) in ("worked", "no effect", "invalid")


def test_the_decision_date_follows_the_schedule(desk):
    desk.update_setting("iris", "crawl_weekday", "Wed")
    desk.update_setting("iris", "poll_hour", 9)
    desk.approve("maya", FIX)
    x = desk.start_experiment("maya", [FIX])
    assert x["decide"] == calendar.timegm((2027, 1, 6, 9, 0, 0))  # the second Wednesday after the assistants read it


def test_a_publisher_can_be_written_to_again_after_a_correction(desk):
    desk.correction("maya", SRC.REVIEW, True)
    with pytest.raises(ValueError, match="already open"):
        desk.correction("maya", SRC.REVIEW, True)
    page = desk.outside[SRC.REVIEW]
    desk.outside[SRC.REVIEW] = "<p>Tallyworks</p>"
    desk.run_crawl("maya", "manual")
    desk.run(1)
    assert desk.s.get("correction", SRC.REVIEW)["_status"] == "corrected"
    desk.outside[SRC.REVIEW] = page  # and the old numbers are back
    assert desk.correction("maya", SRC.REVIEW, True)["sent"]


def test_a_proposal_is_not_replaced_by_someone_else(desk):
    desk.propose_fact("maya", "price_team", 26)
    with pytest.raises(ValueError, match="Maya"):
        desk.propose_fact("dana", "price_team", 29)
    desk.propose_fact("maya", "price_team", 27)
    assert desk.s.get("fact", "price_team")["proposed"]["value"] == 27


def test_a_week_the_server_slept_through_is_caught_up(desk):
    desk.hands[0] = calendar.timegm((2026, 12, 29, 9, 0, 0))  # Tuesday; it was off all Monday
    for _ in range(3):
        desk.tick()
    kinds = sorted(j["kind"] for j in desk.jobs.list("queued"))
    assert kinds == ["answers.poll"] * 4 + ["crawl.run"]
    desk.run(24)
    desk.tick()
    assert not desk.jobs.list("queued")


def test_asking_again_revives_a_poll_that_failed_for_good(desk):
    desk.hands[0] = calendar.timegm((2026, 12, 28, 12, 0, 0))
    desk.adapters["Perplexity"].fail_next(4, ConnectionError("Perplexity is down"))
    desk.poll_answers(None)
    desk.run(3)
    assert [j["kind"] for j in desk.jobs.list("dead")] == ["answers.poll"]
    desk.poll_answers(None)  # the schedule does not retry for ever
    assert desk.jobs.list("dead")
    desk.poll_answers("maya")
    desk.run(1)
    assert not desk.jobs.list("dead") and len(desk.weeks()) == 12


def test_excel_reads_the_answers_file_as_utf8(desk):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from sightline.api import make_app
    r = TestClient(make_app(desk)).get("/api/answers.csv", headers={"X-User": "maya"})
    assert r.content.startswith(b"\xef\xbb\xbfquestion,")


# ---------------------------------------------------------------- the demo page
@pytest.mark.skipif(not shutil.which("node"), reason="Node.js not installed")
@pytest.mark.parametrize("case", ["undo", "week", "tabs", "links", "marks"])
def test_the_page_keeps_your_work(case):
    r = subprocess.run(["node", str(ROOT / "tests" / "page.js"), case], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    assert json.loads(r.stdout) == {"ok": case}
