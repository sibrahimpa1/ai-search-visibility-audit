"""Where each assistant's share of correct answers is heading, and how good such forecasts have been.

An assistant answers from the site as it was when it last read it, so part of the next weeks is
already decided: what shipped but has not been read yet, and what broke. Each answer is forecast from
the weeks in which the assistant had read the site in the same state. If it has never seen that
state, the answer gets the rate of that assistant's healthy answers once every cause is gone, stays
at its lost rate while one is left, and drops to nothing when its page breaks.

record() makes the same forecast for past weeks with only what was known at the time and counts how
often the real share fell inside the range. A forecast says "if nothing else changes", so one that was
overtaken by a later change to the site is counted apart. web/engine.js is the browser's copy."""
from . import panel as P, stats
from .answers import ENGINES

AHEAD = 4  # weeks
RECENT = 4  # the weeks a rate is read from
FIRST = 3  # weeks of answers before the first forecast is made
GRADED = 12  # the latest weeks whose forecasts are graded
DAY = 86400
THIN = 20  # runs' worth of trust in the assistant's other healthy answers
SPLIT = 0.1  # how far one healthy answer's own rate lies from the average of the others


def _with(site, changes):
    """The crawl log carried on with planned changes: [(ts, findings it clears)]."""
    log = list(site)
    for ts, clears in sorted(changes, key=lambda c: c[0]):
        log.append((ts, set(log[-1][1]) - set(clears)))
    return log


def _pool(weeks, c, ix):
    return stats.add([weeks[i]["cells"][c][0] for i in ix]), stats.add([weeks[i]["cells"][c][1] for i in ix])


def ahead(weeks, site, bases, base_keys, high, changes=(), n=AHEAD):
    """[{ts, engines: {engine: {p, low, high}}, all: {p, low, high}}] for the n weeks after the last one."""
    log, sigs, last = _with(site, changes), P.signatures(site, weeks, bases), weeks[-1]
    phi = P.spreads(weeks, sigs)

    def broken(sig):
        return any(k not in base_keys and k.split(":", 1)[0] in high for k in sig)

    def lost(c, sig):
        return any(k in bases[c] for k in sig)
    healthy = {}
    for e in ENGINES:
        k, m = 15.0, 20.0  # 75% on twenty runs, until there are answers to learn from
        for c in P.CELLS:
            if c[1] == e:
                a, b = _pool(weeks, c, [i for i in range(len(weeks)) if not lost(c, sigs[c][i]) and not broken(sigs[c][i])][-RECENT:])
                k, m = k + a, m + b
        healthy[e] = (k / m, m)
    out = []
    for w in range(1, n + 1):
        ts, cells = last["ts"] + 7 * w * DAY, {}
        for c in P.CELLS:
            e, runs = c[1], last["cells"][c][1]
            sig = P.relevant(*c, bases[c], P.open_at(log, ts - P.LAG[e] * DAY))
            same = [i for i in range(len(weeks)) if sigs[c][i] == sig][-RECENT:]
            own = 0.0
            if not same and lost(c, sig):
                same = [i for i in range(len(weeks)) if lost(c, sigs[c][i])][-RECENT:]
            if same:
                k, m = _pool(weeks, c, same)
                if not lost(c, sig) and not broken(sig):  # one or two weeks say little: lean on the other healthy answers
                    k, m = k + THIN * healthy[e][0], m + THIN
                p = k / m
            elif lost(c, sig):
                p, m = 0.05, 20.0
            elif broken(sig):
                p, m = 0.0, 20.0
            else:
                (p, m), own = healthy[e], SPLIT ** 2
            v = (p * m + 1) / (m + 2)
            cells[c] = (p, v * (1 - v) * phi[e] * (1 / runs + 1 / m) + own)
        out.append({"ts": ts, "engines": {e: _band([cells[c] for c in P.CELLS if c[1] == e]) for e in ENGINES}, "all": _band([cells[c] for c in P.CELLS])})
    return out


def _band(cells):
    p, half = stats.add([c[0] for c in cells]) / len(cells), 1.96 * stats.add([c[1] for c in cells]) ** 0.5 / len(cells)
    return {"p": p, "low": max(0.0, p - half), "high": min(1.0, p + half)}


def share(week, engine=None):
    cells = [week["cells"][c] for c in P.CELLS if engine in (None, c[1])]
    return stats.add([c[0] for c in cells]) / stats.add([c[1] for c in cells])


def record(weeks, site, bases, base_keys, high):
    """Every forecast that could have been made so far, against what then happened."""
    out = {"made": 0, "landed": 0, "overtaken": 0, "by_week": [[0, 0] for _ in range(AHEAD)], "last": None}
    for i in range(max(FIRST, len(weeks) - 1 - GRADED), len(weeks) - 1):
        known = [s for s in site if s[0] <= weeks[i]["ts"]]
        for h, f in enumerate(ahead(weeks[:i + 1], known, bases, base_keys, high, n=min(AHEAD, len(weeks) - 1 - i))):
            real = weeks[i + 1 + h]
            for e in ENGINES:
                ts = weeks[i + 1 + h]["ts"] - P.LAG[e] * DAY
                if any(P.relevant(*c, bases[c], P.open_at(known, ts)) != P.relevant(*c, bases[c], P.open_at(site, ts)) for c in P.CELLS if c[1] == e):
                    out["overtaken"] += 1
                    continue
                hit = f["engines"][e]["low"] <= share(real, e) <= f["engines"][e]["high"]
                out["made"] += 1
                out["landed"] += hit
                out["by_week"][h][0] += hit
                out["by_week"][h][1] += 1
            if i == len(weeks) - 2:
                out["last"] = dict(f["all"], real=share(real))
    return out
