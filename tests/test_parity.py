import json
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from sightline import audit, checks, panel as P, plan as PL, sitebuild, sources as SRC, stats
from sightline.story import story

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js not installed")
def test_health_score_same_in_browser_and_python():
    base = audit.run()["findings"]
    rnd = random.Random(7)
    cases = [base, [], base[:3]] + [rnd.sample(base, rnd.randint(1, len(base))) for _ in range(40)]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(cases, f)
    out = subprocess.run(["node", str(ROOT / "tests" / "parity.js"), f.name], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [checks.health(c) for c in cases]


def _close(a, b, where=""):
    if isinstance(a, float) or isinstance(b, float):
        assert a == pytest.approx(b, abs=1e-9), where
    elif isinstance(a, dict):
        assert set(a) == set(b), where
        for k in a:
            _close(a[k], b[k], f"{where}.{k}")
    elif isinstance(a, list):
        assert len(a) == len(b), where
        for i, (x, y) in enumerate(zip(a, b)):
            _close(x, y, f"{where}[{i}]")
    else:
        assert a == b, where


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js not installed")
def test_the_browser_engine_is_the_python_engine():
    svc = story()
    cell = "|".join
    weeks, site, now, rnd = svc.weeks(), svc.site_log(), svc.s.clock(), random.Random(11)
    states = ["won", "lost", "shut", "gone"]
    draws = [{"c": cell(c), "iso": f"2027-01-{d:02d}", "runs": 20, "state": rnd.choice(states), "corrected": rnd.choice([[], [SRC.REVIEW]])} for c in P.CELLS for d in (4, 11, 18)]
    keys = [f"noindex:/{i}" for i in range(6)]
    plans = []
    for _ in range(40):
        causes = {cell(c): rnd.sample(keys, rnd.choice([0, 1, 1, 2, 3])) for c in P.CELLS}
        fixes = [{"id": f"F-{i}", "hours": rnd.choice([0.5, 1.0, 2.0, 5.0]), "clears": rnd.sample(keys, rnd.choice([1, 2]))} for i in range(8)]
        plans.append({"causes": causes, "rates": {k: [rnd.randint(0, 20), 20] for k in causes}, "fixes": fixes, "budget": rnd.choice([0, 1.5, 4, 30]),
                      "locked": rnd.choice([[], ["F-1"]])})
    given = {
        "panel": sitebuild.engine_data(svc), "weeks": sitebuild.week_rows(svc), "site": sitebuild.site_rows(svc), "now": now, "draws": draws,
        "pairs": [[0, 10], [3, 10], [9, 10], [5, 7]], "fisher": [[rnd.randint(0, 20), 20, rnd.randint(0, 14), 14] for _ in range(60)],
        "interval": [[rnd.randint(0, 20), 20, rnd.choice([1.0, 1.7, 2.4])] for _ in range(30)],
        "needed": [[rnd.randint(0, 20), 20, 20, rnd.choice([1.0, 1.7]), bool(i % 2)] for i in range(40)], "detectable": [[20, 1.4, 1, 1], [12, 2.0, 2, 4]],
        "permutation": [{"t": [rnd.random() for _ in range(3)], "c": [rnd.random() for _ in range(9)], "seed": "a"},
                        {"t": [rnd.random() for _ in range(6)], "c": [rnd.random() for _ in range(20)], "seed": "b"}],
        "budgets": [0, 0.5, 1, 4, 12, 30], "fixes": svc.open_fixes(), "random_plans": plans,
        "designs": [PL.clears(svc.fixes[f]) for f in ("F-title-invoice-template", "F-retire-pricing-2023", "F-hreflang")],
        "experiments": [{k: ([cell(c) for c in x[k]] if k == "treated" else x[k]) for k in ("id", "keys", "treated", "started", "decide", "ended")} for x in svc.experiments()],
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(given, f)
    got = json.loads(subprocess.run(["node", str(ROOT / "tests" / "engine_parity.js"), f.name], capture_output=True, text=True, check=True).stdout)

    assert got["draws"] == [P.draw(*d["c"].split("|"), d["iso"], 20, d["state"], d["corrected"]) for d in draws]
    # the whole story, replayed in the browser from the crawl log alone, gives the answers the service recorded
    for w, runs in zip(given["weeks"], got["story"]):
        for c, idx in runs.items():
            assert sorted(w["runs"][c]) == sorted([i, idx.count(i)] for i in set(idx)), (w["iso"], c)
    sigs = P.signatures(site, weeks, svc.bases)
    for (a, b), m in zip(given["pairs"], got["moves"]):
        _close(m["cells"], {cell(c): v for c, v in P.movement(weeks, sigs, a, b).items()})
        _close(m["phi"], P.spreads(weeks, sigs))
    _close(got["fisher"], [stats.fisher(*x) for x in given["fisher"]])
    _close(got["interval"], [list(stats.interval(*x)) for x in given["interval"]])
    assert got["needed"] == [stats.needed((x[0], x[1]), x[2], x[3], x[4]) for x in given["needed"]]
    _close(got["detectable"], [stats.detectable(*x) for x in given["detectable"]])
    _close(got["permutation"], [list(stats.permutation(x["t"], x["c"], P.rng(x["seed"]))) for x in given["permutation"]])

    def plain(p):
        return dict(p, steps=[dict(s, cells=[cell(c) for c in s["cells"]]) for s in p["steps"]], stuck=[cell(c) for c in p["stuck"]])
    for b, p in zip(given["budgets"], got["plans"]):
        want = svc.plan(b)
        assert {f for s in p["steps"] for f in s["fixes"]} == {f for s in want["steps"] for f in s["fixes"]}
        _close(p, {k: v for k, v in plain(want).items() if k not in ("now", "locked")})
    _close(got["month"], svc.plan(1)["now"])
    for r, p in zip(plans, got["random_plans"]):
        rates = {tuple(k.split("|")): v for k, v in r["rates"].items()}
        causes = {tuple(k.split("|")): v for k, v in r["causes"].items()}
        _close(p, plain(PL.best(rates, causes, PL.clean_rates(rates, causes), r["fixes"], r["budget"], locked=r["locked"])))
    for fids, d in zip(("F-title-invoice-template", "F-retire-pricing-2023", "F-hreflang"), got["designs"]):
        want = svc.design([fids])
        assert d["treated"] == [cell((c["q"], c["engine"])) for c in want["treated"]] and d["control"] == [cell((c["q"], c["engine"])) for c in want["control"]]
        assert d["problem"] == want["problem"] and d["decide_days"] == want["decide_days"]
        _close(d["detectable"], want["detectable"])
    for x, g in zip(svc.experiments(), got["experiments"]):
        want = x["result"]
        _close({k: v for k, v in g.items() if k not in ("cells", "excluded")}, {k: v for k, v in want.items() if k not in ("cells", "excluded")})
        assert [(c["cell"], c["before"], c["after"]) for c in g["cells"]] == [(cell((c["q"], c["engine"])), c["before"], c["after"]) for c in want["cells"]]
        assert [(c["cell"], c["why"]) for c in g["excluded"]] == [(cell((c["q"], c["engine"])), c["why"]) for c in want["excluded"]]
