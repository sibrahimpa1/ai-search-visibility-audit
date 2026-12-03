"""The crawler: follows internal links from the home page and the sitemap, records every redirect
hop, reads robots.txt for each AI crawler, and parses what search engines and AI assistants read
from a page. It talks to anything with get(url, ua) and head_size(url): FakeWeb in the demo,
HttpWeb (urllib) for a real site."""
import re
import urllib.parse
import urllib.request
from html.parser import HTMLParser

AI_BOTS = {"chatgpt": "OAI-SearchBot", "chatgpt_training": "GPTBot", "perplexity": "PerplexityBot", "claude": "ClaudeBot",
           "google_aio": "Googlebot"}
SEARCH_BOTS = ["GPTBot", "OAI-SearchBot", "PerplexityBot", "ClaudeBot", "Googlebot"]


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.desc, self.robots, self.canonical, self.lang = None, None, None, None, None
        self.h1, self.links, self.imgs, self.jsonld, self.hreflang, self.scripts = [], [], [], [], [], []
        self.text = []
        self._in, self._buf, self._stack = None, [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title":
            self._in, self._buf = "title", []
        elif tag == "meta" and (a.get("name") or "").lower() == "description":
            self.desc = a.get("content")
        elif tag == "meta" and (a.get("name") or "").lower() == "robots":
            self.robots = (a.get("content") or "").lower()
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")
        elif tag == "link" and a.get("rel") == "alternate" and a.get("hreflang"):
            self.hreflang.append((a["hreflang"], a.get("href")))
        elif tag == "h1":
            self._in, self._buf = "h1", []
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "img":
            self.imgs.append({"src": a.get("src"), "alt": a.get("alt"), "loading": a.get("loading"),
                              "width": a.get("width"), "height": a.get("height")})
        elif tag == "script":
            if a.get("type") == "application/ld+json":
                self._in, self._buf = "jsonld", []
            else:
                self._in = "script"
                if a.get("src"):
                    self.scripts.append(a["src"])
        elif tag == "style":
            self._in = "style"

    def handle_endtag(self, tag):
        if tag == "title" and self._in == "title":
            self.title, self._in = "".join(self._buf).strip(), None
        elif tag == "h1" and self._in == "h1":
            self.h1.append("".join(self._buf).strip())
            self._in = None
        elif tag == "script" and self._in == "jsonld":
            self.jsonld.append("".join(self._buf))
            self._in = None
        elif tag in ("script", "style"):
            self._in = None

    def handle_data(self, data):
        if self._in in ("title", "h1", "jsonld"):
            self._buf.append(data)
        if self._in not in ("title", "jsonld", "script", "style"):
            self.text.append(data)


def parse(body):
    p = PageParser()
    p.feed(body)
    words = re.findall(r"[A-Za-zÀ-ž0-9$]+", " ".join(p.text))
    return {"title": p.title, "desc": p.desc, "robots": p.robots, "canonical": p.canonical, "lang": p.lang, "h1": p.h1,
            "links": p.links, "imgs": p.imgs, "jsonld": p.jsonld, "hreflang": p.hreflang, "scripts": p.scripts,
            "words": len(words), "text": " ".join(" ".join(p.text).split()),
            "lead": (lambda m: " ".join(re.sub(r"<[^>]+>", "", m.group(1)).split()) if m else None)(re.search(r"<main>.*?<p>(.*?)</p>", body, re.S))}


def robots_rules(txt):
    """robots.txt to {agent: [(allow, path)]}. Groups with several User-agent lines share rules."""
    groups, agents, last_was_agent = {}, [], False
    for line in (txt or "").splitlines():
        line = line.split("#")[0].strip()
        if ":" not in line:
            continue
        k, v = [x.strip() for x in line.split(":", 1)]
        k = k.lower()
        if k == "user-agent":
            if not last_was_agent:
                agents = []
            agents.append(v.lower())
            groups.setdefault(v.lower(), [])
            last_was_agent = True
        elif k in ("allow", "disallow"):
            last_was_agent = False
            for ag in agents:
                if v or k == "allow":
                    groups[ag].append((k == "allow", v))
        else:
            last_was_agent = False
    return groups


def allowed(groups, ua, path):
    rules = groups.get(ua.lower(), groups.get("*", []))
    best, verdict = -1, True
    for allow, rule in rules:
        if rule and path.startswith(rule) and len(rule) > best:
            best, verdict = len(rule), allow
    return verdict


def sitemap_urls(xml):
    return re.findall(r"<loc>([^<]+)</loc>", xml or "")


class HttpWeb:
    """The same interface over real HTTP, for auditing a live site (python -m sightline crawl https://...)."""

    def __init__(self, ua="SightlineBot/1.0 (+https://github.com/sibrahimpa1/ai-search-visibility-audit)"):
        self.ua = ua

    def get(self, url, ua=None):
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        opener = urllib.request.build_opener(NoRedirect)
        req = urllib.request.Request(url, headers={"User-Agent": self.ua})
        try:
            with opener.open(req, timeout=15) as r:
                return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read(3_000_000).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, {k.lower(): v for k, v in e.headers.items()}, ""

    def head_size(self, url):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": self.ua}), timeout=15) as r:
                return int(r.headers.get("content-length") or 0) or None
        except Exception:
            return None


def crawl(web, origin, limit=500):
    """Breadth-first crawl. Returns {pages, robots, sitemap, llms_txt}."""
    def norm(href, base):
        u = urllib.parse.urljoin(base, href).split("#")[0]
        return u if u.startswith(origin) else None

    def path(u):
        return u[len(origin):] or "/"

    st, hd, rb = web.get(origin + "/robots.txt")
    groups = robots_rules(rb if st == 200 else "")
    st, hd, sm = web.get(origin + "/sitemap.xml")
    in_sitemap = [path(u) for u in sitemap_urls(sm if st == 200 else "") if u.startswith(origin)]
    st_llms, _, llms = web.get(origin + "/llms.txt")

    pages, inlinks, depth = {}, {}, {"/": 0}
    queue, seen = ["/"], {"/"}
    while queue and len(pages) < limit:
        cur = queue.pop(0)
        chain, url, hops = [], origin + cur, 0
        status, headers, body = web.get(url)
        while status in (301, 302, 303, 307, 308) and hops < 10:
            nxt = urllib.parse.urljoin(url, headers.get("location", ""))
            chain.append({"from": path(url), "to": path(nxt) if nxt.startswith(origin) else nxt, "status": status})
            if nxt in [origin + c["from"] for c in chain]:
                status = "loop"
                break
            url, hops = nxt, hops + 1
            status, headers, body = web.get(url)
        rec = {"path": cur, "status": status, "final": path(url) if url.startswith(origin) else url, "chain": chain,
               "depth": depth.get(cur), "in_sitemap": cur in in_sitemap, "html_bytes": len(body.encode())}
        if status == 200 and "html" in headers.get("content-type", "html") and not chain:
            pr = parse(body)
            rec.update(pr)
            img_bytes = 0
            for im in pr["imgs"]:
                im["bytes"] = web.head_size(urllib.parse.urljoin(url, im["src"] or "")) or 0
                img_bytes += im["bytes"]
            rec["page_bytes"] = rec["html_bytes"] + img_bytes
            for href in pr["links"]:
                u = norm(href, url)
                if not u:
                    continue
                pth = path(u)
                inlinks.setdefault(pth, set()).add(cur)
                if pth not in seen:
                    seen.add(pth)
                    depth[pth] = depth[cur] + 1
                    queue.append(pth)
        pages[cur] = rec
        if not queue:
            for s in in_sitemap:
                if s not in seen:
                    seen.add(s)
                    depth[s] = None
                    queue.append(s)
    for pth, rec in pages.items():
        rec["inlinks"] = sorted(inlinks.get(pth, set()) - {pth})
    bots = {b: allowed(groups, b, "/") for b in SEARCH_BOTS}
    return {"origin": origin, "pages": pages, "robots": {"text": rb, "bots": bots}, "sitemap": in_sitemap,
            "llms_txt": llms if st_llms == 200 else None}
