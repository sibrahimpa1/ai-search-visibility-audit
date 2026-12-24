"""Who gets cited instead, and what their page has that ours lacks. Every page the assistants cite is
read by the same parser as the site, and compared with the page that should have answered."""
import html
import json
import re
from datetime import date

from . import crawl as C
from .panel import LIST
from .site import DOMAIN, ORIGIN, filler

L, K, REVIEW = "https://ledgerly.example", "https://invoicekite.example", "https://softwarereviews.example/tallyworks"
NAMES = {"ledgerly.example": ("Ledgerly", "competitor"), "invoicekite.example": ("InvoiceKite", "competitor"),
         "softwarereviews.example": ("Software Reviews", "independent"), "agencytoolbox.example": ("Agency Toolbox", "independent"),
         DOMAIN: ("Tallyworks", "ours")}
STOP = set("a an and are best can do does for from how i in is it much of on or our software that the they to vs we what which with you your tallyworks".split())


def _page(title, lead, heads=(), rows=(), updated=None, types=(), words=260):
    ld = "".join('<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": t, **({"dateModified": updated} if updated else {})})
                 + "</script>" for t in types)
    table = "<table>" + "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>" for r in rows) + "</table>" if rows else ""
    return (f"<!doctype html><html><head><title>{html.escape(title)}</title>{ld}</head><body><main><h1>{html.escape(title)}</h1><p>{html.escape(lead)}</p>"
            + "".join(f"<h2>{html.escape(h)}</h2>" for h in heads) + table + f"<p>{filler(words).replace('Tallyworks', 'It')}</p></main></body></html>")


def outside():
    """The pages assistants cite that are not ours, as they would be fetched."""
    return {
        L + "/": _page("Ledgerly: invoicing and time tracking", "Ledgerly is invoicing software for small agencies that bill by the hour.", types=["SoftwareApplication"]),
        L + "/agencies": _page("Invoicing software for small agencies", "Ledgerly is invoicing software built for small agencies: bill tracked time, retainers and expenses.",
                               ["What small agencies need from invoicing software", "How agencies use Ledgerly"],
                               [("Plan", "Price", "People"), ("Solo", "$10", "1"), ("Agency", "$29", "15")], "2026-10-20", ["Article"], 420),
        L + "/compare/tallyworks": _page("Ledgerly vs Tallyworks", "Ledgerly and Tallyworks both bill tracked time. Ledgerly includes expenses on every plan. Tallyworks Team costs $19 a month.",
                                         ["Tallyworks vs Ledgerly: pricing", "Time tracking", "Expenses"],
                                         [("", "Ledgerly", "Tallyworks"), ("Team price", "$29", "$19"), ("Expenses", "Yes", "Yes")], "2026-08-02", ["Article"], 380),
        L + "/guides/late-payments": _page("How to handle late payments", "Send a reminder before the due date, on the day, and a week after.",
                                           ["When to send late payment reminders"], (), "2026-05-11", ["Article"], 500),
        L + "/invoice-template": _page("Invoice template", "Download an invoice template for freelancers.", (), (), "2026-03-01"),
        L + "/features/expenses": _page("Expenses with receipts", "Add expenses with a photo of the receipts and put them on the next invoice.",
                                        ["How do expenses reach an invoice?"], (), "2026-09-01", ["Article"], 300),
        K + "/": _page("InvoiceKite", "Simple invoicing for freelancers and small teams.", types=["SoftwareApplication"]),
        K + "/pricing": _page("InvoiceKite pricing", "Invoicing for small agencies from $7 a month.", (), [("Plan", "Price"), ("Kite", "$7"), ("Kite Pro", "$15")], "2026-11-02"),
        K + "/blog/payment-reminders": _page("How to send late payment reminders to clients",
                                             "Send late payment reminders to clients three days before the due date, on the day, and seven days after.",
                                             ["When should you send late payment reminders?", "What should the email to clients say?"],
                                             [("When", "Tone"), ("3 days before", "Friendly"), ("On the day", "Neutral"), ("7 days after", "Firm")], "2026-10-15",
                                             ["Article", "FAQPage"], 640),
        K + "/templates": _page("Free invoice template for freelancers", "A free invoice template for freelancers in Word, Google Docs, Excel and PDF.",
                                ["Which free invoice template should freelancers use?"], [("Format", "Size"), ("Word", "24 KB"), ("PDF", "80 KB")], "2026-11-10", ["Article"], 300),
        K + "/expenses": _page("Expenses", "Photograph receipts and add the expenses to an invoice.", (), (), "2026-06-18", (), 220),
        REVIEW: _page("Tallyworks review", "Tallyworks is invoicing software for small agencies. The Tallyworks Team plan is $19 a month and Starter is $9. "
                      "Tallyworks is SOC 2 Type II certified. Tallyworks connects to Xero and QuickBooks.",
                      ["How much does Tallyworks cost?", "Does Tallyworks integrate with Xero?", "Is Tallyworks SOC 2 compliant?"],
                      [("Plan", "Price"), ("Starter", "$9"), ("Team", "$19")], "2025-02-10", ["Article"], 450),
        LIST: _page("Best invoicing software for small agencies", "The best invoicing software for small agencies in 2026: Ledgerly, then InvoiceKite.",
                    ["Best free invoice template for freelancers"], [("Rank", "Tool"), ("1", "Ledgerly"), ("2", "InvoiceKite")], "2026-11-28", ["Article"], 700),
    }


