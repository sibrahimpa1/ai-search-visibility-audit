// The workspace: what the service recorded up to 21 December, plus everything done since in this
// browser. Shipping, tickets, corrections and facts change the site; next() crawls it and asks the
// assistants again, through web/engine.js.
var WORK = (function () {
  "use strict";
  var D = window.SIGHT, G = ENGINE.make(D.panel), DAY = 86400, KEY = "sightline-3", CELLS = D.panel.cells;
  var FX, S, undo = [];
  // names come from the address bar too, so "constructor" must be as unknown as any other word
  FX = Object.create(null);
  D.people = Object.assign(Object.create(null), D.people);
  D.fixes.forEach(function (f) { FX[f.id] = f; });
  function copy(x) { return JSON.parse(JSON.stringify(x)); }
  function fresh() {
    return {build: D.build, as: "maya", now: D.now, weeks: [], site: [], crawls: [], exps: copy(D.experiments), fix: copy(D.state), corr: {}, facts: copy(D.panel.facts), proposed: {}, runs: D.runs,
      asks: copy(D.panel.asks), mix: copy(D.panel.mix), log: [], since: D.since, until: null, hours: 12};
  }
  function sound(s) { // saved by this build of the page, and whole
    return !!s && s.build === D.build && !!D.people[s.as] && isFinite(s.now) && s.now >= D.now && ["weeks", "site", "crawls", "exps", "log"].every(function (k) { return Array.isArray(s[k]); }) &&
      ["fix", "corr", "facts", "proposed", "asks"].every(function (k) { return s[k] && typeof s[k] === "object"; }) && D.fixes.every(function (f) { return s.fix[f.id] && s.fix[f.id].approved_by; }) &&
      s.weeks.every(function (w) { return w && w.iso && w.cells && w.runs && CELLS.every(function (c) { return Array.isArray(w.cells[c]) && Array.isArray(w.runs[c]); }); }) &&
      s.site.every(function (x) { return x && isFinite(x.ts) && Array.isArray(x.keys); });
  }
  function load() {
    try { var s = JSON.parse(localStorage.getItem(KEY)); if (sound(s)) return s; } catch (e) { /* private mode or damaged data: start again */ }
    return fresh();
  }
  function save() { if (S.scratch) return; try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) { /* nothing is lost but the next visit */ } }
  S = load();

  function change(fn) { var was = JSON.stringify(S), r = fn(); undo.push(was); if (undo.length > 30) undo.shift(); save(); return r; }
  function set(fn) { fn(S); save(); } // who is looking, at which weeks, with how many hours: kept, and not something to undo
  function back() {
    if (!undo.length) return false;
    var now = S;
    S = JSON.parse(undo.pop());
    ["as", "hours", "since", "until"].forEach(function (k) { S[k] = now[k]; });
    save();
    return true;
  }
  function sync() { if (S.scratch) return; S = load(); undo = []; } // another tab saved: carry on from there
  function decode(x) { try { return decodeURIComponent(x); } catch (e) { return x; } }
  function reset(scratch) { var as = S.as; S = fresh(); S.as = as; if (scratch) S.scratch = true; undo = []; save(); }

  function weeks() { return D.weeks.concat(S.weeks); }
  function last() { var w = weeks(); return w[w.length - 1]; }
  function site() { return D.site.concat(S.site); }
  function open() { return G.openAt(site(), S.now); }
  function week(iso) { return weeks().filter(function (w) { return w.iso === iso; })[0] || last(); }
  function index(iso) { return weeks().map(function (w) { return w.iso; }).indexOf(iso); }
  function findings(keys) { keys = keys || open(); return D.findings.filter(function (f) { return keys.indexOf(f.rule + ":" + f.path) >= 0; }); }
  function isoOf(ts) { return new Date(ts * 1000).toISOString().slice(0, 10); }
  function label(iso, long) {
    var d = new Date(iso + "T12:00:00Z"), m = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][d.getUTCMonth()];
    return (long ? ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][d.getUTCDay()] + " " : "") + d.getUTCDate() + " " + m;
  }
  function me() { return D.people[S.as]; }
  function tick() { S.now += 60; return S.now; }
  function note(action, target, detail) { S.log.unshift({at: label(isoOf(S.now), true), actor: S.as, action: action, target: target, detail: detail || ""}); }

  /* ---------- reading answers ---------- */
  function judge(entry, facts) {
    var wrong = ENGINE.wrongFacts(entry.claims, facts), old = entry.ours.some(function (p) { return D.stale.indexOf(p) >= 0; });
    var status = entry.ours.length && !wrong.length && !old ? "cited" : entry.ours.length || (entry.mentioned && wrong.length) ? "wrong" : entry.mentioned ? "mentioned" : "absent";
    return {status: status, wrong: wrong};
  }
  function read(c, w) {
    var q = G.q[c], facts = w.facts || D.panel.facts, out = {n: 0, cited: 0, wrong: 0, mentioned: 0, absent: 0, answers: []};
    w.runs[c].forEach(function (r) {
      var e = D.panel.book[q].entries[r[0]], j = judge(e, facts);
      out.n += r[1]; out[j.status] += r[1];
      out.answers.push({n: r[1], entry: e, status: j.status, wrong: j.wrong});
    });
    out.answers.sort(function (a, b) { return b.n - a.n; });
    return out;
  }

  /* ---------- fixes ---------- */
  function drop(keys) { return open().filter(function (k) { return keys.indexOf(k) < 0; }); }
  function push(keys) { S.site.push({ts: tick(), keys: keys}); }
  function openFixes() {
    var here = open();
    return D.fixes.filter(function (f) { var s = S.fix[f.id]; return !s.shipped && !s.rejected && f.clears.some(function (k) { return here.indexOf(k) >= 0; }); });
  }
  function ready(f) { var s = S.fix[f.id]; return !f.ticket && !s.shipped && !s.rejected && f.approvals.every(function (r) { return s.approved_by[r]; }); }
  function running() { return S.exps.filter(function (x) { return !x.ended && S.now < x.decide; }); }
  function locked() {
    var out = {};
    running().forEach(function (x) {
      D.fixes.forEach(function (f) { if (x.fixes.indexOf(f.id) < 0 && x.treated.some(function (c) { return G.relevant(c, f.clears).length; })) out[f.id] = x.id; });
    });
    return out;
  }
  function approve(id) { S.fix[id].approved_by[me().role] = S.as; note("approved", id); }
  function ship(id) {
    var s = S.fix[id];
    s.shipped = true; s.at = label(isoOf(S.now)); s.ts = S.now; s.by = S.as;
    push(drop(FX[id].clears));
    note("shipped", id);
  }
  function plan(hours) {
    var o = G.openCauses(weeks(), site(), S.now), rates = last().cells;
    var p = G.best(rates, o.now, G.cleanRates(rates, o.settled), openFixes(), hours, S.asks, S.mix, Object.keys(locked()));
    p.now = G.correctAMonth(rates, S.asks, S.mix);
    return p;
  }

  var graded = {};
  function forecast(ids) { // the next four weeks as things stand, or with these fixes shipped now
    var id = weeks().length + "|" + site().length + "|" + last().iso;
    if (graded.id !== id) graded = {id: id, record: G.record(weeks(), site())};
    var changes = ids.map(function (i) { return {ts: S.now + (FX[i].ticket ? D.panel.ticket_days * DAY : 0), clears: FX[i].clears}; });
    return {record: graded.record, weeks: G.ahead(weeks(), site(), changes).map(function (w) { w.iso = isoOf(w.ts); return w; })};
  }

  /* ---------- experiments ---------- */
  function mondayAfter(ts) { var noon = Math.floor(ts / DAY) * DAY + DAY / 2; while (noon < ts || new Date(noon * 1000).getUTCDay() !== 1) noon += DAY; return noon; }
  function design(ids) { return G.design([].concat.apply([], ids.map(function (i) { return FX[i].clears; })), weeks(), site(), S.now); }
  function start(ids) {
    var d = design(ids), x = {id: "E-" + (S.exps.length + 1), fixes: ids, keys: [].concat.apply([], ids.map(function (i) { return FX[i].clears; })), treated: d.treated, by: S.as,
      started: S.now, at: label(isoOf(S.now)), ended: null, decide: mondayAfter(S.now + (d.decide_days - 7) * DAY), detectable: d.detectable};
    S.exps.push(x);
    note("started", x.id, ids.join(", "));
    ids.forEach(ship);
    return x;
  }
  function analyse(x) { return G.analyse(x, weeks(), site()); }

  /* ---------- the next Monday ---------- */
  function nextIso() { return isoOf(Date.parse(last().iso + "T12:00:00Z") / 1000 + 7 * DAY); }
  function next() {
    var iso = nextIso(), base = Date.parse(iso + "T00:00:00Z") / 1000, events = [];
    S.now = base + 6 * 3600;
    var closing = [], done = 0;
    D.fixes.forEach(function (f) {
      var s = S.fix[f.id];
      if (f.ticket && s.assignee && !s.shipped) { s.shipped = true; s.at = label(iso); s.ts = base; closing = closing.concat(f.clears); done++; }
    });
    Object.keys(S.corr).forEach(function (u) { if (S.corr[u].status === "sent") { S.corr[u].status = "corrected"; S.corr[u].seen = label(iso); events.push("correction published"); } });
    if (done) events.push(done + (done === 1 ? " ticket" : " tickets") + " done");
    var before = open(), after = drop(closing);
    if (closing.length) push(after);
    S.crawls.push({id: "C-" + (D.crawls.length + S.crawls.length + 1), at: label(iso, true) + " 06:00", reason: "weekly", health: healthScore(findings(after)), pages: D.crawls[0].pages,
      "new": [], gone: before.filter(function (k) { return after.indexOf(k) < 0; })});
    S.now = base + 12 * 3600;
    var w = {iso: iso, ts: S.now, cells: {}, runs: {}, facts: copy(S.facts)}, fixed = Object.keys(S.corr).filter(function (u) { return S.corr[u].status === "corrected"; });
    CELLS.forEach(function (c) {
      var st = G.stateOf(c, G.openAt(site(), S.now - D.panel.lag[G.e[c]] * DAY)), tally = {};
      G.draw(c, iso, S.runs, st, fixed, S.facts).forEach(function (i) { tally[i] = (tally[i] || 0) + 1; });
      w.runs[c] = Object.keys(tally).map(function (i) { return [+i, tally[i]]; });
      w.cells[c] = [0, S.runs];
      w.cells[c][0] = read(c, w).cited;
    });
    var decided = running();
    S.weeks.push(w);
    S.now += 3600;
    decided = decided.filter(function (x) { return S.now >= x.decide; });
    if (S.until) S.until = null;
    decided.forEach(function (x) { events.push(x.id + " decided"); });
    return {iso: iso, events: events};
  }

  /* ---------- sources and facts ---------- */
  function cited(w) {
    var out = {};
    CELLS.forEach(function (c) {
      read(c, w).answers.forEach(function (a) {
        a.entry.citations.forEach(function (u) {
          var r = out[u] = out[u] || {url: u, runs: 0, by: {}};
          r.runs += a.n; r.by[c] = (r.by[c] || 0) + a.n;
        });
      });
    });
    return Object.keys(out).map(function (u) { return out[u]; }).sort(function (a, b) { return b.runs - a.runs || (a.url < b.url ? -1 : 1); });
  }
  function statements(fact) {
    var here = open();
    return D.statements.filter(function (s) {
      if (fact && s.fact !== fact) return false;
      if (s.ours) return !(D.stale.indexOf(s.where) >= 0 && here.indexOf("conflicting_facts:" + s.where) < 0);
      return !(S.corr[s.where] && S.corr[s.where].status === "corrected" && s.value !== S.corr[s.where].values[s.fact]);
    });
  }
  function said(fact) {
    var out = {right: 0, wrong: []}, by = {}, w = last();
    CELLS.forEach(function (c) {
      read(c, w).answers.forEach(function (a) {
        a.entry.says.forEach(function (x) {
          if (x[0] !== fact) return;
          if (x[1] === S.facts[fact]) { out.right += a.n; return; }
          var k = x[1] + "|" + a.entry.citations.join(" "), r = by[k] = by[k] || {value: x[1], citations: a.entry.citations, runs: 0, cells: []};
          r.runs += a.n; r.cells.push(c);
        });
      });
    });
    out.wrong = Object.keys(by).map(function (k) { return by[k]; }).sort(function (a, b) { return b.runs - a.runs; });
    out.wrong.forEach(function (r) {
      var same = D.statements.filter(function (s) { return s.fact === fact && s.value === r.value; });
      var hit = same.filter(function (s) { return r.citations.indexOf(s.ours ? D.origin + s.where : s.where) >= 0; });
      r.from = (hit.length ? hit : same).map(function (s) { return s.where; }).filter(function (x, i, l) { return l.indexOf(x) === i; });
    });
    out.wrongRuns = out.wrong.reduce(function (n, r) { return n + r.runs; }, 0);
    return out;
  }
  function wrongAt(url) { return statements().filter(function (s) { return s.where === url && s.value !== S.facts[s.fact]; }); }

  return {D: D, G: G, FX: FX, CELLS: CELLS, S: function () { return S; }, KEY: KEY, change: change, set: set, back: back, sync: sync, decode: decode, reset: reset, weeks: weeks, last: last, week: week, index: index, site: site, open: open, findings: findings,
    label: label, isoOf: isoOf, me: me, read: read, judge: judge, openFixes: openFixes, ready: ready, running: running, locked: locked, approve: approve, ship: ship, plan: plan, forecast: forecast, design: design, start: start,
    analyse: analyse, next: next, nextIso: nextIso, cited: cited, statements: statements, said: said, wrongAt: wrongAt, note: note, tick: tick};
})();
