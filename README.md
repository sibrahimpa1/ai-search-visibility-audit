# Sightline

Sightline tracks how ChatGPT search, Perplexity, Google AI Overviews and Claude answer the questions buyers ask about a company. It separates real changes from sampling noise, traces each lost or wrong answer to a cause on the site or on a page the assistant cites, and ships the fix after approval.

**[Live demo](https://sibrahimpa1.github.io/ai-search-visibility-audit/)**. The company, Tallyworks, is made up, and so are its competitors and the answers. Ship something, then use "Run 28 Dec" to see what the assistants say a week later.

![Share of correct answers per assistant with a four-week forecast, what needs a person, and the best next step](docs/screenshots/overview.png)

## What it does

- **Tracks answers.** Each question goes to each assistant 20 times a week. Code reads every run: is the site cited, are the prices and other facts right. Pick two weeks and see what moved.
- **Tells change from noise.** The same question gives different answers on the same day. A change is marked real only when it is larger than that assistant's own movement in weeks when nothing changed.
- **Plans fixes by what they win.** Enter the hours you have; it picks the fixes and tickets that win back the most correct answers a month. An answer returns only when all its causes are gone, so fixes that pay off together are planned together.
- **Forecasts, and grades itself.** The overview shows each assistant's next four weeks, as things stand or with the plan shipped. Every past forecast is checked against what happened, and the score is on the chart: 51 of 56 landed in their range on the demo data.
- **Runs experiments.** Ship one fix, and the answers it can reach are compared with the ones it cannot. The decision date is fixed at the start, and other fixes that touch those answers wait.
- **Compares sources.** For each page assistants cite, it shows what that page has for the question that yours lacks.
- **Keeps a fact registry.** Prices, trial, SOC 2 type and region are checked on the site, in structured data, on cited pages and in answers. A wrong answer is traced to the page that feeds it, with a correction request ready to send.
- **Audits and watches the site.** Weekly crawls find what blocks search and AI crawlers. Every fix is first applied to a copy of the site and crawled again, and once shipped it is verified by the next crawl. If something breaks later, an alert goes out the same morning.

| | |
|---|---|
| ![The plan for twelve hours, and one fix](docs/screenshots/fixes.png) | ![An experiment that worked](docs/screenshots/experiments.png) |
| ![Every question for every assistant, compared between two weeks](docs/screenshots/answers.png) | ![A review page with outdated facts](docs/screenshots/sources.png) |

## Run it

```bash
python -m sightline demo                          # the audit and sign-off, in the terminal
python -m sightline eval                          # planted faults, quiet weeks, null experiments, guards
python -m sightline crawl https://example.com 50  # crawl a real site and print its root causes
python -m sightline site                          # rebuild the live demo
pip install -r requirements.txt && python -m pytest -q
docker compose up --build                         # the service on http://localhost:8009
```

Python 3.9 or later; the core uses only the standard library. The parity tests also need Node.js. No API key is needed.

## How it is built

| Part | Where |
|---|---|
| Crawler and checks | `sightline/crawl.py`, `checks.py` |
| Reading answers, and why one is lost | `answers.py` |
| Statistics, weekly movement, experiments | `stats.py`, `panel.py`, `experiments.py` |
| Planner, forecast, facts, sources | `plan.py`, `forecast.py`, `facts.py`, `sources.py` |
| Fixes and approvals | `fixes.py`, `review.py` |
| Service, jobs, audit log, sign-in | `service.py`, `platform/` |
| REST API, with the endpoint list at the top | `api.py` |
| Demo page | `web/`, built by `sitebuild.py` from ten weeks run on the service (`story.py`) |

- **Real or noise.** Runs are compared with Fisher's exact test, after discounting them for how much each assistant wobbles beyond pure sampling. The 32 comparisons share a 10% false discovery rate.
- **Experiments** are difference in differences with a permutation test. An answer is left out when another change reached the assistant at the same time. If an assistant misses a week, the decision waits for it, up to four weeks. A change that failed to ship gets no result.
- **The forecast** reads each answer's rate from weeks in which the assistant had read the site in the same state. An answer whose last cause is about to go gets the rate of the healthy ones. Grading uses only what was known at the time, and forecasts overtaken by a later change to the site are not counted either way.
- **Code decides, the model drafts.** Findings, verdicts and facts come from code. Claude writes descriptions and briefs, and a draft that states a fact the site does not is held back.
- **Two people** approve anything that can take the site out of search, and any new fact.
- **The page runs the same rules.** `web/engine.js` is a second implementation of the statistics, planner, forecast and simulated assistants. Tests run both on the same inputs, and ship fixes in both to check that the following weeks match.

## Security

- The API takes bearer tokens, stored as hashes (`python -m sightline token maya`), and refuses to start without them. `SIGHTLINE_DEMO_USERS=1` trusts an `X-User` header instead; `docker compose` sets it on a port open to your machine only.
- The crawler fetches only public http and https addresses, connects to the address it checked, and does not follow redirects off the site. `--allow-private` is for your own network.
- Jobs hold leases, so work from a crashed worker is picked up again, and a WordPress call that went through is not repeated.
- Every action and refusal goes into a hash-chained audit log.
- CSV exports quote anything a spreadsheet would run. The demo page has a content policy that allows only its own scripts.

## Limits

- The live clients for the assistants, WordPress and Slack are not written. The service runs on simulated ones, so the answers and their noise are synthetic.
- How long an assistant takes to re-read a site (7 or 14 days) is an assumption in `panel.py`. Real use needs it measured.
- The forecast assumes nothing else changes: not the assistants, not competitors. Its 95% ranges are checked only on synthetic answers, where about 94% landed.
- Demand per question and hours per fix are estimates you enter or accept, and the plan is only as good as they are.
- One worker process and SQLite. The buyer questions and facts are defined in code.

MIT, see [LICENSE](LICENSE). The page uses the Figtree font (OFL) and Lucide icons (ISC); their licences are in `web/fonts/`.
