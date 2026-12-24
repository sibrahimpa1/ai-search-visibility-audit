# Sightline: SEO and AI search visibility monitoring that proves its fixes and catches drift

Sightline crawls a site the way a search engine and an AI assistant's crawler do, finds what keeps it out of search results and out of AI answers, and groups the findings into root causes, so one theme fault is one item, not fifty rows. It asks the questions buyers ask to ChatGPT search, Perplexity, Google AI Overviews and Claude, reads every answer, and traces each miss or wrong price back to a cause on the site. Every fix is applied to a copy of the site and re-crawled before anyone sees it, so "resolves" is measured, not promised. Claude drafts the words (meta descriptions, alt text, content briefs); code checks each draft against the site's own facts. The SEO lead approves every change, the web lead also approves anything that can de-index the site, and approved fixes ship to WordPress once.

**Live demo: https://sibrahimpa1.github.io/ai-search-visibility-audit/**

The demo audits a made-up invoicing tool for small agencies, Tallyworks, with competitors Ledgerly and InvoiceKite. Its site has the faults real sites have: AI crawlers blocked in robots.txt, the pricing page set to noindex, an old pricing page that assistants still quote, a redirect chain, a lazy-loaded 2.5 MB hero, a feature page that only renders with JavaScript, invalid FAQ schema, and more. Switch between Maya (SEO lead), Owen (web lead) and Dana (client) at the top right. You can:
- see which assistant names the brand, cites the site and gets the price right, and click any answer for the reasons and the fixes;
- open any URL in the site x-ray: its search snippet, which bots may read it, its HTML, structured data and findings;
- review the change set: before and after, the re-crawl proof, Claude's draft and its checks, the WordPress calls;
- approve, reject with a reason, assign tickets and ship, and watch the health score and the expected answers move;
- open **Monitoring** for the month after the audit: answer share per assistant and week, every crawl, the fixes verified, and a drift alert that caught a plugin update de-indexing a page; and **Admin** for jobs, roles, integrations, the audit log and structured logs.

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
docker compose up --build                       # the service and its API
```

Python 3.9+ with the standard library. The tests also use Node.js, to check that the health score in the page matches Python's. No API key is needed: Claude's drafts are recorded in `sightline/recorded.json`. With `SIGHTLINE_LIVE=1` and `ANTHROPIC_API_KEY`, `sightline/live.py` asks Claude for each draft from the page's own text, and the same checks apply. For real use, the recorded AI answers are replaced by answers collected from each assistant.

## The service

The audit is one moment. The service keeps watching (`sightline/service.py`, FastAPI in `sightline/api.py`, SQLite through `sightline/platform`):

- **Weekly crawl.** A job crawls the site every Monday and compares the findings with the last crawl by fingerprint (rule and page). A new high-severity finding on a page a buyer question depends on (noindex, a robots block, a redirect, a page that needs JavaScript) raises an alert in Slack the same morning, with the answers at risk. The alert closes itself when a later crawl no longer sees the problem.
- **Sampled answers.** One job per assistant asks each buyer question 20 times a week, because one answer is one draw. A change counts as real only if it is larger than the movement that assistant shows in weeks when nothing changed (Fisher's exact test on runs discounted for that movement, corrected for looking at 32 answers at once). A job that fails part way continues from the last finished question.
- **Experiments.** A fix ships to the answers it can reach and is compared with the answers it cannot, only over weeks in which the assistant had read that change and no other. The decision date is fixed at the start, and changes that touch the measured answers wait.
- **Plan.** An answer returns only when every cause is gone, so the planner searches sets of fixes for the most correct answers a month within the hours available.
- **Facts and sources.** A registry of brand facts is checked against the site, its structured data, the outside pages assistants cite and the answers; a wrong answer is traced to the page that feeds it, and a correction request is drafted from the registry. A new value needs a second person.
- **Ship, then verify.** A fix ships only with the approvals it needs, through its own job, with idempotency keys on every WordPress call: a 502 retries and nothing is written twice. A fix whose page changed since the audit goes to the error queue instead of being retried. An hour later a crawl checks that every finding the fix was meant to clear is gone, and a fix that stops holding later raises an alert.
- **Roles and audit.** SEO lead, web lead, client (read only) and admin. Every action and every refusal is written to a hash-chained audit log. Jobs, errors (retry or drop), settings and structured JSON logs are in the admin view and the API.
- **Adapters.** The crawler, WordPress, ChatGPT search, Perplexity, Google AI Overviews, Claude and Slack are interfaces with a mock behind each one. The live clients are not written: the service runs on the demo site.
- **Restarts and crashes.** Approvals, shipped fixes and sent WordPress calls are stored, a job whose worker died is claimed again when its lease runs out, and a call that already went through is not repeated.
- **Hostile sites.** The crawler fetches only http and https, only public addresses, connects to the address it checked, and records a redirect to another site without following it. `--allow-private` is for a site on your own network.
- **Sign-in.** Bearer tokens, stored as hashes (`python -m sightline token maya`). The server refuses to start without them unless `SIGHTLINE_DEMO_USERS=1`, which trusts the `X-User` header; `docker compose` does that on a port open to your machine only.

The demo month (`demo_run`): the baseline on Thu 3 Dec, approvals (the client is refused, and a robots change cannot ship before the web lead signs it), everything shipped at 15:00 and verified at 16:00. On Mon 7 Dec nothing has moved: the assistants have not re-read the site. On Thu 10 Dec at night a plugin update sets noindex on `/security`; Monday's 06:00 crawl raises the alert, the web lead restores the page and a re-crawl closes it at 09:30, a week before an assistant would have read the broken page. ChatGPT, Perplexity and Claude cite the fixed pages from 14 Dec, Google AI Overviews from 21 Dec.

```bash
docker compose up --build                     # the API on http://localhost:8009, data in ./var
curl -H "X-User: maya" localhost:8009/api/share
```

| Endpoint | Who |
|---|---|
| `GET /api/fixes`, `/api/answers`, `/api/answers.csv`, `/api/movement`, `/api/sources`, `/api/facts`, `/api/plan?hours=`, `/api/experiments`, `/api/share`, `/api/crawls`, `/api/alerts`, `/api/shipped` | everyone |
| `POST /api/experiments`, `/api/experiments/{id}/stop` | SEO lead, web lead |
| `POST /api/facts/{id}/propose`, `/confirm`, `/withdraw` | SEO lead, client; never both steps by one person |
| `POST /api/corrections` | SEO lead |
| `POST /api/fixes/{id}/approve`, `/api/fixes/{id}/ship`, `/api/fixes/{id}/reject` | SEO lead, web lead (each fix names its approvals) |
| `POST /api/tickets/{id}/assign` | SEO lead |
| `POST /api/crawls`, `/api/answers/poll` | SEO lead, web lead, admin |
| `POST /api/errors/{job}/retry`, `/drop`, `PUT /api/settings/{key}` | admin |
| `GET /api/jobs`, `/api/errors`, `/api/audit`, `/api/logs`, `/api/integrations` | SEO lead, web lead, admin |
| `GET /healthz`, `/readyz`, `/api/health` | no sign-in |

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
| Service | `sightline/service.py` | Weekly crawls and answer polls, shipping jobs, verification, drift alerts, roles and audit |
| API | `sightline/api.py` | The REST API over the service |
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
