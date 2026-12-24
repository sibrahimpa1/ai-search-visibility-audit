// Runs web/engine.js on the inputs test_parity.py writes, and prints what it computed.
const E = require("../web/engine.js"), fs = require("fs");
const I = JSON.parse(fs.readFileSync(process.argv[2], "utf8")), G = E.make(I.panel), W = I.weeks, S = I.site, out = {};
out.draws = I.draws.map(d => G.draw(d.c, d.iso, d.runs, d.state, d.corrected));
out.story = W.map(w => Object.fromEntries(I.panel.cells.map(c => [c, G.draw(c, w.iso, 20, G.stateOf(c, G.openAt(S, w.ts - I.panel.lag[c.split("|")[1]] * 86400)))])));
out.moves = I.pairs.map(([a, b]) => G.movement(W, S, a, b));
out.fisher = I.fisher.map(x => E.fisher(...x));
out.interval = I.interval.map(x => E.interval(...x));
out.needed = I.needed.map(x => E.needed([x[0], x[1]], x[2], x[3], x[4]));
out.detectable = I.detectable.map(x => E.detectable(...x));
out.permutation = I.permutation.map(x => E.permutation(x.t, x.c, E.rng(x.seed)));
const now = I.now, open = G.openCauses(W, S, now), rates = W[W.length - 1].cells, clean = G.cleanRates(rates, open.settled);
out.plans = I.budgets.map(b => G.best(rates, open.now, clean, I.fixes, b, I.panel.asks, I.panel.mix, []));
out.random_plans = I.random_plans.map(r => G.best(r.rates, r.causes, G.cleanRates(r.rates, r.causes), r.fixes, r.budget, I.panel.asks, I.panel.mix, r.locked));
out.month = G.correctAMonth(rates, I.panel.asks, I.panel.mix);
out.designs = I.designs.map(k => G.design(k, W, S, now));
out.experiments = I.experiments.map(x => G.analyse(x, W, S));
process.stdout.write(JSON.stringify(out));
