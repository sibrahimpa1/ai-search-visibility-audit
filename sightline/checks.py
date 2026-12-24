"""Every finding is decided here, by code, from the crawl. A finding names its rule, the page, the
evidence that triggered it and the template it belongs to, so one theme fault shows up as one root
cause instead of fifty rows."""
import json
import re

from .crawl import SEARCH_BOTS

RULES = {
    "blocked_ai_crawler": ("high", "AI search crawlers are blocked", "robots.txt disallows a crawler that AI assistants use to read and cite pages."),
    "noindex": ("high", "Important page is set to noindex", "The page asks search engines not to index it, so it can't rank or be shown in AI Overviews."),
    "canonical_elsewhere": ("high", "Canonical points to another page", "Search engines are told another URL is the real version, so this page drops out."),
    "js_only": ("high", "Content needs JavaScript", "Without JavaScript the page is empty. Most AI crawlers don't run JavaScript, so they see nothing."),
    "conflicting_facts": ("high", "Pages disagree on a fact", "Two indexable pages state different prices; assistants may quote the wrong one."),
    "redirect_chain": ("medium", "Redirect chain", "More than one hop, or a temporary redirect, before the final page. Links lose strength and crawlers give up."),
    "broken_link": ("medium", "Internal links to a missing page", "Pages link to a URL that returns an error."),
    "orphan": ("medium", "Page nothing links to", "The page is in the sitemap but no page links to it, so it gets little crawl attention."),
    "duplicate_title": ("medium", "Duplicate titles", "Several indexable pages share one title; they compete with each other."),
    "schema_invalid": ("medium", "Structured data is invalid", "The JSON-LD block can't be read, so rich results and assistants ignore it."),
    "lcp_lazy": ("medium", "Main image is lazy-loaded", "The first, largest image waits for lazy loading, which delays Largest Contentful Paint."),
    "page_weight": ("medium", "Page is over the weight budget", "HTML and images together exceed 1.5 MB."),
    "missing_description": ("low", "No meta description", "Search results and AI summaries fall back to whatever text they find."),
    "multiple_h1": ("low", "More than one H1", "The page has several main headings, which blurs what it is about."),
    "missing_h1": ("low", "No H1", "The page has no main heading."),
    "thin_content": ("low", "Thin content", "Fewer than 150 words: too little for a search engine or assistant to quote."),
    "image_dimensions": ("low", "Images without width and height", "The layout shifts while images load (Cumulative Layout Shift)."),
    "missing_alt": ("low", "Images without alt text", "Screen readers and image search get no description."),
    "hreflang_return": ("low", "Language versions don't link back", "hreflang needs links in both directions; one side is missing, so it's ignored."),
    "sitemap_entry": ("low", "Sitemap lists a URL that shouldn't be there", "The sitemap includes a redirect, an error page or a noindex page."),
    "no_llms_txt": ("low", "No llms.txt", "An optional, proposed file that gives AI tools a short map of the site. Cheap to add; not a ranking factor."),
}
SEV_WEIGHT = {"high": 8, "medium": 4, "low": 1}
REQUIRED = {"Organization": ["name", "url"], "SoftwareApplication": ["name", "offers"], "Article": ["headline", "datePublished", "author"],
            "FAQPage": ["mainEntity"], "Product": ["name", "offers"], "BreadcrumbList": ["itemListElement"]}
WEIGHT_BUDGET = 1_500_000
TEMPLATES = [(r"^/blog/tag/[^/]+$", "/blog/tag/*"), (r"^/blog/[^/]+$", "/blog/*"), (r"^/features/[^/]+$", "/features/*"),
             (r"^/integrations/[^/]+$", "/integrations/*")]
PRICE = re.compile(r"\b(Starter|Team|Agency)\b[^.$]{0,40}\$(\d+)\s*/\s*month", re.I)


def template(path):
    for rx, name in TEMPLATES:
        if re.match(rx, path):
            return name
    return path


def indexable(rec, origin):
    return (rec.get("status") == 200 and not rec.get("chain") and "noindex" not in (rec.get("robots") or "")
            and (rec.get("canonical") in (None, origin + rec["path"])))


def schema_problems(raw):
    try:
        data = json.loads(raw)
    except ValueError as e:
        return [f"not valid JSON ({e.msg} at character {e.pos})"]
    except RecursionError:
        return ["nested too deeply to read"]
    items = []
    for item in (data if isinstance(data, list) else [data]):
        graph = item.get("@graph") if isinstance(item, dict) else None
        items += graph if isinstance(graph, list) else [item]
    out = []
    for item in (i for i in items if isinstance(i, dict)):
        types = item.get("@type")
        for t in (types if isinstance(types, list) else [types]):
            for k in REQUIRED.get(t, []) if isinstance(t, str) else []:
                if k not in item:
                    out.append(f"{t} is missing {k}")
    return out


def prices(text):
    return {m.group(1).lower(): int(m.group(2)) for m in PRICE.finditer(text or "")}


