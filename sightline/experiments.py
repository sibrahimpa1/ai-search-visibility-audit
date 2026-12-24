"""Did the change do it? An experiment ships one change and compares the answers it can reach with
the answers it cannot. Assistants re-read a site days later and drift on their own, so a plain
before-and-after proves little; the difference between the two groups' changes does.

- Treated: answers the change could move. Controls: every other answer whose own pages stayed the same.
- Each answer is read only in weeks when the site, as that assistant had last read it, differed by the
  tested change and nothing else. An answer without such weeks is left out, with the reason.
- The decision date is fixed when the experiment starts, so nobody stops it on a lucky week."""
from . import panel as P, stats

MAX_BEFORE = 4  # weeks
AFTER = 2  # weeks an assistant must be measured after it has read the change
MIN_CONTROLS = 4
GRACE = 5  # weekly answers read from the decision date on, if an assistant missed one, before giving up
DAY = 86400


def touched(keys, bases):
    """The answers a change that clears these findings could move. If it removes a cause of a lost
    answer, those; otherwise every answer that depends on the page."""
    hit = {c for c in P.CELLS if any(k in bases[c] for k in keys)}
    return hit or {c for c in P.CELLS if P.relevant(*c, bases[c], keys)}


def design(keys, weeks, site, bases, now):
    """What an experiment on these findings would look like if it started now."""
    treated = touched(keys, bases)
    near = {c for c in P.CELLS if c not in treated and P.relevant(*c, bases[c], keys)}
    sigs, phi = P.signatures(site, weeks, bases), {}
    phi = P.spreads(weeks, sigs)
    here = P.open_at(site, now)
    out = {"treated": [], "control": [], "excluded": []}
    for c in P.CELLS:
        rel = P.relevant(*c, bases[c], here)
        clean = weeks and sigs[c][-1] == rel  # nothing shipped is still on its way to this assistant
        group = "treated" if c in treated else "control"
        why = "depends on the page but was not lost to this" if c in near else None if clean else "an earlier change is still being read"
        out["excluded" if why else group].append({"q": c[0], "engine": c[1], "why": why} if why else {"q": c[0], "engine": c[1]})
    lag = max([P.LAG[c["engine"]] for c in out["treated"]] or [0])
    out["decide_days"] = lag + 7 * AFTER
    n = weeks[-1]["cells"][P.CELLS[0]][1] if weeks else P.RUNS
    m = len(out["treated"])
    out["detectable"] = stats.detectable(n, max([phi[c["engine"]] for c in out["treated"]] or [1.5]), AFTER, m) if m else None
    out["problem"] = ("No answer depends on this change, so there is nothing to measure." if not treated else
                      "Every answer it could move is still settling after an earlier change." if not out["treated"] else
                      f"Only {len(out['control'])} answers are left to compare with; {MIN_CONTROLS} are needed." if len(out["control"]) < MIN_CONTROLS else None)
    return out


def analyse(exp, weeks, site, bases):
    """exp: {id, keys, treated, started, decide, ended}. weeks: [{ts, iso, cells: {(q, engine): (cited, runs)}}].
    The verdict comes from the first week on or after the decision date in which every assistant has been
    measured twice, whatever that week says. Later weeks are not read, so it cannot change."""
    if exp.get("ended"):
        return _upto(exp, [w for w in weeks if w["ts"] <= exp["ended"]], site, bases)
    late = [i for i, w in enumerate(weeks) if w["ts"] >= exp["decide"]][:GRACE]
    out = None
    for i in late or [len(weeks) - 1]:
        out = _upto(exp, weeks[:i + 1], site, bases)
        if not out["waiting"]:
            return out
    if len(late) == GRACE:
        out["verdict"] = "invalid"
    return out


