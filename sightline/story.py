"""The workspace the demo page opens on: ten weeks at Tallyworks, run on the real service with a
fake clock, so everything on the page came out of the same code as the API.

12 Oct to 2 Nov   four Mondays of answers before anything changes, and the audit
3 Nov             the first batch ships: crawlers unblocked, pricing indexable, small repairs
16 and 23 Nov     ChatGPT, Perplexity and Claude have re-read the site, then Google
23 Nov            two experiments start: the canonical fix, and a meta description for /security
10 to 14 Dec      a plugin update hides /integrations/xero; Monday's crawl raises it, Owen restores it
21 Dec, noon      now"""
import calendar

from .platform.store import Store
from .service import Forbidden, demo_service

LATER = {"F-canonical-blog-late-payment-reminders", "F-desc-security", "F-retire-pricing-2023", "F-title-invoice-template",
         "F-hero-features", "F-tag-template", "F-hreflang"}


def at(month, d, h, m=0):
    return float(calendar.timegm((2026, month, d, h, m, 0)))


def story():
    clock = [at(10, 12, 5, 30)]
    svc = demo_service(Store(clock=lambda: clock[0]))
    svc.site_versions[0] = (at(9, 1, 0), svc.site_versions[0][1], "as audited")

    def until(ts):
        while clock[0] < ts:
            due = svc.s.x("SELECT MIN(run_after) FROM jobs WHERE status IN ('queued','retry')").fetchone()[0]
            clock[0] = min(ts, max(clock[0] + 60, due if due is not None else ts))
            svc.jobs.run_due()
        svc.jobs.run_due()

    def monday(month, d):
        until(at(month, d, 6))
        if (month, d) >= (11, 2):
            svc.run_crawl(None, "baseline" if (month, d) == (11, 2) else "weekly")
        until(at(month, d, 12))
        svc.poll_answers(None)
        until(at(month, d, 12, 30))

    def refused(fn, *a):
        try:
            fn(*a)
        except Forbidden:
            return
        raise AssertionError("the demo expects this to be refused")

    def approve(fid):
        svc.approve("maya", fid)
        if "web" in svc.fixes[fid]["approvals"]:
            svc.approve("owen", fid)

    for month, d in ((10, 12), (10, 19), (10, 26)):
        monday(month, d)
    svc.adapters["Perplexity"].fail_next(1, RuntimeError("429 Too Many Requests from Perplexity"))
    monday(11, 2)

    until(at(11, 3, 10))
    refused(svc.approve, "dana", "F-robots")
    first = [f["id"] for f in svc.base["fixes"] if not f["ticket"] and f["id"] not in LATER]
    svc.approve("maya", "F-robots")
    refused(svc.ship, "maya", "F-robots")
    for fid in first:
        until(clock[0] + 120)
        approve(fid)
    until(at(11, 3, 15))
    svc.adapters["WordPress"].fail_next(1, ConnectionError("502 Bad Gateway from WordPress"))
    for fid in first:
        svc.ship("owen" if "web" in svc.fixes[fid]["approvals"] else "maya", fid)
    for d in (9, 16, 23):
        monday(11, d)

    until(at(11, 23, 13))
    for fid in ("F-canonical-blog-late-payment-reminders", "F-desc-security"):
        approve(fid)
        svc.start_experiment("maya", [fid])
    monday(11, 30)
    monday(12, 7)
    until(at(12, 10, 22, 15))
    st, hd, good = svc.web.routes["/integrations/xero"]
    svc.web.routes["/integrations/xero"] = (st, hd, good.replace("<title>", '<meta name="robots" content="noindex, follow"><title>', 1))
    svc.site_changed("SEO plugin 21.4 reset /integrations/xero to noindex")
    until(at(12, 14, 6, 5))
    svc.run_crawl(None, "weekly")
    until(at(12, 14, 9, 30))
    svc.web.routes["/integrations/xero"] = (st, hd, good)
    svc.site_changed("Owen Park restored indexing on /integrations/xero")
    svc.run_crawl("owen", "confirm")
    monday(12, 14)
    until(at(12, 18, 11))
    svc.approve("maya", "F-retire-pricing-2023")
    svc.approve("maya", "F-hero-features")
    svc.assign("maya", "T-content-integrations-xero", "Rhea Malik")
    monday(12, 21)
    return svc
