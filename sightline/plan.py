"""What to fix first. An answer comes back only when every reason it was lost is gone, so fixes pay in
sets: unblocking a crawler is worth nothing for a page that is also set to noindex. The planner finds
the set of fixes that wins the most correct answers a month within the hours available, exactly,
by trying every combination of the sets that unlock an answer."""
from . import stats
from .answers import ENGINES, QUESTIONS
from .checks import RULES, SEV_WEIGHT

HOURS = {"robots": 0.5, "redirect": 0.5, "indexing": 0.5, "sitemap": 0.25, "meta": 0.5, "schema": 1.0, "html": 1.0, "file": 0.25, "ticket": 8.0}
BY_FIX = {"F-hero-features": 2.0, "F-tag-template": 1.5, "T-compare": 10.0, "T-ssr-features-expenses": 16.0, "T-content-integrations-xero": 6.0}
MIX = {"chatgpt": 0.45, "perplexity": 0.10, "google_aio": 0.35, "claude": 0.10}  # where buyers ask; set by the client
MAX_GROUPS = 16


def hours(fx):
    return BY_FIX.get(fx["id"], HOURS.get(fx["kind"], 1.0))


def clears(fx):
    """The findings a fix removes: proved by re-crawl for a fix, expected for a ticket."""
    if not fx["ticket"]:
        return [f"{r}:{p}" for r, p in fx["resolves"]]
    rule = {"T-ssr": "js_only", "T-con": "thin_content", "T-com": "missing_page"}[fx["id"][:5]]
    return [f"{rule}:{fx['target']}"]


def clean_rates(rates, open_causes, phi_prior=0.75):
    """What a healthy answer scores on each assistant: the pooled rate of its answers with nothing left
    to fix, pulled a little towards 75% while there are few of them."""
    out = {}
    for e in ENGINES:
        xs = [rates[c] for c in rates if c[1] == e and not open_causes[c]]
        k, n = sum(x[0] for x in xs), sum(x[1] for x in xs)
        out[e] = (k + 20 * phi_prior) / (n + 20)
    return out


def needs(causes, fixes):
    """The fixes that together clear every cause, or None if something has no fix. Cheapest fix per cause."""
    out = set()
    for k in causes:
        having = sorted((f for f in fixes if k in f["clears"]), key=lambda f: (f["hours"], f["id"]))
        if not having:
            return None
        out.add(having[0]["id"])
    return frozenset(out)


def best(rates, open_causes, clean, fixes, budget, asks=None, mix=None, locked=()):
    """rates: {cell: (cited, runs)}; open_causes: {cell: [finding]}; fixes: [{id, hours, clears}] still open.
    Returns the chosen fixes in the order that pays soonest, with what each adds."""
    asks = asks or {q["id"]: q["asks"] for q in QUESTIONS}
    mix = mix or MIX
    usable = [f for f in fixes if f["id"] not in locked]
    cost = {f["id"]: f["hours"] for f in fixes}
    sets, stuck = {}, []
    for c in sorted(open_causes):
        if not open_causes[c]:
            continue
        need = needs(open_causes[c], usable)
        gain = asks[c[0]] * mix[c[1]] * max(0.0, clean[c[1]] - rates[c][0] / rates[c][1])
        if need is None:
            stuck.append(c)
        elif gain > 0:
            g = sets.setdefault(need, {"gain": 0.0, "cells": []})
            g["gain"] += gain
            g["cells"].append(c)
    groups = sorted(sets, key=lambda s: (-sets[s]["gain"], sorted(s)))[:MAX_GROUPS]

    def worth(ids):
        return sum(sets[s]["gain"] for s in groups if s <= ids)

    def total(ids):
        return sum(cost[i] for i in ids)
    top = (0.0, 0.0, frozenset())
    for mask in range(1 << len(groups)):
        ids = frozenset().union(*(groups[i] for i in range(len(groups)) if mask >> i & 1)) if mask else frozenset()
        h = total(ids)
        if h <= budget + 1e-9:
            w = worth(ids)
            if w > top[0] + 1e-9 or (abs(w - top[0]) <= 1e-9 and h < top[1] - 1e-9):
                top = (w, h, ids)
    chosen, steps, done, spent = set(top[2]), [], frozenset(), 0.0
    while done != top[2]:  # next, the unlocking set that pays the most per remaining hour
        options = [s for s in groups if s <= top[2] and not s <= done]
        nxt = max(options, key=lambda s: ((worth(done | s) - worth(done)) / max(0.01, total(s - done)), sorted(s)))
        add = sorted(nxt - done, key=lambda i: (cost[i], i))
        gain = worth(done | nxt) - worth(done)
        spent += total(nxt - done)
        steps.append({"fixes": add, "gain": gain, "hours": total(nxt - done), "cells": [c for s in groups if s <= (done | nxt) and not s <= done for c in sets[s]["cells"]]})
        done = done | nxt
    rest, room = [], budget - spent
    weight = {f["id"]: sum(SEV_WEIGHT[RULES[k.split(":", 1)[0]][0]] for k in f["clears"] if k.split(":", 1)[0] in RULES) for f in usable}
    for f in sorted(usable, key=lambda f: (-weight[f["id"]] / f["hours"], f["id"])):
        if f["id"] not in chosen and weight[f["id"]] and not f["id"].startswith("T-") and f["hours"] <= room + 1e-9:
            rest.append(f["id"])
            room -= f["hours"]
    solo = {f["id"]: worth(frozenset([f["id"]])) for f in usable}
    part = {f["id"]: sum(sets[s]["gain"] for s in groups if f["id"] in s) for f in usable}
    return {"steps": steps, "rest": rest, "gain": top[0], "hours": spent, "rest_hours": budget - spent - room, "stuck": stuck,
            "all": worth(frozenset(cost)), "solo": solo, "part": part}


def correct_a_month(rates, asks=None, mix=None):
    asks = asks or {q["id"]: q["asks"] for q in QUESTIONS}
    mix = mix or MIX
    return sum(asks[c[0]] * mix[c[1]] * rates[c][0] / rates[c][1] for c in sorted(rates))


__all__ = ["best", "clean_rates", "clears", "correct_a_month", "hours", "needs", "stats", "MIX"]
