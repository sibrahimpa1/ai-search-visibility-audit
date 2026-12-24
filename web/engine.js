// The browser's copy of the rules in sightline/stats.py, panel.py, plan.py and experiments.py, so the
// demo can carry on from what you ship. tests/test_parity.py runs both on the same inputs.
var ENGINE = (function () {
  "use strict";
  var LF = [0], DAY = 86400, MAX_BEFORE = 4, AFTER = 2, MIN_CONTROLS = 4, GRACE = 5, MAX_GROUPS = 16, FALSE_ALARMS = 0.10;
  function lnf(n) { while (LF.length <= n) LF.push(LF[LF.length - 1] + Math.log(LF.length)); return LF[n]; }
  function halfUp(x) { return Math.floor(x + 0.5); }
  function add(xs) { var t = 0; for (var i = 0; i < xs.length; i++) t += xs[i]; return t; }
  function mean(xs) { return add(xs) / xs.length; }
  function has(list, x) { return list.indexOf(x) >= 0; }

  /* ---------- statistics ---------- */
  function fisher(k1, n1, k2, n2) {
    var k = k1 + k2, n = n1 + n2;
    if (!n1 || !n2 || k === 0 || k === n) return 1;
    function lp(a) { return lnf(n1) - lnf(a) - lnf(n1 - a) + lnf(n2) - lnf(k - a) - lnf(n2 - k + a) - lnf(n) + lnf(k) + lnf(n - k); }
    var seen = lp(k1), total = 0;
    for (var a = Math.max(0, k - n2); a <= Math.min(k, n1); a++) if (lp(a) <= seen + 1e-7) total += Math.exp(lp(a));
    return Math.min(1, total);
  }
  function shrink(k, n, phi) { var m = n ? Math.max(1, halfUp(n / phi)) : 0; return [n ? halfUp(k * m / n) : 0, m]; }
  function interval(k, n, phi) {
    if (!n) return [0, 1];
    var z = 1.96, p = k / n, m = n / (phi || 1), mid = p + z * z / (2 * m), half = z * Math.sqrt(p * (1 - p) / m + z * z / (4 * m * m));
    return [Math.max(0, (mid - half) / (1 + z * z / m)), Math.min(1, (mid + half) / (1 + z * z / m))];
  }
  function spread(pairs) {
    var chi = 0, count = 0;
    pairs.forEach(function (x) {
      var k1 = x[0], n1 = x[1], k2 = x[2], n2 = x[3];
      if (n1 && n2 && k1 + k2 > 0 && k1 + k2 < n1 + n2) {
        var p = (k1 + k2) / (n1 + n2);
        chi += Math.pow(k1 / n1 - k2 / n2, 2) / (p * (1 - p) * (1 / n1 + 1 / n2));
        count++;
      }
    });
    return Math.max(1, (chi + 8 * 1.5) / (count + 8));
  }
  function real(ps, q) {
    var cut = 0, m = ps.length;
    ps.slice().sort(function (a, b) { return a - b; }).forEach(function (p, i) { if (p <= (q || FALSE_ALARMS) * (i + 1) / m) cut = p; });
    return {flags: ps.map(function (p) { return cut > 0 && p <= cut; }), cut: cut};
  }
  function compare(before, after, phi) {
    var keys = Object.keys(after).filter(function (c) { return before[c]; });
    var ps = keys.map(function (c) { var a = shrink(before[c][0], before[c][1], phi[c]), b = shrink(after[c][0], after[c][1], phi[c]); return fisher(a[0], a[1], b[0], b[1]); });
    var r = real(ps), out = {};
    keys.forEach(function (c, i) { out[c] = {p: ps[i], real: r.flags[i], delta: after[c][0] / after[c][1] - before[c][0] / before[c][1]}; });
    return out;
  }
  function needed(before, n2, phi, up, pMax) {
    var b = shrink(before[0], before[1], phi), rate = before[0] / before[1];
    for (var i = 0; i <= n2; i++) {
      var k = up ? i : n2 - i;
      if (up ? k / n2 > rate : k / n2 < rate) { var s = shrink(k, n2, phi); if (fisher(b[0], b[1], s[0], s[1]) <= (pMax || 0.01)) return k; }
    }
    return null;
  }
  function detectable(n, phi, weeks, cells) { return Math.min(1, (1.96 + 0.8416) * Math.sqrt(2 * 0.25 * phi / (n * (weeks || 1) * (cells || 1)))); }
  function choose(n, k) { var r = 1; for (var i = 1; i <= k; i++) r = r * (n - k + i) / i; return Math.round(r); }
  function permutation(treated, control, rand) {
    var pool = treated.concat(control), n = pool.length, k = treated.length, total = add(pool);
    if (!k || k === n) return [1, 0];
    function diff(s) { return Math.abs(s / k - (total - s) / (n - k)); }
    var seen = diff(add(treated)) - 1e-12, ways = choose(n, k), hits = 0;
    if (ways <= 20000) {
      (function deal(from, left, s) {
        if (!left) { if (diff(s) >= seen) hits++; return; }
        for (var i = from; i <= n - left; i++) deal(i + 1, left - 1, s + pool[i]);
      })(0, k, 0);
      return [hits / ways, ways];
    }
    hits = 1;
    for (var t = 0; t < 4000; t++) {
      var idx = pool.map(function (_, i) { return i; }), s = 0;
      for (var i = 0; i < k; i++) { var j = i + Math.floor(rand() * (n - i)), x = idx[i]; idx[i] = idx[j]; idx[j] = x; s += pool[idx[i]]; }
      if (diff(s) >= seen) hits++;
    }
    return [hits / 4001, 4000];
  }

  /* ---------- the panel ---------- */
  function rng(seed) {
    var a = 2166136261;
    for (var i = 0; i < seed.length; i++) a = Math.imul(a ^ seed.charCodeAt(i), 16777619);
    return function () {
      a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), a | 1);
      t = (t + Math.imul(t ^ (t >>> 7), t | 61)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function wrongFacts(claims, facts) {
    return Object.keys(claims).filter(function (k) { return k in facts && facts[k] !== claims[k]; }).map(function (k) { return {fact: k, said: claims[k], site: facts[k]}; });
  }

  // P: {cells, target, bases, base_keys, high, lag, wobble, rate, book, asks, mix, engines} from sitebuild.py
  function make(P) {
    var CELLS = P.cells, qOf = {}, eOf = {};
    CELLS.forEach(function (c) { var x = c.split("|"); qOf[c] = x[0]; eOf[c] = x[1]; });
    function rule(k) { return k.slice(0, k.indexOf(":")); }
    function path(k) { return k.slice(k.indexOf(":") + 1); }

    function draw(c, iso, runs, state, corrected, facts) {
      var q = qOf[c], e = eOf[c], book = P.book[q], r = rng("base|" + c);
      var won = P.rate.won[e] + (r() - 0.5) * 0.2, lost = P.rate.lost[e] + r() * 0.05, w = rng("w2|" + c + "|" + iso), z = -6;
      for (var i = 0; i < 12; i++) z += w();
      var p = 0;
      if (state !== "shut" && state !== "gone") { p = state === "won" ? won : lost; p = 1 / (1 + Math.exp(-(Math.log(p / (1 - p)) + P.wobble[e] * z))); }
      var pool = state === "gone" ? [] : book.lost[e].filter(function (x) {
        var a = book.entries[x[0]];
        return !(a.citations.some(function (u) { return has(corrected || [], u); }) && wrongFacts(a.claims, facts || P.facts).length);
      });
      if (!pool.length) pool = [[book.none, 1]];
      var total = add(pool.map(function (x) { return x[1]; })), out = [];
      r = rng("runs|" + c + "|" + iso);
      for (i = 0; i < runs; i++) {
        var u = r(), v = r() * total, pick = pool[pool.length - 1][0];
        if (u < p) { out.push(book.won[e]); continue; }
        for (var j = 0; j < pool.length; j++) { v -= pool[j][1]; if (v < 0) { pick = pool[j][0]; break; } }
        out.push(pick);
      }
      return out;
    }
    function stateOf(c, open) {
      var target = P.target[qOf[c]], left = P.bases[c].filter(function (k) { return has(open, k); });
      if (!left.length) return open.some(function (k) { return !has(P.base_keys, k) && path(k) === target && has(P.high, rule(k)); }) ? "gone" : "won";
      return left.some(function (k) { return rule(k) === "blocked_ai_crawler" || rule(k) === "missing_page"; }) ? "shut" : "lost";
    }
    function relevant(c, keys) {
      return keys.filter(function (k) { return has(P.bases[c], k) || (path(k) === P.target[qOf[c]] && rule(k) !== "blocked_ai_crawler"); }).sort();
    }
    function openAt(site, ts) { var now = site[0].keys; for (var i = 0; i < site.length && site[i].ts <= ts; i++) now = site[i].keys; return now; }
    function sig(c, site, ts, without) {
      return relevant(c, openAt(site, ts - P.lag[eOf[c]] * DAY).filter(function (k) { return !without || !has(without, k); })).join("\n");
    }
    function spreads(weeks, site) {
      var out = {};
      P.engines.forEach(function (e) {
        var pairs = [];
        CELLS.filter(function (c) { return eOf[c] === e; }).forEach(function (c) {
          var s = weeks.map(function (w) { return sig(c, site, w.ts); });
          for (var i = 1; i < weeks.length; i++) if (s[i] === s[i - 1]) pairs.push(weeks[i - 1].cells[c].concat(weeks[i].cells[c]));
        });
        out[e] = spread(pairs);
      });
      return out;
    }
    function movement(weeks, site, a, b) {
      var phi = spreads(weeks, site), by = {};
      CELLS.forEach(function (c) { by[c] = phi[eOf[c]]; });
      return {phi: phi, cells: compare(weeks[a].cells, weeks[b].cells, by)};
    }

    /* ---------- what to fix first ---------- */
    function cleanRates(rates, open) {
      var out = {};
      P.engines.forEach(function (e) {
        var k = 0, n = 0;
        CELLS.forEach(function (c) { if (eOf[c] === e && !open[c].length) { k += rates[c][0]; n += rates[c][1]; } });
        out[e] = (k + 20 * 0.75) / (n + 20);
      });
      return out;
    }
    function openCauses(weeks, site, now) {
      var here = openAt(site, now), out = {now: {}, settled: {}}, last = weeks[weeks.length - 1];
      CELLS.forEach(function (c) {
        out.now[c] = P.bases[c].filter(function (k) { return has(here, k); });
        out.settled[c] = out.now[c].length ? out.now[c] : relevant(c, openAt(site, last.ts - P.lag[eOf[c]] * DAY)).filter(function (k) { return has(P.bases[c], k); });
      });
      return out;
    }
    function needs(causes, fixes) {
      var out = [];
      for (var i = 0; i < causes.length; i++) {
        var f = fixes.filter(function (x) { return has(x.clears, causes[i]); }).sort(function (a, b) { return a.hours - b.hours || (a.id < b.id ? -1 : 1); })[0];
        if (!f) return null;
        if (!has(out, f.id)) out.push(f.id);
      }
      return out.sort();
    }
    function within(a, b) { return a.every(function (x) { return has(b, x); }); }
    function union(a, b) { return a.concat(b.filter(function (x) { return !has(a, x); })).sort(); }
    function best(rates, open, clean, fixes, budget, asks, mix, locked) {
      var usable = fixes.filter(function (f) { return !has(locked || [], f.id); }), cost = {}, sets = {}, stuck = [];
      fixes.forEach(function (f) { cost[f.id] = f.hours; });
      CELLS.slice().sort().forEach(function (c) {
        if (!open[c].length) return;
        var need = needs(open[c], usable), gain = asks[qOf[c]] * mix[eOf[c]] * Math.max(0, clean[eOf[c]] - rates[c][0] / rates[c][1]);
        if (!need) stuck.push(c);
        else if (gain > 0) { var k = need.join("\n"), g = sets[k] = sets[k] || {ids: need, gain: 0, cells: []}; g.gain += gain; g.cells.push(c); }
      });
      var groups = Object.keys(sets).sort(function (a, b) { return sets[b].gain - sets[a].gain || (a < b ? -1 : 1); }).slice(0, MAX_GROUPS).map(function (k) { return sets[k]; });
      function worth(ids) { return add(groups.filter(function (g) { return within(g.ids, ids); }).map(function (g) { return g.gain; })); }
      function hours(ids) { return add(ids.map(function (i) { return cost[i]; })); }
      var top = {w: 0, h: 0, ids: []};
      for (var mask = 0; mask < (1 << groups.length); mask++) {
        var ids = [];
        for (var i = 0; i < groups.length; i++) if (mask >> i & 1) ids = union(ids, groups[i].ids);
        var h = hours(ids);
        if (h <= budget + 1e-9) { var w = worth(ids); if (w > top.w + 1e-9 || (Math.abs(w - top.w) <= 1e-9 && h < top.h - 1e-9)) top = {w: w, h: h, ids: ids}; }
      }
      var steps = [], done = [], spent = 0;
      while (done.length < top.ids.length) {
        var pick = null, rate = -1;
        groups.filter(function (g) { return within(g.ids, top.ids) && !within(g.ids, done); }).forEach(function (g) {
          var all = union(done, g.ids), more = all.filter(function (x) { return !has(done, x); }), r = (worth(all) - worth(done)) / Math.max(0.01, hours(more));
          if (r > rate || (r === rate && g.ids.join("\n") > pick.ids.join("\n"))) { pick = g; rate = r; }
        });
        var next = union(done, pick.ids), fresh = next.filter(function (x) { return !has(done, x); }), was = done;
        fresh.sort(function (a, b) { return cost[a] - cost[b] || (a < b ? -1 : 1); });
        spent += hours(fresh);
        steps.push({fixes: fresh, gain: worth(next) - worth(was), hours: hours(fresh),
          cells: [].concat.apply([], groups.filter(function (g) { return within(g.ids, next) && !within(g.ids, was); }).map(function (g) { return g.cells; }))});
        done = next;
      }
      var weight = {}, rest = [], room = budget - spent, solo = {}, part = {};
      usable.forEach(function (f) {
        weight[f.id] = add(f.clears.map(function (k) { return P.weight[rule(k)] || 0; }));
        solo[f.id] = worth([f.id]);
        part[f.id] = add(groups.filter(function (g) { return has(g.ids, f.id); }).map(function (g) { return g.gain; }));
      });
      usable.slice().sort(function (a, b) { return weight[b.id] / b.hours - weight[a.id] / a.hours || (a.id < b.id ? -1 : 1); }).forEach(function (f) {
        if (!has(top.ids, f.id) && weight[f.id] && f.id.slice(0, 2) !== "T-" && f.hours <= room + 1e-9) { rest.push(f.id); room -= f.hours; }
      });
      return {steps: steps, rest: rest, gain: top.w, hours: spent, rest_hours: budget - spent - room, stuck: stuck, all: worth(fixes.map(function (f) { return f.id; })), solo: solo, part: part};
    }
    function correctAMonth(rates, asks, mix) { return add(CELLS.slice().sort().map(function (c) { return asks[qOf[c]] * mix[eOf[c]] * rates[c][0] / rates[c][1]; })); }

    /* ---------- experiments ---------- */
    function groupsFor(keys) {
      var hit = CELLS.filter(function (c) { return keys.some(function (k) { return has(P.bases[c], k); }); });
      if (!hit.length) hit = CELLS.filter(function (c) { return relevant(c, keys).length; });
      return {treated: hit, near: CELLS.filter(function (c) { return !has(hit, c) && relevant(c, keys).length; })};
    }
    var NEAR = "depends on the page but was not lost to this";
    function design(keys, weeks, site, now) {
      var g = groupsFor(keys), phi = spreads(weeks, site), here = openAt(site, now), out = {treated: [], control: [], excluded: []}, last = weeks[weeks.length - 1];
      CELLS.forEach(function (c) {
        var clean = sig(c, site, last.ts) === relevant(c, here).join("\n");
        var why = has(g.near, c) ? NEAR : clean ? null : "an earlier change is still being read";
        if (why) out.excluded.push({cell: c, why: why}); else out[has(g.treated, c) ? "treated" : "control"].push(c);
      });
      var lag = Math.max.apply(null, out.treated.map(function (c) { return P.lag[eOf[c]]; }).concat(0)), m = out.treated.length;
      out.decide_days = lag + 7 * AFTER;
      out.detectable = m ? detectable(last.cells[CELLS[0]][1], Math.max.apply(null, out.treated.map(function (c) { return phi[eOf[c]]; })), AFTER, m) : null;
      out.problem = !g.treated.length ? "No answer depends on this change, so there is nothing to measure." :
        !m ? "Every answer it could move is still settling after an earlier change." :
        out.control.length < MIN_CONTROLS ? "Only " + out.control.length + " answers are left to compare with; " + MIN_CONTROLS + " are needed." : null;
      return out;
    }
    function analyse(x, weeks, site) {
      if (x.ended) return upto(x, weeks.filter(function (w) { return w.ts <= x.ended; }), site);
      var late = [], out;
      weeks.forEach(function (w, i) { if (w.ts >= x.decide && late.length < GRACE) late.push(i); });
      if (!late.length) return upto(x, weeks, site);
      for (var i = 0; i < late.length; i++) { out = upto(x, weeks.slice(0, late[i] + 1), site); if (!out.waiting.length) return out; }
      if (late.length === GRACE) out.verdict = "invalid";
      return out;
    }
    function upto(x, weeks, site) {
      var phi = spreads(weeks, site), near = groupsFor(x.keys).near.filter(function (c) { return !has(x.treated, c); });
      var rows = [], out = {cells: rows, excluded: [], waiting: [], effect: null, low: null, high: null, p: null, ways: 0, treated_change: null, control_change: null, drift: null};
      CELLS.forEach(function (c) {
        if (has(near, c)) return out.excluded.push({cell: c, why: NEAR});
        var s = weeks.map(function (w) { return sig(c, site, w.ts, x.keys); }), before = [], after = [];
        weeks.forEach(function (w, i) { if (w.ts <= x.started) before.push(i); if (w.ts - P.lag[eOf[c]] * DAY >= x.started) after.push(i); });
        if (!before.length) return out.excluded.push({cell: c, why: "no answers from before the change"});
        var same = s[before[before.length - 1]], run = [], kept = [];
        for (var i = before.length - 1; i >= 0 && s[before[i]] === same && run.length < MAX_BEFORE; i--) run.unshift(before[i]);
        for (i = 0; i < after.length && s[after[i]] === same; i++) kept.push(after[i]);
        if (after.length && !kept.length) return out.excluded.push({cell: c, why: "another change reached it at the same time"});
        if (kept.length < AFTER && has(x.treated, c) && !has(out.waiting, eOf[c])) out.waiting.push(eOf[c]);
        var pool = [run, kept].map(function (ix) { return [0, 1].map(function (y) { return add(ix.map(function (i) { return weeks[i].cells[c][y]; })); }); });
        rows.push({cell: c, treated: has(x.treated, c), before: pool[0], after: pool[1], weeks: [run, kept], delta: kept.length ? pool[1][0] / pool[1][1] - pool[0][0] / pool[0][1] : null});
      });
      out.waiting.sort();
      var done = rows.filter(function (r) { return r.delta !== null; }), t = done.filter(function (r) { return r.treated; }), k = done.filter(function (r) { return !r.treated; });
      out.n_treated = t.length; out.n_control = k.length;
      function deltas(rs) { return rs.map(function (r) { return r.delta; }); }
      function variance(rs) {
        var v = 0;
        rs.forEach(function (r) { [r.before, r.after].forEach(function (b) { var p = (b[0] + 1) / (b[1] + 2); v += p * (1 - p) * phi[eOf[r.cell]] / b[1]; }); });
        return v / (rs.length * rs.length);
      }
      function slope(rs) {
        var xs = rs.filter(function (r) { return r.weeks[0].length > 1; }).map(function (r) { var ix = r.weeks[0], a = weeks[ix[ix.length - 1]].cells[r.cell], b = weeks[ix[0]].cells[r.cell]; return a[0] / a[1] - b[0] / b[1]; });
        return xs.length ? mean(xs) : 0;
      }
      if (t.length && k.length >= MIN_CONTROLS) {
        var tc = mean(deltas(t)), kc = mean(deltas(k)), half = 1.96 * Math.sqrt(variance(t) + variance(k)), pw = permutation(deltas(t), deltas(k), rng("deal|" + x.id));
        out.treated_change = tc; out.control_change = kc; out.effect = tc - kc; out.low = Math.max(-1, tc - kc - half); out.high = Math.min(1, tc - kc + half);
        out.p = pw[0]; out.ways = pw[1]; out.drift = slope(t) - slope(k);
      }
      var over = weeks.length > 0 && weeks[weeks.length - 1].ts >= x.decide;
      out.verdict = x.ended ? "stopped" : !over || out.waiting.length ? "running" : out.p === null ? "invalid" :
        out.p <= 0.05 && (out.low > 0 || out.high < 0) ? (out.effect > 0 ? "worked" : "hurt") : "no effect";
      return out;
    }
    return {draw: draw, stateOf: stateOf, relevant: relevant, openAt: openAt, spreads: spreads, movement: movement, cleanRates: cleanRates, openCauses: openCauses,
      best: best, correctAMonth: correctAMonth, design: design, analyse: analyse, q: qOf, e: eOf};
  }
  return {make: make, fisher: fisher, shrink: shrink, interval: interval, spread: spread, real: real, needed: needed, detectable: detectable, permutation: permutation, rng: rng, wrongFacts: wrongFacts};
})();
if (typeof module !== "undefined") module.exports = ENGINE;
