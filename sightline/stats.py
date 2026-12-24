"""The statistics behind "is this change real". Assistants answer the same question differently from
one run to the next, so every rate here comes from repeated runs, and a week-to-week difference
counts only if it is larger than the variation the assistant shows when nothing has changed.
web/engine.js is the browser's copy; tests/test_parity.py holds the two together."""
import math
from itertools import combinations

_LF = [0.0]
FALSE_ALARMS = 0.10  # of the changes reported as real, the share that may be noise


def _lnfact(n):
    while len(_LF) <= n:
        _LF.append(_LF[-1] + math.log(len(_LF)))
    return _LF[n]


def add(xs):
    """Plain left-to-right addition, as the browser does it. sum() compensates for rounding since Python 3.12."""
    t = 0.0
    for x in xs:
        t += x
    return t


def _half_up(x):
    return int(math.floor(x + 0.5))


def fisher(k1, n1, k2, n2):
    """Two-sided p-value of Fisher's exact test for k1 of n1 against k2 of n2."""
    k, n = k1 + k2, n1 + n2
    if not n1 or not n2 or k in (0, n):
        return 1.0

    def lp(a):
        return (_lnfact(n1) - _lnfact(a) - _lnfact(n1 - a) + _lnfact(n2) - _lnfact(k - a) - _lnfact(n2 - k + a)
                - _lnfact(n) + _lnfact(k) + _lnfact(n - k))
    seen = lp(k1)
    total = sum(math.exp(lp(a)) for a in range(max(0, k - n2), min(k, n1) + 1) if lp(a) <= seen + 1e-7)
    return min(1.0, total)


def shrink(k, n, phi):
    """k of n runs restated as the number of independent runs they are worth."""
    m = max(1, _half_up(n / phi)) if n else 0
    return (_half_up(k * m / n) if n else 0), m


def interval(k, n, phi=1.0, z=1.96):
    """Wilson interval for a rate, widened by the assistant's extra variation."""
    if not n:
        return 0.0, 1.0
    p, m = k / n, n / phi
    mid, half = p + z * z / (2 * m), z * math.sqrt(p * (1 - p) / m + z * z / (4 * m * m))
    return max(0.0, (mid - half) / (1 + z * z / m)), min(1.0, (mid + half) / (1 + z * z / m))


def spread(pairs):
    """How much more the answers move between weeks than chance alone would explain, from pairs of
    weeks in which nothing on the site changed: [(k1, n1, k2, n2)]. 1 is pure chance. A prior worth
    eight pairs at 1.5 keeps the figure sensible while there is little history."""
    chi = count = 0.0
    for k1, n1, k2, n2 in pairs:
        if n1 and n2 and 0 < k1 + k2 < n1 + n2:
            p = (k1 + k2) / (n1 + n2)
            chi += (k1 / n1 - k2 / n2) ** 2 / (p * (1 - p) * (1 / n1 + 1 / n2))
            count += 1
    return max(1.0, (chi + 8 * 1.5) / (count + 8))


def real(ps, q=FALSE_ALARMS):
    """Benjamini-Hochberg: which of many p-values stand once all of them are considered together.
    Returns (flags, the largest p-value accepted)."""
    m, cut = len(ps), 0.0
    for i, p in enumerate(sorted(ps), 1):
        if p <= q * i / m:
            cut = p
    return [p <= cut and cut > 0 for p in ps], cut


def compare(before, after, phi, q=FALSE_ALARMS):
    """before and after: {cell: (k, n)}; phi: {cell: spread}. Each cell gets its p-value and verdict."""
    keys = [c for c in after if c in before]
    ps = []
    for c in keys:
        (k1, n1), (k2, n2) = shrink(*before[c], phi[c]), shrink(*after[c], phi[c])
        ps.append(fisher(k1, n1, k2, n2))
    flags, cut = real(ps, q)
    return {c: {"p": p, "real": f, "delta": after[c][0] / after[c][1] - before[c][0] / before[c][1]} for c, p, f in zip(keys, ps, flags)}


def needed(before, n2, phi, up=True, p_max=0.01):
    """The count out of n2 runs that would be a real rise (or fall) from before, or None if no count would."""
    k1, n1 = shrink(*before, phi)
    counts = range(0, n2 + 1) if up else range(n2, -1, -1)
    for k in counts:
        if (k / n2 > before[0] / before[1]) if up else (k / n2 < before[0] / before[1]):
            a, m = shrink(k, n2, phi)
            if fisher(k1, n1, a, m) <= p_max:
                return k
    return None


def detectable(n, phi, weeks=1, cells=1):
    """The smallest difference between two rates near 50% that n runs would catch four times out of five."""
    return min(1.0, (1.96 + 0.8416) * math.sqrt(2 * 0.25 * phi / (n * weeks * cells)))


def permutation(treated, control, rand, limit=20000, samples=4000):
    """Two-sided p-value for the difference in means, by re-dealing which cells were treated. Exact
    when there are few enough ways to deal them, otherwise sampled with the given generator."""
    pool, k = treated + control, len(treated)
    n, total = len(pool), add(pool)
    if not k or k == n:
        return 1.0, 0

    def diff(s):
        return abs(s / k - (total - s) / (n - k))
    seen = diff(add(treated)) - 1e-12
    ways = math.comb(n, k)
    if ways <= limit:
        return sum(diff(add(c)) >= seen for c in combinations(pool, k)) / ways, ways
    hits = 1
    for _ in range(samples):
        idx = list(range(n))
        s = 0.0
        for i in range(k):  # a partial Fisher-Yates shuffle
            j = i + int(rand() * (n - i))
            idx[i], idx[j] = idx[j], idx[i]
            s += pool[idx[i]]
        hits += diff(s) >= seen
    return hits / (samples + 1), samples
