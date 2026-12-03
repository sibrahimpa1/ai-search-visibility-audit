"""From root causes to fixes ready to ship. Code writes every change it can decide (robots.txt,
redirects, canonical, schema, llms.txt); Claude drafts only words (meta descriptions, alt text,
content briefs), and code checks each draft against the site's own facts before it is offered.
Each fix is proved, not promised: it is applied to a copy of the site, the copy is crawled again,
and the findings that disappear are what the fix resolves."""
import hashlib
import html
import json
import re

from . import checks, crawl as C
from .answers import claims
from .site import BRAND, FACTS, FAQ_ITEMS, ORIGIN

OVERCLAIM = re.compile(r"\b(guaranteed?|#1|number one|best in the world|100% secure)\b", re.I)
TWO_KEYS = {"robots", "redirect", "indexing", "sitemap"}


def check_draft(kind, text, site_text):
    """Problems with a model draft. Empty list means it can be offered."""
    probs = []
    if kind == "description" and not 70 <= len(text) <= 160:
        probs.append(f"{len(text)} characters; a description should be 70 to 160")
    if kind == "alt" and (len(text) > 125 or text.lower().startswith(("image of", "picture of"))):
        probs.append("alt text should describe the image in under 125 characters, without 'image of'")
    for k, v in claims(text).items():
        if k in FACTS and FACTS[k] != v:
            probs.append(f"says {k.replace('_', ' ')} is {v}; the site says {FACTS[k]}")
    for n in re.findall(r"\b\d+(?:\.\d+)?\b", text):
        if not re.search(r"(?<![\d.])" + re.escape(n) + r"(?![\d.])", site_text):
            probs.append(f"the number {n} isn't on the site")
    if OVERCLAIM.search(text):
        probs.append(f'overclaims ("{OVERCLAIM.search(text).group(0)}")')
    return probs


def first_sentence(text, limit=155):
    s = re.split(r"(?<=[.!?])\s", text.strip())[0]
    return s if len(s) <= limit else s[:limit - 1].rsplit(" ", 1)[0] + "…"


def _sub(web, path, old, new, count=1):
    st, hd, body = web.routes[path]
    if old not in body:
        raise ValueError(f"{path}: expected text not found, the page changed since the audit")
    web.routes[path] = (st, hd, body.replace(old, new, count))


def _head(web, path, tag):
    _sub(web, path, "</head>", tag + "</head>")


def page_text(web, path):
    return C.parse(web.routes[path][2])["text"]


def faq_schema():
    return json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQ_ITEMS]}, indent=1)


def llms_txt(crawl_result):
    lines = [f"# {BRAND}", "", "> Invoicing for small agencies: branded invoices, billed hours, payment reminders.", "", "## Pages"]
    for path, r in sorted(crawl_result["pages"].items()):
        if checks.indexable(r, ORIGIN) and r.get("title"):
            lines.append(f"- [{r['title'].split(' | ')[0]}]({ORIGIN}{path})" + (f": {r['desc']}" if r.get("desc") else ""))
    return "\n".join(lines) + "\n"


