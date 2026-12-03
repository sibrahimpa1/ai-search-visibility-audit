"""A synthetic website for the demo: Tallyworks, made-up invoicing software for small agencies.
The site is served by FakeWeb exactly like a real server would answer (status, headers, body),
so the crawler cannot tell it apart from HTTP. Faults are planted the way they appear on real
sites, and PLANTED lists every one, so the evals can check the audit finds them all and nothing else."""
import copy
import html
import json

DOMAIN = "tallyworks.example"
ORIGIN = "https://" + DOMAIN
BRAND = "Tallyworks"
COMPETITORS = {"Ledgerly": "ledgerly.example", "InvoiceKite": "invoicekite.example"}

NAV = [("/", "Home"), ("/features", "Features"), ("/pricing", "Pricing"), ("/integrations", "Integrations"),
       ("/blog", "Blog"), ("/templates/invoice", "Invoice template"), ("/faq", "FAQ")]
FOOTER = [("/about", "About"), ("/security", "Security"), ("/contact", "Contact"), ("/careers", "Careers"), ("/de/", "Deutsch")]

WORDS = ("Tallyworks sends invoices for small agencies and freelancers, tracks the hours behind them and chases late "
         "payments politely so you do not have to. Every invoice carries your branding, your payment terms and the "
         "time entries it bills, and clients pay by card or bank transfer from a link in the email. ").split()


def filler(n, seed=0):
    return " ".join(WORDS[(i + seed) % len(WORDS)] for i in range(n))


ORG = {"@context": "https://schema.org", "@type": "Organization", "name": BRAND, "url": ORIGIN + "/",
       "logo": ORIGIN + "/img/logo.png", "foundingDate": "2019", "sameAs": ["https://www.linkedin.com/company/tallyworks-example"]}
APP = {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": BRAND, "applicationCategory": "BusinessApplication",
       "operatingSystem": "Web", "offers": {"@type": "Offer", "price": "24", "priceCurrency": "USD"}}


def article(path, headline, date):
    return {"@context": "https://schema.org", "@type": "Article", "headline": headline, "datePublished": date,
            "author": {"@type": "Person", "name": "Rhea Malik"}, "mainEntityOfPage": ORIGIN + path}


FAQ_ITEMS = [
    ("Can I bill hours from the time tracker?", "Yes. Pick the time entries when you create an invoice and each one becomes a line item with its date, person and rate."),
    ("Which payment methods can my clients use?", "Card payments through Stripe and bank transfers. The pay link in every invoice email shows both."),
    ("Is there a free trial?", "Every plan has a 14-day free trial. No card is needed to start."),
    ("Can I send invoices in German?", "Yes. Invoices, reminders and the client portal are available in English and German."),
]


def page(path, title, desc, body, *, h1=None, h1s=None, canonical=None, robots=None, jsonld=(), raw_jsonld=(), imgs=(),
         hreflang=(), lang="en", nav=True, scripts=()):
    head = [f"<title>{html.escape(title)}</title>"] if title else []
    if desc:
        head.append(f'<meta name="description" content="{html.escape(desc)}">')
    if robots:
        head.append(f'<meta name="robots" content="{robots}">')
    head.append(f'<link rel="canonical" href="{ORIGIN + (canonical or path)}">')
    for hl, href in hreflang:
        head.append(f'<link rel="alternate" hreflang="{hl}" href="{ORIGIN + href}">')
    for j in jsonld:
        head.append('<script type="application/ld+json">' + json.dumps(j) + "</script>")
    for raw in raw_jsonld:
        head.append('<script type="application/ld+json">' + raw + "</script>")
    for s in scripts:
        head.append(f'<script src="{s}" defer></script>')
    heads = h1s if h1s is not None else ([h1 or title.split(" | ")[0]] if (h1 or title) else [])
    top = "".join(f"<h1>{html.escape(h)}</h1>" for h in heads[:1])
    rest = "".join(f"<h1>{html.escape(h)}</h1>" for h in heads[1:])
    images = "".join(
        f'<img src="{i["src"]}"' + (f' alt="{html.escape(i["alt"])}"' if i.get("alt") is not None else "") +
        (f' width="{i["w"]}" height="{i["h"]}"' if i.get("w") else "") + (f' loading="{i["loading"]}"' if i.get("loading") else "") + ">"
        for i in imgs)
    navh = ("<nav>" + "".join(f'<a href="{h}">{t}</a>' for h, t in NAV) + "</nav>") if nav else ""
    foot = "<footer>" + "".join(f'<a href="{h}">{t}</a>' for h, t in FOOTER) + "</footer>"
    return (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">' + "".join(head) + "</head><body>" + navh +
            "<main>" + images + top + body + rest + "</main>" + foot + "</body></html>")


