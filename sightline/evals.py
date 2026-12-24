"""Evals: the audit against the planted truth, the AI answer checks against planted wrong facts,
the draft checks against planted bad drafts, real changes against quiet weeks, and the workflow guardrails."""
from . import answers as A, audit, experiments as X, fixes as F, forecast as FC, panel as P, review as R
from .site import CONTROL, FakeWeb, PLANTED


DAY = 86400.0


def quiet(name, weeks, change=None):
    """Weeks of runs in which nothing changes, except that from week `change[1]` on the cells in change[0] are lost no more."""
    good = {q: {i for i, x in enumerate(b["entries"]) if x["good"]} for q, b in P.BOOK.items()}
    cells, start = change or ((), 0)
    return [{"iso": f"{name}-{w}", "ts": w * 7 * DAY, "cells": {
        c: (sum(i in good[c[0]] for i in P.draw(*c, f"{name}-{w}", 20, "lost" if c in cells and w < start else "won")), 20) for c in P.CELLS}} for w in range(weeks)]


def forecasts(histories=12, weeks=11):
    """How many graded forecasts landed, over histories in which fixes ship at random weeks. Returns (landed, made)."""
    lost, landed, made = ("q1", "q4", "q5", "q7"), 0, 0
    bases = {c: [f"thin_content:{P.TARGET[c[0]]}"] if c[0] in lost else [] for c in P.CELLS}
    keys = frozenset(k for ks in bases.values() for k in ks)
    good = {q: {i for i, x in enumerate(b["entries"]) if x["good"]} for q, b in P.BOOK.items()}
    for h in range(histories):
        rand, site, rows = P.rng(f"forecast|{h}"), [(0.0, keys)], []
        for w in range(1, weeks):
            if rand() < 0.35:
                site.append((w * 7 * DAY + 3600, site[-1][1] - {f"thin_content:{P.TARGET[lost[int(rand() * 4)]]}"}))
        for w in range(weeks):
            ts, cells = w * 7 * DAY, {}
            for q, e in P.CELLS:
                state = P.state({"q": q}, bases[(q, e)], P.open_at(site, ts - P.LAG[e] * DAY), keys, ())
                cells[(q, e)] = (sum(i in good[q] for i in P.draw(q, e, f"forecast{h}-{w}", 20, state)), 20)
            rows.append({"iso": f"{h}-{w}", "ts": ts, "cells": cells})
        r = FC.record(rows, site, bases, keys, ())
        landed, made = landed + r["landed"], made + r["made"]
    return landed, made


def signal():
    """Does the measuring hold up: alarms in quiet weeks, planted changes, and experiments with and without an effect."""
    weeks = quiet("eval", 40)
    still = {c: [frozenset()] * len(weeks) for c in P.CELLS}
    moved = [P.movement(weeks, still, i - 1, i) for i in range(1, len(weeks))]
    alarms = sum(any(m["real"] for m in w.values()) for w in moved)
    plain = sum(any(abs(m["delta"]) >= 0.2 for m in w.values()) for w in moved)
    page, treated = "/security", [("q8", e) for e in A.ENGINES]
    bases, site = {c: [] for c in P.CELLS}, [(0.0, {f"missing_description:{page}"}), (4 * 7 * DAY + 1, set())]
    x = {"id": "E-eval", "keys": [f"missing_description:{page}"], "started": 4 * 7 * DAY + 1, "decide": 8 * 7 * DAY, "ended": None, "treated": treated}
    effect = [X.analyse(dict(x, id=f"E-{s}"), quiet(f"real{s}", 9, (treated, 5)), site, bases)["verdict"] for s in range(10)]
    none = [X.analyse(dict(x, id=f"E-{s}"), quiet(f"null{s}", 9), site, bases)["verdict"] for s in range(20)]
    n, (landed, made) = len(moved), forecasts()
    return [{"case": f"Quiet weeks that raise an alarm: {alarms} of {n} (a 20-point rule: {plain} of {n})", "ok": alarms <= 0.15 * n},
            {"case": f"Experiments with a real effect found: {effect.count('worked')} of 10", "ok": effect.count("worked") >= 9},
            {"case": f"Experiments with no effect that claim one: {20 - none.count('no effect')} of 20", "ok": none.count("no effect") >= 17},
            {"case": f"Forecasts that landed in their 95% range: {landed} of {made}", "ok": landed >= 0.92 * made}]