def run(c):
    """The crawl to a list of findings: {rule, severity, path, template, evidence}."""
    origin, pages, out = c["origin"], c["pages"], []

    def add(rule, path, evidence):
        out.append({"rule": rule, "severity": RULES[rule][0], "path": path, "template": template(path), "evidence": evidence})

    blocked = [b for b, ok in c["robots"]["bots"].items() if not ok and b != "Googlebot"]
    if blocked:
        add("blocked_ai_crawler", "/robots.txt", "Disallow: / for " + ", ".join(blocked))
    if c["robots"]["bots"].get("Googlebot") is False:
        add("blocked_ai_crawler", "/robots.txt", "Disallow: / for Googlebot")
    if not c.get("llms_txt"):
        add("no_llms_txt", "/llms.txt", "/llms.txt returns 404")
    titles = {}
    official = None
    for path, r in pages.items():
        if r.get("status") == 200 and not r.get("chain") and path.rstrip("/").endswith("/pricing") and r.get("text"):
            official = prices(r["text"])
    for path, r in sorted(pages.items()):
        st = r.get("status")
        if r.get("chain"):
            hops = r["chain"]
            if len(hops) > 1 or any(h["status"] in (302, 307) for h in hops):
                add("redirect_chain", path, " → ".join([path] + [f"{h['to']} ({h['status']})" for h in hops]) +
                    (f"; linked from {len(r['inlinks'])} page(s)" if r.get("inlinks") else ""))
            if r.get("in_sitemap"):
                add("sitemap_entry", path, f"listed in sitemap.xml but redirects to {r['final']}")
            continue
        if st != 200:
            if r.get("inlinks"):
                add("broken_link", path, ("doesn't answer" if st == 0 else f"returns {st}") + f"; linked from {len(r['inlinks'])} page(s): " + ", ".join(r["inlinks"][:4]) +
                    (" …" if len(r["inlinks"]) > 4 else ""))
            if r.get("in_sitemap"):
                add("sitemap_entry", path, f"listed in sitemap.xml but returns {st}")
            continue
        if "noindex" in (r.get("robots") or ""):
            why = [w for w, cond in (("it is in the sitemap", r.get("in_sitemap")), (f"{len(r['inlinks'])} pages link to it", len(r.get("inlinks", [])) >= 3)) if cond]
            if why:
                add("noindex", path, f'meta robots "{r["robots"]}" while ' + " and ".join(why))
            if r.get("in_sitemap"):
                add("sitemap_entry", path, "listed in sitemap.xml but set to noindex")
            continue
        if r.get("canonical") and r["canonical"] != origin + path:
            add("canonical_elsewhere", path, f"canonical is {r['canonical'][len(origin):] or '/'}")
            continue
        if r["words"] < 50 and r.get("scripts"):
            add("js_only", path, f"{r['words']} words in the HTML; content is built by {r['scripts'][0]}")
        elif r["words"] < 150:
            add("thin_content", path, f"{r['words']} words")
        if len(r["h1"]) > 1:
            add("multiple_h1", path, " / ".join(f'"{h}"' for h in r["h1"]))
        elif not r["h1"] and r["words"] >= 50:
            add("missing_h1", path, "no <h1>")
        if not r.get("desc"):
            add("missing_description", path, "no meta description")
        if r.get("title"):
            titles.setdefault(r["title"], []).append(path)
        for raw in r.get("jsonld", []):
            probs = schema_problems(raw)
            if probs:
                add("schema_invalid", path, "; ".join(probs))
        imgs = r.get("imgs", [])
        if imgs and imgs[0].get("loading") == "lazy":
            add("lcp_lazy", path, f'first image {imgs[0]["src"]} has loading="lazy"')
        nodim = [i["src"] for i in imgs if not (i.get("width") and i.get("height"))]
        if nodim:
            add("image_dimensions", path, ", ".join(nodim))
        noalt = [i["src"] for i in imgs if not (i.get("alt") or "").strip()]
        if noalt:
            add("missing_alt", path, ", ".join(noalt))
        if r.get("page_bytes", 0) > WEIGHT_BUDGET:
            big = max(imgs, key=lambda i: i.get("bytes", 0)) if imgs else None
            add("page_weight", path, f"{r['page_bytes'] / 1e6:.1f} MB" + (f"; {big['src']} is {big['bytes'] / 1e6:.1f} MB" if big else ""))
        if r.get("in_sitemap") and not r.get("inlinks") and path != "/":
            add("orphan", path, "in sitemap.xml, no internal links")
        for hl, href in r.get("hreflang", []):
            tgt = pages.get((href or "")[len(origin):] or "/")
            if tgt and href != origin + path and not any(h2 == origin + path for _, h2 in tgt.get("hreflang", [])):
                add("hreflang_return", path, f"hreflang {hl} → {href[len(origin):]}, which has no hreflang back")
        if official:
            got = prices(r.get("text"))
            diff = {k: v for k, v in got.items() if k in official and official[k] != v}
            if diff:
                add("conflicting_facts", path, "; ".join(f"{k.capitalize()} ${v}/month here, ${official[k]}/month on /pricing" for k, v in diff.items()))
    for title, paths in titles.items():
        if len(paths) > 1:
            for pth in paths:
                add("duplicate_title", pth, f'"{title}" on ' + ", ".join(x for x in paths if x != pth))
                out[-1]["template"] = f'title "{title}"'
    return out


def group(findings):
    """Findings to root causes: one per rule and template, worst first."""
    groups = {}
    for f in findings:
        groups.setdefault((f["rule"], f["template"]), []).append(f)
    out = []
    for (rule, tpl), fs in groups.items():
        sev, title, why = RULES[rule]
        out.append({"id": f"{rule}:{tpl}", "rule": rule, "severity": sev, "title": title, "why": why, "template": tpl,
                    "paths": [f["path"] for f in fs], "evidence": [f["evidence"] for f in fs], "weight": weight(sev, len(fs))})
    return sorted(out, key=lambda g: (-g["weight"], g["id"]))


def weight(sev, n):
    return SEV_WEIGHT[sev] * (4 + n - 1) / 4


def health(findings):
    """0 to 100. A root cause costs its severity weight, plus a quarter for each extra page it hits."""
    penalty = sum(g["weight"] for g in group(findings))
    return int(100 * 60 / (60 + penalty) + 0.5)