def p(*texts):
    return "".join(f"<p>{t}</p>" for t in texts)


def links(*items):
    return "<ul>" + "".join(f'<li><a href="{h}">{t}</a></li>' for h, t in items) + "</ul>"


def build():
    """Returns {path: (status, headers, body)} plus assets {path: bytes}. Paths are relative to ORIGIN."""
    r = {}

    def ok(path, body):
        r[path] = (200, {"content-type": "text/html; charset=utf-8"}, body)

    def redirect(path, to, code=301):
        r[path] = (code, {"location": ORIGIN + to}, "")

    hero = {"src": "/img/hero-invoice.webp", "alt": "An invoice with tracked hours", "w": 1200, "h": 640}
    ok("/", page("/", "Invoicing for Small Agencies | Tallyworks",
                 "Send branded invoices, bill tracked hours and chase late payments automatically. Plans from $12 a month.",
                 p(filler(170), "See <a href='/features/recurring-invoices'>recurring invoices</a>, <a href='/features/time-tracking'>time tracking</a>, "
                   "<a href='/integrations/quickbooks'>QuickBooks sync</a> and our guide on <a href='/blog/how-to-write-an-invoice'>how to write an invoice</a>."),
                 h1="Invoices your clients pay on time", jsonld=[ORG, APP], imgs=[hero]))
    # PLANTED: pricing page carries noindex left over from staging
    ok("/pricing", page("/pricing", "Pricing | Tallyworks", "Starter $12, Team $24 and Agency $49 a month. 14-day free trial on every plan.",
                        p("Starter: $12/month for one person.", "Team: $24/month for up to ten people, with time tracking and reminders.",
                          "Agency: $49/month with client portal, German invoices and priority support.", filler(170, 3)),
                        h1="Simple pricing", robots="noindex, follow", jsonld=[APP]))
    # PLANTED: an old pricing page is still live and says the Team plan costs $19
    ok("/pricing-2023", page("/pricing-2023", "Tallyworks Pricing 2023", "Tallyworks plans and prices.",
                             p("Team: $19/month for up to ten people.", "Starter: $9/month.", filler(170, 5)), h1="Pricing"))
    # PLANTED: redirect chain with a temporary hop
    redirect("/old-pricing", "/plans", 301)
    redirect("/plans", "/pricing", 302)
    # PLANTED: hero image is lazy-loaded, has no dimensions and is far over the weight budget
    ok("/features", page("/features", "Features | Tallyworks", "Recurring invoices, time tracking, expenses and payment reminders in one place.",
                         p(filler(170, 7)) + links(("/features/recurring-invoices", "Recurring invoices"), ("/features/time-tracking", "Time tracking"),
                                                   ("/features/expenses", "Expenses")),
                         imgs=[{"src": "/img/features-collage.png", "alt": "Screens of the Tallyworks app", "loading": "lazy"}]))
    ok("/features/recurring-invoices", page("/features/recurring-invoices", "Recurring Invoices | Tallyworks",
                                            "Bill retainers on a schedule. Tallyworks sends each recurring invoice and reminds clients who have not paid.",
                                            p(filler(170, 11)), h1="Recurring invoices that send themselves",
                                            imgs=[{"src": "/img/recurring.webp", "alt": "A monthly retainer schedule", "w": 960, "h": 540}]))
    # PLANTED: two H1 headings
    ok("/features/time-tracking", page("/features/time-tracking", "Time Tracking | Tallyworks",
                                       "Track hours per client and project, then bill them on the next invoice in two clicks.",
                                       p(filler(170, 13)), h1s=["Time tracking", "Bill every hour you track"]))
    # PLANTED: the page renders only with JavaScript, so AI crawlers see an empty page
    ok("/features/expenses", page("/features/expenses", "Expenses | Tallyworks", "Add expenses to invoices with receipts attached.",
                                  '<div id="root"></div>', h1s=[], scripts=["/assets/expenses-app.js"]))
    ok("/integrations", page("/integrations", "Integrations | Tallyworks", "Connect Tallyworks to QuickBooks, Xero and your payment provider.",
                             p(filler(170, 17)) + links(("/integrations/quickbooks", "QuickBooks"), ("/integrations/xero", "Xero"))))
    ok("/integrations/quickbooks", page("/integrations/quickbooks", "QuickBooks Integration | Tallyworks",
                                        "Sync invoices, payments and clients to QuickBooks Online every fifteen minutes.",
                                        p(filler(170, 19)), h1="Tallyworks for QuickBooks Online"))
    # PLANTED: thin page
    ok("/integrations/xero", page("/integrations/xero", "Xero Integration | Tallyworks", "Sync Tallyworks invoices to Xero.",
                                  p("Tallyworks syncs invoices and payments to Xero. Connect it from Settings.", filler(40, 23))))
    # PLANTED: in the sitemap but nothing links to it
    ok("/integrations/stripe", page("/integrations/stripe", "Stripe Payments | Tallyworks", "Let clients pay invoices by card through Stripe.",
                                    p(filler(170, 29))))
    ok("/blog", page("/blog", "Blog | Tallyworks", "Guides on invoicing, getting paid and running a small agency.",
                     links(("/blog/how-to-write-an-invoice", "How to write an invoice"), ("/blog/late-payment-reminders", "Late payment reminders that work"),
                           ("/blog/invoice-template", "Free invoice template"), ("/blog/tag/invoicing", "Invoicing"), ("/blog/tag/payments", "Payments")) + p(filler(170, 31))))
    ok("/blog/how-to-write-an-invoice", page("/blog/how-to-write-an-invoice", "How to Write an Invoice (With Examples) | Tallyworks",
                                             "What every invoice needs, from the invoice number to payment terms, with a worked example.",
                                             p(filler(220, 37)), jsonld=[article("/blog/how-to-write-an-invoice", "How to write an invoice", "2026-09-14")]))
    # PLANTED: canonical points to the blog index, so the post drops out of search
    ok("/blog/late-payment-reminders", page("/blog/late-payment-reminders", "Late Payment Reminders That Work | Tallyworks",
                                            "Three reminder emails, when to send them and what to say, with templates.",
                                            p(filler(200, 41)), canonical="/blog",
                                            jsonld=[article("/blog/late-payment-reminders", "Late payment reminders that work", "2026-10-02")]))
    # PLANTED: same title as the template page; links to the old pricing redirect
    ok("/blog/invoice-template", page("/blog/invoice-template", "Free Invoice Template | Tallyworks",
                                      "Download a free invoice template for freelancers in Word, Google Docs and PDF.",
                                      p(filler(170, 43), "Compare <a href='/old-pricing'>our plans</a> or read the <a href='/pricing-2023'>2023 pricing</a>.")))
    ok("/templates/invoice", page("/templates/invoice", "Free Invoice Template | Tallyworks",
                                  "A free invoice template you can fill in online and send as a PDF.", p(filler(170, 47)),
                                  imgs=[{"src": "/img/template.webp", "alt": "", "w": 800, "h": 1000}]))
    # PLANTED: tag pages share one title and have no description (a template fault)
    for tag in ("invoicing", "payments"):
        ok(f"/blog/tag/{tag}", page(f"/blog/tag/{tag}", "Blog | Tallyworks", None,
                                    links(("/blog/how-to-write-an-invoice", "How to write an invoice"), ("/blog/late-payment-reminders", "Late payment reminders")) + p(filler(170, 53)),
                                    h1=tag.capitalize()))
    # PLANTED: FAQ schema is invalid JSON (trailing comma)
    faq_html = "".join(f"<h3>{q}</h3><p>{a}</p>" for q, a in FAQ_ITEMS)
    bad = json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQ_ITEMS]})[:-2] + "],}"
    ok("/faq", page("/faq", "FAQ | Tallyworks", "Answers about billing hours, payment methods, the free trial and German invoices.",
                    faq_html + p(filler(120, 59)), h1="Frequently asked questions", raw_jsonld=[bad]))
    # PLANTED: no meta description
    ok("/security", page("/security", "Security | Tallyworks", None,
                         p("Tallyworks has a SOC 2 Type I report, available on request under NDA.",
                           "Data is encrypted in transit and at rest and hosted in the EU.", filler(170, 61))))
    ok("/about", page("/about", "About Us | Tallyworks", "Tallyworks was founded in 2019 by two agency owners tired of chasing invoices.",
                      p(filler(170, 67)), jsonld=[ORG]))
    ok("/contact", page("/contact", "Contact | Tallyworks", "Talk to the Tallyworks team about plans, migrations and support.", p(filler(170, 71))))
    # PLANTED: hreflang on the German page has no return link from the English home page
    ok("/de/", page("/de/", "Rechnungen für kleine Agenturen | Tallyworks", "Rechnungen schreiben, Stunden abrechnen und Zahlungen nachverfolgen.",
                    p(filler(170, 73)), lang="de", hreflang=[("de", "/de/"), ("en", "/")], h1="Rechnungen, die pünktlich bezahlt werden"))
    r["/careers"] = (404, {"content-type": "text/html"}, "<!doctype html><title>Not found</title><h1>Page not found</h1>")
    r["/llms.txt"] = (404, {"content-type": "text/plain"}, "Not found")
    # PLANTED: AI search crawlers blocked by a robots.txt copied from a 2023 template
    r["/robots.txt"] = (200, {"content-type": "text/plain"},
                        "User-agent: *\nDisallow: /app/\n\n# AI bots (added 2023)\nUser-agent: GPTBot\nUser-agent: OAI-SearchBot\nUser-agent: PerplexityBot\nDisallow: /\n\n"
                        f"Sitemap: {ORIGIN}/sitemap.xml\n")
    sm = ["/", "/features", "/features/recurring-invoices", "/features/time-tracking", "/features/expenses", "/pricing", "/integrations",
          "/integrations/quickbooks", "/integrations/xero", "/integrations/stripe", "/blog", "/blog/how-to-write-an-invoice",
          "/blog/late-payment-reminders", "/blog/invoice-template", "/templates/invoice", "/faq", "/security", "/about", "/contact", "/de/",
          "/old-pricing"]  # PLANTED: a redirect listed in the sitemap
    r["/sitemap.xml"] = (200, {"content-type": "application/xml"},
                         '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
                         "".join(f"<url><loc>{ORIGIN + u}</loc></url>" for u in sm) + "</urlset>")
    r["/assets/expenses-app.js"] = (200, {"content-type": "application/javascript"}, "/* app */")
    assets = {"/img/hero-invoice.webp": 96_000, "/img/features-collage.png": 2_480_000, "/img/recurring.webp": 74_000,
              "/img/template.webp": 61_000, "/img/logo.png": 8_000}
    return r, assets