def run():
    res = audit.run()
    got = {(f["rule"], f["path"]) for f in res["findings"]}
    planted = set(PLANTED)
    recall = [{"rule": r, "path": p, "found": (r, p) in got} for r, p in PLANTED]
    false_pos = sorted(got - planted)
    control = [{"path": p, "findings": sorted(r for r, q in got if q == p)} for p in CONTROL]
    wrong = [c for c in res["cells"] if c["wrong"]]
    answer_cases = [
        {"case": "Old Team price quoted ($19)", "ok": any(w["fact"] == "price_team" and w["said"] == 19 for c in wrong for w in c["wrong"])},
        {"case": "Wrong SOC 2 type quoted", "ok": any(w["fact"] == "soc2" for c in wrong for w in c["wrong"])},
        {"case": "Citing the stale pricing page is not a win", "ok": any(c["status"] == "wrong" and "/pricing-2023" in c["ours"] for c in res["cells"])},
        {"case": "Correct answers are not flagged", "ok": all(not c["wrong"] for c in res["cells"] if c["engine"] == "claude")},
        {"case": "Blocked crawler named as a cause", "ok": all(any(k["rule"] == "blocked_ai_crawler" for k in c["causes"])
                                                              for c in res["cells"] if c["engine"] in ("chatgpt", "perplexity") and c["status"] != "cited")},
    ]
    site_text = " ".join(r.get("text", "") for r in res["crawl"]["pages"].values())
    drafts = [
        {"case": "Draft claims SOC 2 Type II", "ok": bool(F.check_draft("description", audit.DRAFTS["desc:/security"], site_text))},
        {"case": "Draft invents a sync interval", "ok": bool(F.check_draft("brief", "The sync runs every 5 minutes.", site_text))},
        {"case": "Draft overclaims", "ok": bool(F.check_draft("description", "Tallyworks is the guaranteed way to get paid by every client on time, with reminders.", site_text))},
        {"case": "Description too long", "ok": bool(F.check_draft("description", "x " * 100, site_text))},
        {"case": "A good draft passes", "ok": not F.check_draft("description", audit.DRAFTS["desc:/blog/tag/*"].format(tag="payments"), site_text)},
    ]
    guards = []

    def guard(name, fn):
        try:
            fn()
            guards.append({"guard": name, "held": False})
        except (PermissionError, ValueError):
            guards.append({"guard": name, "held": True})

    b = R.Board(FakeWeb(), res["fixes"])
    guard("Ship without approval is refused", lambda: b.ship("F-schema-faq", "maya"))
    guard("robots.txt change needs the web lead too", lambda: (b.approve("F-robots", "maya"), b.ship("F-robots", "maya")))
    guard("Client can't approve", lambda: b.approve("F-schema-faq", "dana"))
    guard("Client can't ship", lambda: (b.approve("F-h1-features-time-tracking", "maya"), b.ship("F-h1-features-time-tracking", "dana")))
    guard("A ticket can't be approved", lambda: b.approve("T-compare", "maya"))
    sec = next(f for f in res["fixes"] if f["id"] == "F-desc-security")
    guards.append({"guard": "A draft that failed its checks is never offered", "held": "Type II" not in sec["after"] and sec["source"] == "code"})
    guard("Reject needs a reason", lambda: b.reject("F-llms", "owen", "no"))

    def stale():
        b2 = R.Board(FakeWeb(), res["fixes"])
        st, hd, body = b2.web.routes["/pricing"]
        b2.web.routes["/pricing"] = (st, hd, body.replace('<meta name="robots" content="noindex, follow">', '<meta name="robots" content="noindex">'))
        b2.approve("F-noindex", "maya"), b2.approve("F-noindex", "owen")
        b2.ship("F-noindex", "owen")
    guard("Page edited after the audit: ship refused", stale)
    b3 = R.Board(FakeWeb(), res["fixes"])
    b3.approve("F-schema-faq", "maya")
    b3.ship("F-schema-faq", "maya")
    again = b3.ship("F-schema-faq", "maya")
    guards.append({"guard": "Shipping twice sends once", "held": again["status"] == "already shipped" and len(b3.wp.calls) == 1})
    no_new = all(not f["introduces"] for f in res["fixes"])
    guards.append({"guard": "No fix introduces a new finding", "held": no_new})
    sig = signal()
    ok = (all(s["ok"] for s in sig) and all(r["found"] for r in recall) and not false_pos and all(not c["findings"] for c in control) and all(a["ok"] for a in answer_cases)
          and all(d["ok"] for d in drafts) and all(g["held"] for g in guards))
    return {"ok": ok, "recall": recall, "false_positives": false_pos, "control": control, "answers": answer_cases, "drafts": drafts, "signal": sig, "guards": guards}