def _upto(exp, weeks, site, bases):
    keys, start = set(exp["keys"]), exp["started"]
    phi = P.spreads(weeks, P.signatures(site, weeks, bases))
    treated = {tuple(c) for c in exp["treated"]}
    near = {c for c in P.CELLS if c not in treated and P.relevant(*c, bases[c], keys)}
    rows, left_out = [], []
    waiting = set()
    for c in P.CELLS:
        q, e = c
        if c in near:
            left_out.append({"q": q, "engine": e, "why": "depends on the page but was not lost to this"})
            continue
        sig = [P.relevant(q, e, bases[c], P.open_at(site, w["ts"] - P.LAG[e] * DAY)) - keys for w in weeks]
        before = [i for i, w in enumerate(weeks) if w["ts"] <= start and c in w["cells"]]
        after = [i for i, w in enumerate(weeks) if w["ts"] - P.LAG[e] * DAY >= start and c in w["cells"]]
        if not before:
            left_out.append({"q": q, "engine": e, "why": "no answers from before the change"})
            continue
        same = sig[before[-1]]
        run = []
        for i in reversed(before):
            if sig[i] != same or len(run) == MAX_BEFORE:
                break
            run.insert(0, i)
        kept = []
        for i in after:
            if sig[i] != same:
                break
            kept.append(i)
        if after and not kept:
            left_out.append({"q": q, "engine": e, "why": "another change reached it at the same time"})
            continue
        if len(kept) < AFTER and c in treated:
            waiting.add(e)
        pool = [[sum(weeks[i]["cells"][c][x] for i in ix) for x in (0, 1)] for ix in (run, kept)]
        rows.append({"q": q, "engine": e, "treated": c in treated, "before": pool[0], "after": pool[1],
                     "weeks": [run, kept], "delta": pool[1][0] / pool[1][1] - pool[0][0] / pool[0][1] if kept else None})
    done = [r for r in rows if r["delta"] is not None]
    t, k = [r for r in done if r["treated"]], [r for r in done if not r["treated"]]
    out = {"cells": rows, "excluded": left_out, "waiting": sorted(waiting), "effect": None, "low": None, "high": None, "p": None, "ways": 0,
           "treated_change": None, "control_change": None, "n_treated": len(t), "n_control": len(k), "drift": None}

    def mean(xs):
        return stats.add(xs) / len(xs)
    if t and len(k) >= MIN_CONTROLS:
        tc, kc = mean([r["delta"] for r in t]), mean([r["delta"] for r in k])

        def var(rs):
            v = 0.0
            for r in rs:
                for hit, n in (r["before"], r["after"]):
                    p = (hit + 1) / (n + 2)
                    v += p * (1 - p) * phi[r["engine"]] / n
            return v / len(rs) ** 2
        half = 1.96 * (var(t) + var(k)) ** 0.5
        p, ways = stats.permutation([r["delta"] for r in t], [r["delta"] for r in k], P.rng("deal|" + exp["id"]))
        out.update(treated_change=tc, control_change=kc, effect=tc - kc, low=max(-1.0, tc - kc - half), high=min(1.0, tc - kc + half), p=p, ways=ways)

        def slope(rs):
            xs = [(weeks[r["weeks"][0][-1]]["cells"][(r["q"], r["engine"])], weeks[r["weeks"][0][0]]["cells"][(r["q"], r["engine"])])
                  for r in rs if len(r["weeks"][0]) > 1]
            return mean([a[0] / a[1] - b[0] / b[1] for a, b in xs]) if xs else 0.0
        out["drift"] = slope(t) - slope(k)  # how far apart the groups were already moving before the change
    over = bool(weeks) and weeks[-1]["ts"] >= exp["decide"]
    if exp.get("ended"):
        out["verdict"] = "stopped"
    elif not over or waiting:
        out["verdict"] = "running"
    elif out["p"] is None:
        out["verdict"] = "invalid"
    elif out["p"] <= 0.05 and (out["low"] > 0 or out["high"] < 0):
        out["verdict"] = "worked" if out["effect"] > 0 else "hurt"
    else:
        out["verdict"] = "no effect"
    return out
