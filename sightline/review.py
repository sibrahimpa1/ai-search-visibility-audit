"""Approvals and shipping. The SEO lead approves every change; anything that can de-index the site
(robots.txt, redirects, noindex, canonical, sitemap) also needs the web lead. Only approved fixes
ship, each exactly once, and a fix whose page changed since the audit is refused until a re-crawl.
Changes go out as WordPress REST calls (pages, Yoast fields, Redirection plugin) and file writes."""
import hashlib

from . import fixes as F

PEOPLE = {"maya": {"name": "Maya Chen", "role": "seo", "title": "SEO lead"},
          "owen": {"name": "Owen Park", "role": "web", "title": "Web lead"},
          "dana": {"name": "Dana Ruiz", "role": "client", "title": "Client, Head of Marketing"}}
WP_IDS = {"/pricing": 12, "/security": 31, "/blog/late-payment-reminders": 88, "/blog/invoice-template": 91, "/faq": 27, "/features": 8,
          "/features/time-tracking": 9, "/templates/invoice": 40, "/integrations": 20, "/": 2}


class MockWordPress:
    """Records the calls a real WordPress would receive. Idempotency keys make a retry a no-op."""

    def __init__(self):
        self.calls, self.keys = [], set()

    def send(self, method, endpoint, body, key):
        if key in self.keys:
            return {"status": "duplicate", "key": key}
        self.keys.add(key)
        self.calls.append({"method": method, "endpoint": endpoint, "body": body, "key": key})
        return {"status": "ok", "key": key}


def payloads(fx):
    """The calls that ship a fix to a WordPress site."""
    op = fx["apply"]
    k = op[0]
    pid = WP_IDS.get(fx["target"].split(" ")[0])
    if k == "file":
        return [("PUT", "file:" + op[1], {"content": op[2]})]
    if k in ("redirect", "chain"):
        final = op[2] if k == "redirect" else op[3]
        srcs = [op[1]] + (list(op[2]) if k == "chain" else [])
        return [("POST", "/wp-json/redirection/v1/redirect", {"url": s, "action_data": {"url": final}, "action_code": 301}) for s in srcs]
    if k == "sitemap":
        return [("POST", "/wp-json/sightline/v1/sitemap-exclude", {"urls": op[1]})]
    if fx["id"] == "F-noindex":
        return [("POST", f"/wp-json/wp/v2/pages/{pid}", {"meta": {"_yoast_wpseo_meta-robots-noindex": "0"}})]
    if fx["kind"] == "meta" and k == "tags":
        return [("POST", "/wp-json/yoast/v1/configuration/titles", {"title-tax-post_tag": "Posts tagged %%term_title%% | Tallyworks Blog",
                                                                    "metadesc-tax-post_tag": op[1].replace("{tag}", "%%term_title%%")})]
    if k == "head" and fx["kind"] == "meta":
        import re
        desc = re.search(r'content="([^"]*)"', op[2]).group(1)
        return [("POST", f"/wp-json/wp/v2/pages/{pid}", {"meta": {"_yoast_wpseo_metadesc": desc}})]
    if fx["id"].startswith("F-canonical"):
        return [("POST", f"/wp-json/wp/v2/posts/{pid}", {"meta": {"_yoast_wpseo_canonical": ""}})]
    if fx["id"] == "F-title-invoice-template":
        return [("POST", f"/wp-json/wp/v2/posts/{pid}", {"meta": {"_yoast_wpseo_title": "How to Fill In an Invoice Template | Tallyworks Blog"}})]
    if k == "llms":
        return [("PUT", "file:/llms.txt", {"content": "(generated at ship time from a fresh crawl)"})]
    if k == "sitewide":
        return [("POST", "/wp-json/wp/v2/menu-items/footer-careers", {"status": "draft"})]
    return [("POST", f"/wp-json/wp/v2/pages/{pid}" if pid else "/wp-json/wp/v2/theme-template", {"content_patch": {"before": fx["before"], "after": fx["after"]}})]


class Board:
    def __init__(self, web, fixes):
        self.web, self.fixes = web, {f["id"]: f for f in fixes}
        self.state = {fid: {"approved_by": {}, "rejected": None, "shipped": False, "assignee": None} for fid in self.fixes}
        self.log, self.wp = [], MockWordPress()

    def _who(self, who):
        if who not in PEOPLE:
            raise PermissionError("unknown person")
        return PEOPLE[who]

    def approve(self, fid, who):
        p, fx, st = self._who(who), self.fixes[fid], self.state[fid]
        if fx["ticket"]:
            raise ValueError("a ticket is assigned to a person, not approved")
        if st["shipped"]:
            raise ValueError("this fix has shipped")
        if st["rejected"]:
            raise ValueError("this fix was rejected; reopen it first")
        if p["role"] not in fx["approvals"]:
            raise PermissionError(f"{p['title']} can't approve this change; it needs " + " and ".join(fx["approvals"]))
        if fx.get("draft") and fx["draft"].get("problems") and fx["source"] == "claude":
            raise ValueError("the draft failed its checks")
        st["approved_by"][p["role"]] = who
        self.log.append(("approve", fid, who))
        return self.ready(fid)

    def reject(self, fid, who, reason):
        p = self._who(who)
        if p["role"] not in ("seo", "web"):
            raise PermissionError("only the SEO or web lead can reject")
        if len(reason.split()) < 3:
            raise ValueError("say why in a few words")
        st = self.state[fid]
        if st["shipped"]:
            raise ValueError("this fix has shipped; it can't be rejected")
        st["rejected"], st["approved_by"] = {"by": who, "reason": reason}, {}
        self.log.append(("reject", fid, who))

    def reopen(self, fid, who):
        """A rejected fix goes back to review. It needs every approval again."""
        if self._who(who)["role"] not in ("seo", "web"):
            raise PermissionError("only the SEO or web lead can reopen")
        if not self.state[fid]["rejected"]:
            raise ValueError("this fix is not rejected")
        self.state[fid]["rejected"] = None
        self.log.append(("reopen", fid, who))

    def assign(self, fid, who, to):
        if self._who(who)["role"] != "seo":
            raise PermissionError("the SEO lead assigns tickets")
        if not str(to).strip():
            raise ValueError("name the person")
        self.state[fid]["assignee"] = to
        self.log.append(("assign", fid, to))

    def ready(self, fid):
        fx, st = self.fixes[fid], self.state[fid]
        return not fx["ticket"] and not st["rejected"] and all(r in st["approved_by"] for r in fx["approvals"])

    def ship(self, fid, who):
        p, fx, st = self._who(who), self.fixes[fid], self.state[fid]
        if p["role"] not in ("seo", "web"):
            raise PermissionError("the client can view but not ship")
        if not self.ready(fid):
            missing = [r for r in fx["approvals"] if r not in st["approved_by"]]
            raise PermissionError("not approved yet: needs " + " and ".join(missing) if missing else "this fix can't ship")
        if st["shipped"]:
            return {"status": "already shipped"}
        if not F.still_applies(self.web, fx):
            raise ValueError("the page changed since the audit; re-crawl before shipping")
        key = hashlib.sha256(fid.encode()).hexdigest()[:16]
        res = [self.wp.send(m, e, b, f"{key}-{i}") for i, (m, e, b) in enumerate(payloads(fx))]
        F.apply(self.web, fx)
        st["shipped"] = True
        self.log.append(("ship", fid, who))
        return {"status": "shipped", "calls": res}
