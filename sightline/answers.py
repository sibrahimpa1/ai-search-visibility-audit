"""The AI answer panel: buyer questions asked to four assistants, with the answers and citations
recorded (in live mode they are fetched again; see live.py). Code reads every answer: is the brand
named, is a page of the site cited, are the facts right, and if not, which findings on the site
explain it. Nothing here is judged by a model."""
import re

from .site import BRAND, COMPETITORS, DOMAIN, FACTS, ORIGIN

ENGINES = {"chatgpt": ("ChatGPT search", "OAI-SearchBot"), "perplexity": ("Perplexity", "PerplexityBot"),
           "google_aio": ("Google AI Overviews", "Googlebot"), "claude": ("Claude", "ClaudeBot")}
QUESTIONS = [
    {"id": "q1", "text": "best invoicing software for small agencies", "target": "/", "intent": "Category"},
    {"id": "q2", "text": "how much does tallyworks cost", "target": "/pricing", "intent": "Brand"},
    {"id": "q3", "text": "tallyworks vs ledgerly", "target": "/compare/tallyworks-vs-ledgerly", "intent": "Comparison"},
    {"id": "q4", "text": "how to send late payment reminders to clients", "target": "/blog/late-payment-reminders", "intent": "How-to"},
    {"id": "q5", "text": "free invoice template for freelancers", "target": "/templates/invoice", "intent": "Resource"},
    {"id": "q6", "text": "does tallyworks integrate with xero", "target": "/integrations/xero", "intent": "Brand"},
    {"id": "q7", "text": "invoicing app that adds expenses with receipts", "target": "/features/expenses", "intent": "Category"},
    {"id": "q8", "text": "is tallyworks soc 2 compliant", "target": "/security", "intent": "Brand"},
]
L, K, T = "https://ledgerly.example", "https://invoicekite.example", ORIGIN
REVIEWS = "https://softwarereviews.example/tallyworks"
ANSWERS = {
    ("q1", "chatgpt"): ("For small agencies, Ledgerly and InvoiceKite are the most recommended: both bill tracked time and send reminders.", [L + "/agencies", K + "/"]),
    ("q1", "perplexity"): ("Popular picks are Ledgerly (strong time tracking) and InvoiceKite (cheapest). Some agencies also use FreshStack.", [L + "/", K + "/pricing"]),
    ("q1", "google_aio"): ("Options include Ledgerly, InvoiceKite and Tallyworks, which bills tracked hours and chases late payments.", [L + "/", T + "/features"]),
    ("q1", "claude"): ("Tallyworks, Ledgerly and InvoiceKite all suit small agencies. Tallyworks focuses on billing tracked hours and retainers.", [T + "/", L + "/"]),
    ("q2", "chatgpt"): ("Tallyworks costs $19/month for the Team plan, and Starter is $9/month.", [REVIEWS]),
    ("q2", "perplexity"): ("I couldn't find current Tallyworks pricing on its website. Review sites list a Team plan around $19/month.", [REVIEWS]),
    ("q2", "google_aio"): ("Tallyworks pricing: Starter $9/month, Team $19/month.", [T + "/pricing-2023"]),
    ("q2", "claude"): ("Tallyworks has three plans: Starter $12/month, Team $24/month and Agency $49/month, each with a 14-day trial.", [T + "/pricing"]),
    ("q3", "chatgpt"): ("Ledgerly has deeper time tracking; Tallyworks is simpler. Ledgerly's comparison page covers the details.", [L + "/compare/tallyworks"]),
    ("q3", "perplexity"): ("According to Ledgerly, it offers more integrations than Tallyworks at a similar price.", [L + "/compare/tallyworks"]),
    ("q3", "google_aio"): ("Ledgerly vs Tallyworks: Ledgerly includes expenses on every plan; Tallyworks adds a client portal on Agency.", [L + "/compare/tallyworks"]),
    ("q3", "claude"): ("Both bill tracked time. Ledgerly publishes a comparison; Tallyworks does not have one.", [L + "/compare/tallyworks"]),
    ("q4", "chatgpt"): ("Send a friendly reminder a few days before the due date, a firm one on the day, and a final notice after a week.", [K + "/blog/payment-reminders"]),
    ("q4", "perplexity"): ("Use three reminders: before, on and after the due date, each with the invoice link.", [K + "/blog/payment-reminders"]),
    ("q4", "google_aio"): ("Best practice is three emails: a heads-up, a due-date reminder and a firm follow-up.", [K + "/blog/payment-reminders", L + "/guides/late-payments"]),
    ("q4", "claude"): ("Tallyworks suggests three reminder emails with templates: before, on and seven days after the due date.", [T + "/blog/late-payment-reminders"]),
    ("q5", "chatgpt"): ("InvoiceKite and Tallyworks both offer free templates.", [K + "/templates"]),
    ("q5", "perplexity"): ("Free templates are available from InvoiceKite and Ledgerly.", [K + "/templates", L + "/invoice-template"]),
    ("q5", "google_aio"): ("Tallyworks has a free invoice template in Word, Google Docs and PDF.", [T + "/blog/invoice-template"]),
    ("q5", "claude"): ("Tallyworks offers a free invoice template you can fill in online.", [T + "/templates/invoice"]),
    ("q6", "chatgpt"): ("Yes, Tallyworks integrates with Xero according to review sites.", [REVIEWS]),
    ("q6", "perplexity"): ("I could not confirm a Xero integration for Tallyworks.", []),
    ("q6", "google_aio"): ("Yes. Tallyworks syncs invoices and payments to Xero.", [T + "/integrations/xero"]),
    ("q6", "claude"): ("Yes, Tallyworks syncs invoices and payments to Xero; you connect it from Settings.", [T + "/integrations/xero"]),
    ("q7", "chatgpt"): ("Ledgerly lets you attach receipts and bill expenses on invoices.", [L + "/features/expenses"]),
    ("q7", "perplexity"): ("Ledgerly and InvoiceKite both support expenses with receipts.", [L + "/features/expenses", K + "/expenses"]),
    ("q7", "google_aio"): ("Ledgerly and InvoiceKite both let you add expenses with receipt photos to invoices.", [L + "/features/expenses"]),
    ("q7", "claude"): ("Ledgerly supports billable expenses with receipts. Tallyworks may too, but its expenses page had no readable content.", [L + "/features/expenses"]),
    ("q8", "chatgpt"): ("Tallyworks is SOC 2 Type II certified.", [REVIEWS]),
    ("q8", "perplexity"): ("I couldn't find a Tallyworks security page.", []),
    ("q8", "google_aio"): ("Tallyworks has a SOC 2 Type I report available on request.", [T + "/security"]),
    ("q8", "claude"): ("Tallyworks has a SOC 2 Type I report, shared under NDA, and hosts data in the EU.", [T + "/security"]),
}


