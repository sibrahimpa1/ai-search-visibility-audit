# Sightline: an SEO and AI search visibility audit that proves its fixes

Sightline crawls a site the way a search engine and an AI assistant's crawler do, finds what keeps it out of search results and out of AI answers, and groups the findings into root causes, so one theme fault is one item, not fifty rows. It asks the questions buyers ask to ChatGPT search, Perplexity, Google AI Overviews and Claude, reads every answer, and traces each miss or wrong price back to a cause on the site. Every fix is applied to a copy of the site and re-crawled before anyone sees it, so "resolves" is measured, not promised. Claude drafts the words (meta descriptions, alt text, content briefs); code checks each draft against the site's own facts. The SEO lead approves every change, the web lead also approves anything that can de-index the site, and approved fixes ship to WordPress once.

**Live demo: https://sibrahimpa1.github.io/ai-search-visibility-audit/**

The demo audits a made-up invoicing tool for small agencies, Tallyworks, with competitors Ledgerly and InvoiceKite. Its site has the faults real sites have: AI crawlers blocked in robots.txt, the pricing page set to noindex, an old pricing page that assistants still quote, a redirect chain, a lazy-loaded 2.5 MB hero, a feature page that only renders with JavaScript, invalid FAQ schema, and more. Switch between Maya (SEO lead), Owen (web lead) and Dana (client) at the top right. You can:
- see which assistant names the brand, cites the site and gets the price right, and click any answer for the reasons and the fixes;
- open any URL in the site x-ray: its search snippet, which bots may read it, its HTML, structured data and findings;
- review the change set: before and after, the re-crawl proof, Claude's draft and its checks, the WordPress calls;
- approve, reject with a reason, assign tickets and ship, and watch the health score and the expected answers move.

![What AI assistants say: Google AI Overviews quotes the old 2023 prices, and why](docs/screenshots/answers.png)

## What it does

- **Crawl.** From the home page and sitemap.xml, following links breadth-first. It records each redirect hop, robots.txt rules per crawler (GPTBot, OAI-SearchBot, PerplexityBot, ClaudeBot, Googlebot), meta robots, canonicals, hreflang, JSON-LD, headings, images and their size, and which pages link where.
- **Checks by code.** Blocked AI crawlers, noindex on pages that matter, canonicals pointing away, content that needs JavaScript, prices that disagree between pages, redirect chains, broken links, orphans, duplicate titles, invalid structured data, lazy-loaded main images, page weight, missing descriptions, H1s and alt text, hreflang without a return link, bad sitemap entries and a missing llms.txt. Every finding carries its evidence.
- **Root causes.** Findings are grouped by rule and template (`/blog/*`, `/features/*`, a shared title). The health score charges each cause once, plus a little for every extra page.
- **AI answers.** Each recorded answer is read by code: is the brand named, is a page of the site cited, are the prices and facts right. A miss is explained by the crawl: the assistant's crawler is blocked, the target page is noindexed or canonicalised away, the page it cites is stale, or the page doesn't exist.
- **Fixes proved by re-crawl.** Each fix is applied alone to a copy of the site, which is crawled again. The fix lists what it resolves and must introduce nothing new. Content work that code can't do (server-side rendering, a thin page, a comparison page) becomes a ticket.
- **Checked drafts.** Claude's descriptions, alt text and briefs must fit the length, state only facts the site states (prices, SOC 2 type) and use only numbers that appear on the site. A draft that fails is held back with its reasons, and a plain fallback written by code is used where one exists.
- **Two keys.** The SEO lead approves every change. robots.txt, redirects, noindex, canonical and sitemap changes also need the web lead. The client can view everything, not approve or ship. A rejection needs a reason.
- **Ship once.** Approved fixes go out as WordPress REST calls (pages, Yoast fields, the Redirection plugin) and file writes, with idempotency keys so a retry does nothing. A fix whose page changed since the audit is refused until a re-crawl.

## Run it

```bash
python -m sightline demo                        # crawl, root causes, answers, fixes and a sign-off on the demo site
python -m sightline eval                        # planted faults found, controls clean, answer and draft cases, guardrails
python -m sightline crawl https://example.com 50  # crawl a real site and print its root causes
python -m sightline site                        # rebuild the live demo
pip install -r requirements.txt && python -m pytest -q
```

Python 3.9+ with the standard library. The tests also use Node.js, to check that the health score in the page matches Python's. No API key is needed: Claude's drafts are recorded in `sightline/recorded.json`. With `SIGHTLINE_LIVE=1` and `ANTHROPIC_API_KEY`, `sightline/live.py` asks Claude for each draft from the page's own text, and the same checks apply. For real use, the recorded AI answers are replaced by answers collected from each assistant, and shipping uses a WordPress application password (see `.env.example`).

## How it works

| Part | File | What it decides |
|---|---|---|
| Crawler | `sightline/crawl.py` | Pages, redirects, robots.txt per bot, the parsed HTML, links and image sizes |
| Checks | `sightline/checks.py` | Every finding, its root cause and the health score |
| Answers | `sightline/answers.py` | Named, cited, correct or wrong for each question and assistant, and why |
| Fixes | `sightline/fixes.py` | The fixes and tickets, draft checks, and the re-crawl proof |
| Review | `sightline/review.py` | Approvals by role, reject, assign, ship once to WordPress |
| Demo site | `sightline/site.py` | Tallyworks, with planted faults and clean control pages |
| Evals | `sightline/evals.py` | Planted faults found, no false positives on controls, answer and draft cases, guardrails |
| Score | `web/score.js` | The page's health score; `tests/test_parity.py` requires the same result as Python |

## Design choices

- **Code decides, Claude drafts.** Whether a page is indexable has a right answer, so code decides. Claude writes the sentences, and code checks them against what the site actually says, because a wrong price in a meta description is worse than none.
- **Start from the answer, not the checklist.** A marketing lead cares that Google's AI quotes last year's price. The first screen shows that, and the cause and fix are one click away.
- **Root causes over rows.** One template fault is one fix, so it is one item.
- **Prove, then ship.** A fix is shown with what the re-crawl says it resolves. Anything that can de-index the site needs a second person.

## Screenshots

| | |
|---|---|
| ![Site x-ray: the pricing page, its snippet and which bots may read it](docs/screenshots/site-xray.png) | ![The change set with the projected health score](docs/screenshots/change-set.png) |
| ![Root causes, worst first](docs/screenshots/causes.png) | ![robots.txt, the generated llms.txt and the sitemap](docs/screenshots/files.png) |

## License

MIT, see [LICENSE](LICENSE). The company, its competitors, people and AI answers are made up.