class _Shape(C.PageParser):
    """The page parser, plus what makes a page easy to quote."""

    def __init__(self):
        super().__init__()
        self.tables, self.h2, self._h = 0, [], None

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        self.tables += tag == "table"
        if tag in ("h2", "h3"):
            self._h = []

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        if tag in ("h2", "h3") and self._h is not None:
            self.h2.append("".join(self._h).strip())
            self._h = None

    def handle_data(self, data):
        super().handle_data(data)
        if self._h is not None:
            self._h.append(data)


def _stem(w):
    return re.sub(r"(ing|es|s)$", "", w) if len(w) > 4 else w


def terms(text):
    return {_stem(w) for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in STOP}


def covers(text, question):
    need = terms(question)
    return bool(need) and len(need & terms(text)) >= 0.6 * len(need)


def profile(body, question, today, rec=None):
    """What a page offers someone who asks this question."""
    p = _Shape()
    p.feed(body)
    base = C.parse(body)
    dates, types = [], []
    for raw in p.jsonld:
        try:
            item = json.loads(raw)
        except (ValueError, RecursionError):
            continue
        for x in item if isinstance(item, list) else [item]:
            if isinstance(x, dict):
                types += [x["@type"]] if isinstance(x.get("@type"), str) else []
                dates += [str(x[k])[:10] for k in ("dateModified", "datePublished") if x.get(k)]
    m = re.search(r"<p>(.*?)</p>", body, re.S)
    lead = " ".join(re.sub(r"<[^>]+>", " ", m.group(1)).split()[:45]) if m else ""
    age = (today - date.fromisoformat(max(dates))).days if dates and re.fullmatch(r"\d{4}-\d\d-\d\d", max(dates)) else None
    return {"answer_first": covers(lead, question), "question_heading": any(covers(h, question) for h in p.h1 + p.h2), "table": p.tables > 0,
            "age_days": age, "words": base["words"], "types": sorted(set(types))}


FEATURES = [("answer_first", "Answers in the first lines"), ("question_heading", "Heading asks the question"), ("table", "Has a table"),
            ("fresh", "Updated in the last 6 months"), ("depth", "300 words or more"), ("schema", "Valid structured data")]


def marks(prof):
    return {"answer_first": prof["answer_first"], "question_heading": prof["question_heading"], "table": prof["table"],
            "fresh": prof["age_days"] is not None and prof["age_days"] <= 183, "depth": prof["words"] >= 300, "schema": bool(prof["types"])}


def compare(ours, theirs):
    """What their page has that ours lacks. ours is None when the site has no page for the question."""
    a, b = marks(ours) if ours else {k: False for k, _ in FEATURES}, marks(theirs)
    return [{"id": k, "label": label, "ours": a[k], "theirs": b[k]} for k, label in FEATURES]


def kind(url):
    host = url.split("/")[2]
    return NAMES.get(host, (host, "independent"))


def cited(cells):
    """Every page cited in these sampled answers: how many runs, for which questions."""
    out = {}
    for c in cells:
        for a in c["answers"]:
            for u in dict.fromkeys(a["citations"]):
                name, what = kind(u)
                r = out.setdefault(u, {"url": u, "name": name, "kind": what, "runs": 0, "by": {}})
                r["runs"] += a["n"]
                k = f"{c['q']}|{c['engine']}"
                r["by"][k] = r["by"].get(k, 0) + a["n"]
    return sorted(out.values(), key=lambda r: (-r["runs"], r["url"]))


def target_body(web, path):
    st, _, body = web.get(ORIGIN + path)
    return body if st == 200 else None
