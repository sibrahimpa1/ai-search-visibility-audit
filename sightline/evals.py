"""Evals: the audit against the planted truth, the AI answer checks against planted wrong facts,
the draft checks against planted bad drafts, and the workflow guardrails."""
from . import answers as A, audit, fixes as F, review as R
from .site import CONTROL, FakeWeb, PLANTED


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
    ok = (all(r["found"] for r in recall) and not false_pos and all(not c["findings"] for c in control) and all(a["ok"] for a in answer_cases)
          and all(d["ok"] for d in drafts) and all(g["held"] for g in guards))
    return {"ok": ok, "recall": recall, "false_positives": false_pos, "control": control, "answers": answer_cases, "drafts": drafts, "guards": guards}