def propose(crawl_result, findings, drafts):
    """The fix list. Each fix carries before/after, who must approve, and an apply step."""
    web_paths = crawl_result["pages"]
    rules = {(f["rule"], f["path"]) for f in findings}
    site_text = " ".join(r.get("text", "") for r in web_paths.values())
    fixes = []

    def fix(fid, title, kind, target, before, after, apply, owner="seo", source="code", note=None, ticket=False, draft=None):
        fixes.append({"id": fid, "title": title, "kind": kind, "target": target, "before": before, "after": after, "apply": apply,
                      "approvals": [] if ticket else (["seo", "web"] if kind in TWO_KEYS else ["seo"]), "owner": owner, "source": source,
                      "note": note, "ticket": ticket, "draft": draft})

    if any(r == "blocked_ai_crawler" for r, _ in rules):
        old = crawl_result["robots"]["text"]
        new = re.sub(r"# AI bots.*?(?=\n\n|\nSitemap)", "# AI search crawlers may read and cite the site", old, flags=re.S)
        fix("F-robots", "Let AI search crawlers read the site", "robots", "/robots.txt", old, new, ("file", "/robots.txt", new), owner="web",
            note="Keeps /app/ private. To opt out of model training only, block GPTBot and Google-Extended but allow OAI-SearchBot and PerplexityBot.")
    if ("noindex", "/pricing") in rules:
        fix("F-noindex", "Remove the staging noindex from /pricing", "indexing", "/pricing", '<meta name="robots" content="noindex, follow">', "(tag removed)",
            ("sub", "/pricing", '<meta name="robots" content="noindex, follow">', ""))
    if any(r == "conflicting_facts" for r, _ in rules):
        for _, pth in [x for x in rules if x[0] == "conflicting_facts"]:
            fix("F-retire-" + pth.strip("/"), f"Retire {pth} with a redirect to /pricing", "redirect", pth, f"{pth} 200 (Team $19/month)", f"{pth} 301 → /pricing",
                ("redirect", pth, "/pricing"), owner="web", note="Old prices are what assistants quote. Also update the one internal link to it.")
    for _, pth in [x for x in rules if x[0] == "redirect_chain"]:
        hops = web_paths[pth]["chain"]
        final = web_paths[pth]["final"]
        fix("F-chain-" + pth.strip("/"), f"Point {pth} straight at {final}", "redirect", pth,
            " → ".join([pth] + [f"{h['to']} ({h['status']})" for h in hops]), f"{pth} → {final} (301); " + "; ".join(f"{h['to']} → {final} (301)" for h in hops[:-1]),
            ("chain", pth, [h["to"] for h in hops[:-1]], final), owner="web")
    if any(r == "sitemap_entry" for r, p in rules if p != "/pricing"):
        bad = [p for r, p in rules if r == "sitemap_entry" and p != "/pricing"]
        fix("F-sitemap", "Drop redirects and errors from the sitemap", "sitemap", "/sitemap.xml", "\n".join(bad), "(removed)", ("sitemap", bad), owner="web")
    for _, pth in [x for x in rules if x[0] == "canonical_elsewhere"]:
        cur = web_paths[pth]["canonical"]
        fix("F-canonical-" + pth.strip("/").replace("/", "-"), f"Make {pth} canonical to itself", "indexing", pth,
            f'<link rel="canonical" href="{cur}">', f'<link rel="canonical" href="{ORIGIN + pth}">', ("sub", pth, f'href="{cur}"', f'href="{ORIGIN + pth}"'))
    for _, pth in [x for x in rules if x[0] == "broken_link"]:
        fix("F-broken-" + pth.strip("/"), f"Remove the footer link to {pth}", "html", "footer (all pages)", f'<a href="{pth}">…</a> → {web_paths[pth]["status"]}',
            "(link removed until the page exists)", ("sitewide", re.compile(f'<a href="{re.escape(pth)}">[^<]*</a>'), ""), owner="web")
    for _, pth in [x for x in rules if x[0] == "orphan"]:
        parent = pth.rsplit("/", 1)[0] or "/"
        label = web_paths[pth]["title"].split(" | ")[0]
        fix("F-orphan-" + pth.strip("/").replace("/", "-"), f"Link {pth} from {parent}", "html", parent, "(no link)", f'<li><a href="{pth}">{label}</a></li>',
            ("sub", parent, "</ul>", f'<li><a href="{pth}">{label}</a></li></ul>'))
    if ("duplicate_title", "/blog/tag/invoicing") in rules:
        d = drafts.get("desc:/blog/tag/*", "")
        probs = check_draft("description", d.format(tag="invoicing"), site_text)
        desc = d if not probs else "Posts about {tag} from the Tallyworks blog: guides on getting paid and running a small agency."
        fix("F-tag-template", "Give tag pages their own title and description", "meta", "/blog/tag/* (template)",
            '<title>Blog | Tallyworks</title>', '<title>Posts tagged {Tag} | Tallyworks Blog</title>\n<meta name="description" content="' + desc + '">',
            ("tags", desc), source="claude" if not probs else "code", draft={"text": d, "problems": probs})
    if ("duplicate_title", "/blog/invoice-template") in rules:
        fix("F-title-invoice-template", "Retitle the blog post so it stops competing with the template page", "meta", "/blog/invoice-template",
            "<title>Free Invoice Template | Tallyworks</title>", "<title>How to Fill In an Invoice Template | Tallyworks Blog</title>",
            ("sub", "/blog/invoice-template", "<title>Free Invoice Template | Tallyworks</title>", "<title>How to Fill In an Invoice Template | Tallyworks Blog</title>"))
    for _, pth in sorted(x for x in rules if x[0] == "missing_description" and not x[1].startswith("/blog/tag/")):
        d = drafts.get("desc:" + pth, "")
        probs = check_draft("description", d, site_text)
        use = d if (d and not probs) else first_sentence(web_paths[pth].get("lead") or web_paths[pth]["title"])
        fix("F-desc-" + pth.strip("/").replace("/", "-"), f"Add a meta description to {pth}", "meta", pth, "(none)", f'<meta name="description" content="{html.escape(use)}">',
            ("head", pth, f'<meta name="description" content="{html.escape(use)}">'), source="claude" if d and not probs else "code",
            draft={"text": d, "problems": probs} if d else None)
    for _, pth in [x for x in rules if x[0] == "schema_invalid"]:
        fix("F-schema-" + pth.strip("/"), f"Replace the broken FAQ schema on {pth}", "schema", pth, "FAQPage JSON-LD with a trailing comma",
            faq_schema(), ("schema", pth, faq_schema()), note="Built by code from the questions and answers visible on the page, so it can't say anything the page doesn't.")
    for _, pth in [x for x in rules if x[0] == "multiple_h1"]:
        second = web_paths[pth]["h1"][1]
        fix("F-h1-" + pth.strip("/").replace("/", "-"), f"Make the second H1 on {pth} an H2", "html", pth, f"<h1>{second}</h1>", f"<h2>{second}</h2>",
            ("sub", pth, f"<h1>{html.escape(second)}</h1>", f"<h2>{html.escape(second)}</h2>"))
    if ("lcp_lazy", "/features") in rules or ("page_weight", "/features") in rules:
        img = web_paths["/features"]["imgs"][0]
        new = '<img src="/img/features-collage.webp" alt="Screens of the Tallyworks app" width="1600" height="900" fetchpriority="high">'
        fix("F-hero-features", "Load the /features hero first, at a fixed size, as WebP", "html", "/features",
            f'<img src="{img["src"]}" loading="lazy"> ({img["bytes"] / 1e6:.1f} MB)', new + " (0.21 MB)", ("hero", "/features", new), owner="web")
    for _, pth in [x for x in rules if x[0] == "missing_alt"]:
        d = drafts.get("alt:" + pth, "")
        probs = check_draft("alt", d, site_text)
        if d and not probs:
            fix("F-alt-" + pth.strip("/").replace("/", "-"), f"Describe the image on {pth}", "html", pth, 'alt=""', f'alt="{d}"',
                ("sub", pth, 'alt=""', f'alt="{html.escape(d)}"'), source="claude", draft={"text": d, "problems": probs})
    for _, pth in [x for x in rules if x[0] == "hreflang_return"]:
        tags = '<link rel="alternate" hreflang="en" href="' + ORIGIN + '/"><link rel="alternate" hreflang="de" href="' + ORIGIN + '/de/">'
        fix("F-hreflang", "Add the return hreflang links on the English home page", "html", "/", "(none)", tags, ("head", "/", tags), owner="web")
    if ("no_llms_txt", "/llms.txt") in rules:
        fix("F-llms", "Publish /llms.txt", "file", "/llms.txt", "404", "(generated from the indexable pages)", ("llms",), owner="web",
            note="A proposed convention, not a standard. Cheap, and generated from the same crawl, so it stays accurate.")
    for _, pth in [x for x in rules if x[0] == "js_only"]:
        fix("T-ssr-" + pth.strip("/").replace("/", "-"), f"Render {pth} on the server", "ticket", pth, "<div id=\"root\"></div>", "Text, headings and images in the HTML response",
            None, owner="web", ticket=True, note="A developer task: prerender or server-render the page. Re-crawl to close it.")
    for _, pth in [x for x in rules if x[0] == "thin_content"]:
        d = drafts.get("brief:" + pth, "")
        sentences = [s for s in re.split(r"(?<=[.])\s+", d) if s]
        flagged = [s for s in sentences if check_draft("brief", s, site_text)]
        fix("T-content-" + pth.strip("/").replace("/", "-"), f"Expand {pth} into a page worth citing", "ticket", pth, f"{web_paths[pth]['words']} words",
            "Brief for the writer (below)", None, owner="writer", ticket=True, source="claude",
            draft={"text": d, "problems": [f'"{s}" isn\'t backed by the site; marked to verify' for s in flagged]})
    fix("T-compare", "Publish /compare/tallyworks-vs-ledgerly", "ticket", "/compare/tallyworks-vs-ledgerly", "404",
        "Comparison page: plans, time tracking, expenses, integrations", None, owner="writer", ticket=True,
        note="Every assistant answers this question from Ledgerly's page today.")
    return fixes


