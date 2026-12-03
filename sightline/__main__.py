import json
import sys

from . import audit, crawl as C, checks, evals, review as R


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
    elif cmd == "crawl" and len(argv) > 2:
        origin = argv[2].rstrip("/")
        c = C.crawl(C.HttpWeb(), origin, limit=int(argv[3]) if len(argv) > 3 else 100)
        for g in checks.group(checks.run(c)):
            print(f"[{g['severity']}] {g['title']}: {', '.join(g['paths'][:5])}")
    else:
        print("usage: python -m sightline [demo|eval|site|crawl https://your-site.com [max pages]]")


if __name__ == "__main__":
    main(sys.argv)
