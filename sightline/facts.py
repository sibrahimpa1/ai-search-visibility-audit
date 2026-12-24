"""The fact registry: what is true about the brand, who says so, and everywhere it is stated. Code
reads the site, the outside pages assistants cite and the answers themselves, and compares each
statement with the registered value. A wrong answer is traced to the page that feeds it."""
import json
import re

from . import crawl as C
from .site import DOMAIN, FACTS, ORIGIN

REGISTRY = [
    {"id": "price_starter", "label": "Starter price", "type": "money", "unit": "a month", "value": FACTS["price_starter"], "was": [9], "page": "/pricing"},
    {"id": "price_team", "label": "Team price", "type": "money", "unit": "a month", "value": FACTS["price_team"], "was": [19], "page": "/pricing"},
    {"id": "price_agency", "label": "Agency price", "type": "money", "unit": "a month", "value": FACTS["price_agency"], "was": [], "page": "/pricing"},
    {"id": "trial_days", "label": "Free trial", "type": "days", "unit": "days", "value": 14, "was": [], "page": "/pricing"},
    {"id": "soc2", "label": "SOC 2 report", "type": "choice", "choices": ["Type I", "Type II"], "value": FACTS["soc2"], "was": [], "page": "/security"},
    {"id": "region", "label": "Data region", "type": "choice", "choices": ["EU", "US"], "value": "EU", "was": [], "page": "/security"},
    {"id": "founded", "label": "Founded", "type": "year", "value": int(FACTS["founded"]), "was": [], "page": "/about"},
]
BY_ID = {f["id"]: f for f in REGISTRY}
PLAN = r"(Starter|Team|Agency)"
BETWEEN = r"(?:(?!Starter|Team|Agency)[^.$])"  # up to the price, without passing another plan's name
READERS = [  # (pattern, group that names the fact or None, the fact, group with the value)
    (re.compile(PLAN + r"\b" + BETWEEN + r"{0,25}\$(\d+)", re.I), 1, "price_", 2),
    (re.compile(r"\$(\d+)\s*(?:/|a )\s*month for the " + PLAN, re.I), 2, "price_", 1),
    (re.compile(r"\bfrom \$(\d+) a month", re.I), None, "price_starter", 1),
    (re.compile(r"\b(\d+)-day (?:free )?trial", re.I), None, "trial_days", 1),
    (re.compile(r"\bSOC 2 (Type I{1,2})\b"), None, "soc2", 1),
    (re.compile(r"\bhost(?:s|ed)(?: data| it)? in the (EU|US)\b"), None, "region", 1),
    (re.compile(r"\bfounded in (\d{4})\b", re.I), None, "founded", 1),
]


def read(text):
    """[(fact, value, the words around it)] for every registered fact a text states."""
    out, seen = [], set()
    for rx, name, fact, val in READERS:
        for m in rx.finditer(text or ""):
            fid = fact + m.group(name).lower() if name else fact
            v = int(m.group(val)) if m.group(val).isdigit() else m.group(val)
            if (fid, v, m.start(val)) in seen:
                continue
            seen.add((fid, v, m.start(val)))
            a, b = max(0, m.start() - 30), min(len(text), m.end() + 30)
            out.append((fid, v, ("…" if a else "") + text[a:b].strip() + ("…" if b < len(text) else "")))
    return out


def _structured(raw):
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        return []
    out = []
    for item in data if isinstance(data, list) else [data]:
        if not isinstance(item, dict):
            continue
        offers = item.get("offers")
        if isinstance(offers, dict) and str(offers.get("price", "")).isdigit():
            out.append(("price_team", int(offers["price"]), f'"price": "{offers["price"]}"'))
        if str(item.get("foundingDate", ""))[:4].isdigit():
            out.append(("founded", int(str(item["foundingDate"])[:4]), f'"foundingDate": "{item["foundingDate"]}"'))
    return out