def apply(web, fx, crawl_result=None):
    """Applies one fix to a FakeWeb (or the WordPress payload builder in review.py does it for real)."""
    op = fx["apply"]
    if op is None:
        raise ValueError("a ticket is done by a person, not applied")
    k = op[0]
    if k == "file":
        web.routes[op[1]] = (200, {"content-type": "text/plain"}, op[2])
    elif k == "sub":
        _sub(web, op[1], op[2], op[3])
    elif k == "head":
        _head(web, op[1], op[2])
    elif k == "redirect":
        web.routes[op[1]] = (301, {"location": ORIGIN + op[2]}, "")
        for p, (st, hd, body) in list(web.routes.items()):
            if st == 200 and f"href='{op[1]}'" in body:
                web.routes[p] = (st, hd, body.replace(f"href='{op[1]}'", f"href='{op[2]}'"))
    elif k == "chain":
        web.routes[op[1]] = (301, {"location": ORIGIN + op[3]}, "")
        for mid in op[2]:
            web.routes[mid] = (301, {"location": ORIGIN + op[3]}, "")
        for p, (st, hd, body) in list(web.routes.items()):
            if st == 200 and f"href='{op[1]}'" in body:
                web.routes[p] = (st, hd, body.replace(f"href='{op[1]}'", f"href='{op[3]}'"))
    elif k == "sitemap":
        st, hd, body = web.routes["/sitemap.xml"]
        for p in op[1]:
            body = body.replace(f"<url><loc>{ORIGIN + p}</loc></url>", "")
        web.routes["/sitemap.xml"] = (st, hd, body)
    elif k == "sitewide":
        for p, (st, hd, body) in list(web.routes.items()):
            if st == 200 and "html" in hd.get("content-type", ""):
                web.routes[p] = (st, hd, op[1].sub(op[2], body))
    elif k == "tags":
        for p in [p for p in web.routes if p.startswith("/blog/tag/")]:
            tag = p.rsplit("/", 1)[1]
            _sub(web, p, "<title>Blog | Tallyworks</title>",
                 f'<title>Posts tagged {tag.capitalize()} | Tallyworks Blog</title><meta name="description" content="{html.escape(op[1].format(tag=tag))}">')
    elif k == "schema":
        st, hd, body = web.routes[op[1]]
        if '"FAQPage"' not in body:
            raise ValueError(f"{op[1]}: no FAQPage block, the page changed since the audit")
        body = re.sub(r'<script type="application/ld\+json">.*?</script>', lambda m: '<script type="application/ld+json">' + op[2] + "</script>"
                      if "FAQPage" in m.group(0) else m.group(0), body, flags=re.S)
        web.routes[op[1]] = (st, hd, body)
    elif k == "hero":
        st, hd, body = web.routes[op[1]]
        web.routes[op[1]] = (st, hd, re.sub(r'<img src="/img/features-collage.png"[^>]*>', op[2], body))
        web.assets["/img/features-collage.webp"] = 210_000
    elif k == "llms":
        web.routes["/llms.txt"] = (200, {"content-type": "text/plain"}, llms_txt(C.crawl(web, ORIGIN)))
    else:
        raise ValueError("unknown change " + k)