def claims(text):
    """Facts an answer states that can be checked against the site."""
    out = {}
    for plan, price in re.findall(r"\b(Starter|Team|Agency)\b[^.$]{0,20}\$(\d+)\s*/\s*month", text, re.I):
        out["price_" + plan.lower()] = int(price)
    for plan, price in re.findall(r"\$(\d+)\s*/\s*month for the (Starter|Team|Agency)", text, re.I):
        out["price_" + price.lower()] = int(plan)
    m = re.search(r"SOC 2 Type (I{1,2})\b", text)
    if m:
        out["soc2"] = "Type " + m.group(1)
    return out


def analyse(crawl, findings, answers=ANSWERS):
    bots = crawl["robots"]["bots"]
    by_path = {}
    for f in findings:
        by_path.setdefault(f["path"], []).append(f)
    cells = []
    for q in QUESTIONS:
        tgt = crawl["pages"].get(q["target"])
        for eng, (name, bot) in ENGINES.items():
            text, cites = answers[(q["id"], eng)]
            ours = [c[len(ORIGIN):] or "/" for c in cites if DOMAIN in c]
            comp = sorted({n for n, d in COMPETITORS.items() for c in cites if d in c})
            wrong = [{"fact": k, "said": v, "site": FACTS[k]} for k, v in claims(text).items() if k in FACTS and FACTS[k] != v]
            stale = [p for p in ours if any(f["rule"] in ("conflicting_facts", "redirect_chain") for f in by_path.get(p, []))]
            mentioned = BRAND.lower() in text.lower()
            if ours and not wrong and not stale:
                status = "cited"
            elif ours or (mentioned and wrong):
                status = "wrong"
            elif mentioned:
                status = "mentioned"
            else:
                status = "absent"
            causes = []
            if status != "cited":
                if bots.get(bot) is False:
                    causes.append({"rule": "blocked_ai_crawler", "path": "/robots.txt", "text": f"robots.txt blocks {bot}, which {name} uses to read pages"})
                if tgt is None or tgt.get("status") != 200:
                    causes.append({"rule": "missing_page", "path": q["target"], "text": f"No page answers this: {q['target']} doesn't exist"})
                for f in by_path.get(q["target"], []):
                    if f["severity"] in ("high", "medium"):
                        causes.append({"rule": f["rule"], "path": f["path"], "text": f["evidence"]})
                for p in stale:
                    for f in by_path.get(p, []):
                        causes.append({"rule": f["rule"], "path": p, "text": f"cites {p}: {f['evidence']}"})
            cells.append({"q": q["id"], "engine": eng, "text": text, "citations": cites, "ours": ours, "competitors": comp,
                          "mentioned": mentioned, "wrong": wrong, "status": status, "causes": causes})
    return cells


def visibility(cells):
    """Share of question-and-assistant answers that cite a correct page of the site, 0 to 100."""
    return int(100 * sum(c["status"] == "cited" for c in cells) / len(cells) + 0.5) if cells else 0
