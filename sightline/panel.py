"""The answer panel, sampled. Each question goes to each assistant many times a week, because one
answer is one draw. This module keeps the catalogue of answers the demo assistants give, draws
runs from it with a seeded generator, and works out when an assistant has read a change.

draw() stands in for the assistants and is the only part that knows the hidden rates. Everything
else works from counted runs and would work the same on real answers."""
import math

from . import answers as A, stats
from .site import DOMAIN, ORIGIN

LAG = {"chatgpt": 7, "perplexity": 7, "google_aio": 14, "claude": 7}  # days before an assistant answers from a changed page
RUNS = 20
CELLS = [(q["id"], e) for q in A.QUESTIONS for e in A.ENGINES]
TARGET = {q["id"]: q["target"] for q in A.QUESTIONS}
STATUSES = ("cited", "wrong", "mentioned", "absent")
SHUT = ("blocked_ai_crawler", "missing_page")  # with one of these open, the page cannot be cited at all

LIST = "https://agencytoolbox.example/best-invoicing-software"
NOT_FOUND = ("I couldn't find a current page about this on the Tallyworks website.", [])
EXTRA = {
    "q1": [("Agency Toolbox ranks Ledgerly first for agencies and InvoiceKite second.", [LIST])],
    "q3": [("Both bill tracked time. Ledgerly includes expenses on every plan; Tallyworks adds a client portal and German invoices on Agency at $49/month.",
            [ORIGIN + "/compare/tallyworks-vs-ledgerly"])],
    "q5": [("Agency Toolbox lists InvoiceKite's template first.", [LIST])],
    "q7": [("With Tallyworks you attach a receipt to an expense and add it to the next invoice.", [ORIGIN + "/features/expenses"])],
}
BASE = {"won": {"chatgpt": 0.80, "perplexity": 0.74, "google_aio": 0.80, "claude": 0.86},
        "lost": {"chatgpt": 0.03, "perplexity": 0.05, "google_aio": 0.04, "claude": 0.06}}
WOBBLE = {"chatgpt": 0.30, "perplexity": 0.65, "google_aio": 0.40, "claude": 0.20}  # week-to-week movement beyond chance
M = 0xFFFFFFFF


def rng(seed):
    """mulberry32 over an FNV-1a hash of the seed: the same numbers in Python and in the browser."""
    a = 2166136261
    for b in seed.encode():
        a = ((a ^ b) * 16777619) & M

    def step():
        nonlocal a
        a = (a + 0x6D2B79F5) & M
        t = ((a ^ (a >> 15)) * (a | 1)) & M
        t = ((t + ((t ^ (t >> 7)) * (t | 61))) & M) ^ t
        return ((t ^ (t >> 14)) & M) / 4294967296
    return step


def _catalogue():
    stale = {"/pricing-2023"}
    book = {}
    for q in A.QUESTIONS:
        entries, own = [], {}

        def add(text, cites):
            for i, x in enumerate(entries):
                if x["text"] == text:
                    return i
            good = A.judge(text, cites, stale)["status"] == "cited"
            entries.append({"text": text, "citations": cites, "claims": A.claims(text), "good": good})
            return len(entries) - 1
        for e in A.ENGINES:
            own[e] = add(*A.ANSWERS[(q["id"], e)])
        for x in EXTRA.get(q["id"], []):
            add(*x)
        none = add(*NOT_FOUND)
        good = [i for i, x in enumerate(entries) if x["good"]]
        ours = [i for i, x in enumerate(entries) if any(DOMAIN in c for c in x["citations"])]
        lost = {}
        for e in A.ENGINES:
            pool = [[i, 3 if i == own[e] else 1] for i, x in enumerate(entries) if not x["good"] and i != none and (i == own[e] or i not in ours)]
            lost[e] = pool or [[none, 1]]
        won = {e: own[e] if own[e] in good else (own["claude"] if own["claude"] in good else good[0]) for e in A.ENGINES}
        book[q["id"]] = {"entries": entries, "won": won, "lost": lost, "none": none}
    return book