def still_applies(web, fx):
    """Dry run on a copy: if the text the fix expects is gone, someone changed the page after the audit."""
    if fx["apply"] and fx["apply"][0] == "file" and fx["kind"] == "robots" and web.routes.get(fx["target"], (0, 0, ""))[2] != fx["before"]:
        return False
    try:
        apply(web.copy(), fx)
    except ValueError:
        return False
    return True


def keys(findings):
    return {(f["rule"], f["path"]) for f in findings}


def prove(web, fixes, crawl_result, findings):
    """Applies each fix alone to a copy of the site, crawls again and records what disappears and what appears."""
    before = keys(findings)
    for fx in fixes:
        if fx["ticket"]:
            fx["resolves"], fx["introduces"] = [], []
            continue
        w = web.copy()
        apply(w, fx, crawl_result)
        after = keys(checks.run(C.crawl(w, ORIGIN)))
        fx["resolves"] = sorted(before - after)
        fx["introduces"] = sorted(after - before)
    return fixes


def apply_all(web, fixes, ids, crawl_result):
    w = web.copy()
    for fx in fixes:
        if fx["id"] in ids and not fx["ticket"]:
            apply(w, fx, crawl_result)
    c2 = C.crawl(w, ORIGIN)
    return w, c2, checks.run(c2)
