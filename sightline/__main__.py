import json
import sys
import urllib.parse

from . import audit, crawl as C, checks, evals, review as R
from .platform import netguard
from .platform.auth import new_token


def demo():
    res = audit.run()
    print(f"Crawled {len(res['crawl']['pages'])} URLs on {res['crawl']['origin']}")
    print(f"Site health {res['health']}/100, AI answer visibility {res['visibility']}%\n")
    print("Root causes, worst first:")
    for g in res["causes"]:
        print(f"  [{g['severity']:<6}] {g['title']}: {g['template']} ({len(g['paths'])} page{'s' if len(g['paths']) > 1 else ''})")
    print("\nAI answers that miss or misquote the site:")
    for c in res["cells"]:
        if c["status"] != "cited":
            why = "; ".join(k["rule"] for k in c["causes"]) or "-"
            print(f"  {c['q']} {c['engine']:<11} {c['status']:<9} because: {why}")
    print("\nFixes (each proved by re-crawling a patched copy of the site):")
    for f in res["fixes"]:
        tag = "ticket" if f["ticket"] else "+".join(f["approvals"])
        print(f"  {f['id']:<40} {tag:<8} resolves {len(f['resolves'])}" + ("  (Claude draft held back: " + "; ".join(f["draft"]["problems"]) + ")" if f.get("draft") and f["draft"]["problems"] else ""))
    b = R.Board(res["web"], res["fixes"])
    b.approve("F-robots", "maya")
    try:
        b.ship("F-robots", "maya")
    except PermissionError as e:
        print(f"\nShip robots.txt with one approval: refused ({e})")
    b.approve("F-robots", "owen")
    print("Ship robots.txt after the web lead approves:", b.ship("F-robots", "owen")["status"])
    print(f"\nAfter every fix: health {res['after']['health']}/100; open: " + ", ".join(sorted({f['path'] for f in res['after']['findings']})))


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "demo"
    if cmd == "demo":
        demo()
    elif cmd == "eval":
        r = evals.run()
        print(json.dumps(r, indent=1))
        sys.exit(0 if r["ok"] else 1)
    elif cmd == "site":
        from . import sitebuild
        print("wrote", sitebuild.build())
    elif cmd == "token" and len(argv) > 2:
        token, digest = new_token()
        print(f"Give {argv[2]} this token (it is not stored anywhere): {token}\nAdd to SIGHTLINE_TOKENS: {argv[2]}:{digest}")
    elif cmd == "crawl" and len(argv) > 2:
        args = [a for a in argv[2:] if a != "--allow-private"]
        u = urllib.parse.urlsplit(args[0])
        if u.scheme not in ("http", "https") or not u.hostname:
            sys.exit("give a full address, such as https://your-site.com")
        web, origin = C.HttpWeb(allow_private="--allow-private" in argv), f"{u.scheme}://{u.netloc}"
        try:
            netguard.resolve(u.hostname, u.port or 443, web.allow_private)
        except (OSError, ValueError) as e:
            sys.exit(f"Can't crawl {origin}: {e}" + ("; use --allow-private for a site on your own network" if isinstance(e, netguard.Blocked) else ""))
        c = C.crawl(web, origin, limit=int(args[1]) if len(args) > 1 else 100)
        for g in checks.group(checks.run(c)):
            print(f"[{g['severity']}] {g['title']}: {', '.join(g['paths'][:5])}")
    else:
        print("usage: python -m sightline [demo|eval|site|token NAME|crawl https://your-site.com [max pages] [--allow-private]]")


if __name__ == "__main__":
    main(sys.argv)