PLANTED = [
    ("blocked_ai_crawler", "/robots.txt"), ("noindex", "/pricing"), ("sitemap_entry", "/pricing"), ("conflicting_facts", "/pricing-2023"),
    ("redirect_chain", "/old-pricing"), ("sitemap_entry", "/old-pricing"), ("lcp_lazy", "/features"), ("image_dimensions", "/features"),
    ("page_weight", "/features"), ("multiple_h1", "/features/time-tracking"), ("js_only", "/features/expenses"),
    ("thin_content", "/integrations/xero"), ("orphan", "/integrations/stripe"), ("canonical_elsewhere", "/blog/late-payment-reminders"),
    ("duplicate_title", "/blog/invoice-template"), ("duplicate_title", "/templates/invoice"), ("duplicate_title", "/blog/tag/invoicing"),
    ("duplicate_title", "/blog/tag/payments"), ("missing_description", "/blog/tag/invoicing"), ("missing_description", "/blog/tag/payments"),
    ("schema_invalid", "/faq"), ("missing_description", "/security"), ("broken_link", "/careers"), ("hreflang_return", "/de/"),
    ("duplicate_title", "/blog"), ("missing_alt", "/templates/invoice"), ("no_llms_txt", "/llms.txt"),
]
CONTROL = ["/features/recurring-invoices", "/integrations/quickbooks", "/blog/how-to-write-an-invoice", "/about", "/contact"]
FACTS = {"price_team": 24, "price_starter": 12, "price_agency": 49, "soc2": "Type I", "founded": "2019"}


class FakeWeb:
    """Answers like an HTTP server. Used by the crawler in place of urllib in the demo and the tests."""

    def __init__(self, routes=None, assets=None):
        if routes is None:
            routes, assets = build()
        self.routes, self.assets = routes, assets
        self.requests = []

    def copy(self):
        return FakeWeb(copy.deepcopy(self.routes), dict(self.assets))

    def get(self, url, ua="SightlineBot"):
        path = url[len(ORIGIN):] if url.startswith(ORIGIN) else url
        path = path.split("#")[0] or "/"
        self.requests.append(("GET", path, ua))
        return self.routes.get(path, (404, {"content-type": "text/html"}, "<!doctype html><title>Not found</title>"))

    def head_size(self, url):
        path = url[len(ORIGIN):] if url.startswith(ORIGIN) else url
        self.requests.append(("HEAD", path, ""))
        return self.assets.get(path)