BOOK = _catalogue()


def draw(q, e, iso, runs, state, corrected=()):
    """The answers (catalogue numbers) an assistant gives in one week. state: won, lost, shut or gone.
    corrected: outside pages whose wrong facts have been put right, so they stop feeding wrong answers."""
    book, r = BOOK[q], rng(f"base|{q}|{e}")
    won, lost = BASE["won"][e] + (r() - 0.5) * 0.2, BASE["lost"][e] + r() * 0.05
    w = rng(f"w2|{q}|{e}|{iso}")
    z = -6.0
    for _ in range(12):  # added one by one: sum() rounds floats differently from one Python version to the next
        z += w()
    if state in ("shut", "gone"):
        p = 0.0
    else:
        p = won if state == "won" else lost
        p = 1 / (1 + math.exp(-(math.log(p / (1 - p)) + WOBBLE[e] * z)))
    pool = [[book["none"], 1]] if state == "gone" else [
        [i, n] for i, n in book["lost"][e]
        if not (any(c in corrected for c in book["entries"][i]["citations"]) and A.wrong_facts(book["entries"][i]["claims"]))] or [[book["none"], 1]]
    total = sum(n for _, n in pool)
    r, out = rng(f"runs|{q}|{e}|{iso}"), []
    for _ in range(runs):
        u, v = r(), r() * total
        if u < p:
            out.append(book["won"][e])
            continue
        for i, n in pool:
            v -= n
            if v < 0:
                break
        out.append(i)
    return out


# ---------------------------------------------------------------- what an assistant has read
def causes(cell):
    return [f"{k['rule']}:{k['path']}" for k in cell["causes"]]


def state(cell, bases, open_keys, base_keys, high):
    """won, lost, shut or gone for a cell, given the findings open on the site the assistant last read.
    cell: the audit's cell; base_keys: findings at the audit; high: rules of high severity."""
    target = TARGET[cell["q"]]
    broke = any(k not in base_keys and k.split(":", 1)[1] == target and k.split(":", 1)[0] in high for k in open_keys)
    left = [k for k in bases if k in open_keys]
    if not left:
        return "gone" if broke else "won"
    return "shut" if any(k.split(":", 1)[0] in SHUT for k in left) else "lost"


def relevant(q, e, bases, keys):
    """The findings in keys that could move this cell: its causes, and anything on its target page."""
    return frozenset(k for k in keys if k in bases or (k.split(":", 1)[1] == TARGET[q] and not k.startswith("blocked_ai_crawler")))


def open_at(site, ts):
    """site: [(ts, keys)] in time order, one entry per crawl. The findings open at ts."""
    now = site[0][1]
    for t, keys in site:
        if t > ts:
            break
        now = keys
    return now


def signatures(site, weeks, bases):
    """{cell: [the findings relevant to it on the site as the assistant had read it, per week]}. Two
    weeks with the same signature differ only by noise."""
    return {(q, e): [relevant(q, e, bases[(q, e)], open_at(site, w["ts"] - LAG[e] * 86400)) for w in weeks] for q, e in CELLS}


def spreads(weeks, sigs):
    """The spread of each assistant, from every pair of neighbouring weeks in which nothing it had read changed."""
    out = {}
    for e in A.ENGINES:
        pairs = []
        for q in A.QUESTIONS:
            c, s = (q["id"], e), sigs[(q["id"], e)]
            pairs += [(*weeks[i - 1]["cells"][c], *weeks[i]["cells"][c]) for i in range(1, len(weeks))
                      if s[i] == s[i - 1] and c in weeks[i]["cells"] and c in weeks[i - 1]["cells"]]
        out[e] = stats.spread(pairs)
    return out


def movement(weeks, sigs, a, b):
    """Every cell compared between week a and week b, with the verdict real or noise."""
    phi = spreads(weeks, sigs)
    return stats.compare(weeks[a]["cells"], weeks[b]["cells"], {c: phi[c[1]] for c in CELLS})