def statements(crawl, outside):
    """Every place a registered fact is stated: {fact, value, where, part, words, ours}. On an outside
    page only sentences about the brand count; a comparison table does not say whose price is whose."""
    out, seen = [], set()

    def add(rows, where, part, ours):
        for fid, v, words in rows:
            if (fid, v, where, part) not in seen:
                seen.add((fid, v, where, part))
                out.append({"fact": fid, "value": v, "where": where, "part": part, "words": words, "ours": ours})
    for path, r in sorted(crawl["pages"].items()):
        if r.get("status") != 200 or r.get("chain"):
            continue
        add(read(r.get("text")), path, "text", True)
        add(read(r.get("desc")), path, "description", True)
        for raw in r.get("jsonld", []):
            add(_structured(raw), path, "structured data", True)
    for url, page in sorted(outside.items()):
        body = C.parse(re.sub(r"<table>.*?</table>", ". ", page, flags=re.S))["text"]
        if "tallyworks" in body.lower():
            near = " ".join(s for s in re.split(r"(?<=[.])\s+", body) if "tallyworks" in s.lower())
            add(read(near), url, "text", False)
    return out


def check(fact, value):
    """The value in its own type, or ValueError in words a person can act on."""
    f = BY_ID[fact]
    if f["type"] == "choice":
        if value not in f["choices"]:
            raise ValueError(f"{f['label']} must be one of {', '.join(f['choices'])}")
        return value
    lo, hi = {"money": (1, 100000), "days": (1, 365), "year": (1900, 2100)}[f["type"]]
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise ValueError(f"{f['label']} must be a whole number from {lo} to {hi}")
    return value


def show(fact, value):
    f = BY_ID[fact]
    return f"${value} a month" if f["type"] == "money" else f"{value} days" if f["type"] == "days" else f"SOC 2 {value}" if fact == "soc2" else str(value)


def said(cells, fact, values):
    """How the sampled answers state a fact: {value: runs}, and the wrong ones with their sources."""
    out, wrong = {}, {}
    for c in cells:
        for a in c["answers"]:
            for fid, v, _ in read(a["text"]):
                if fid != fact:
                    continue
                out[v] = out.get(v, 0) + a["n"]
                if v != values[fact]:
                    w = wrong.setdefault((v, tuple(a["citations"])), {"value": v, "citations": a["citations"], "runs": 0, "cells": []})
                    w["runs"] += a["n"]
                    w["cells"].append([c["q"], c["engine"]])
    return out, sorted(wrong.values(), key=lambda w: -w["runs"])


def origins(wrong, stated):
    """For each wrong statement in an answer, the pages that say the same: cited ones first."""
    for w in wrong:
        same = [s for s in stated if s["value"] == w["value"]]
        cited = [s for s in same if (ORIGIN + s["where"] if s["ours"] else s["where"]) in w["citations"]]
        w["from"] = sorted({(s["where"], s["ours"]) for s in (cited or same)})
        w["cited"] = bool(cited)
    return wrong


def impact(fact, value, stated, cells):
    """What a new value would make out of date: places on the site, outside pages, and answers."""
    check(fact, value)
    old = [s for s in stated if s["fact"] == fact and s["value"] != value]
    return {"site": [s for s in old if s["ours"]], "outside": [s for s in old if not s["ours"]],
            "runs": sum(n for v, n in said(cells, fact, {fact: value})[0].items() if v != value)}


def letter(url, wrong, values):
    """A correction request to the publisher of an outside page. Facts only, from the registry."""
    lines = [f"- It says {show(s['fact'], s['value'])} for {BY_ID[s['fact']]['label']}. The current value is {show(s['fact'], values[s['fact']])}: "
             f"{ORIGIN}{BY_ID[s['fact']]['page']}" for s in wrong]
    return (f"Subject: Correction for {url.split('//')[1]}\n\nHello,\n\nYour page about Tallyworks has {'a detail' if len(lines) == 1 else 'details'} that {'is' if len(lines) == 1 else 'are'} "
            "out of date:\n\n" + "\n".join(lines) + f"\n\nCould you update it? We can confirm anything you need.\n\nTallyworks\nhttps://{DOMAIN}\n")
