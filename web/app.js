// The page: routes, views and actions. What happens to the data is in state.js and engine.js.
(function () {
  "use strict";
  var W = WORK, D = W.D, G = W.G, CELLS = W.CELLS, ENG = D.panel.engines, view = document.getElementById("view"), rail = document.getElementById("rail");
  var Q = {}, UI = {real: false, sev: "all", kind: "all"}, REG = {};
  D.questions.forEach(function (q) { Q[q.id] = q; });
  D.registry.forEach(function (f) { REG[f.id] = f; });
  var ROLE = {seo: "SEO lead", web: "Web lead", client: "Client", admin: "Admin"};
  var MAY = {ship: ["seo", "web"], assign: ["seo"], experiment: ["seo", "web"], fact: ["seo", "client"], correction: ["seo"], settings: ["admin"], ops: ["admin", "seo", "web"]};
  var REPO = "https://github.com/sibrahimpa1/ai-search-visibility-audit";

  /* ---------- small helpers ---------- */
  function esc(s) { return String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]; }); }
  function may(what) { return MAY[what].indexOf(W.me().role) >= 0; }
  function who(id) { return id ? (D.people[id] || {name: id}).name : "Scheduler"; }
  function first(id) { return who(id).split(" ")[0]; }
  function pc(x) { return Math.floor(100 * x + 0.5); }
  function pts(x) { var n = pc(Math.abs(x)); return (n === 0 ? "" : x > 0 ? "+" : "−") + n; }
  function num(x) { return Math.round(x).toLocaleString("en-US"); }
  function hrs(h) { return h + " h"; }
  function plural(n, one, many) { return n + " " + (n === 1 ? one : many || one + "s"); }
  function eng(e) { return D.engines[e].name; }
  function nameOf(c) { return Q[G.q[c]].short + ", " + eng(G.e[c]); }
  function link(c) { return "#answers/" + c.replace("|", "/"); }
  function pageLink(p) { return D.pages[p] ? '<a class="mono" href="#page' + esc(p) + '">' + esc(p) + "</a>" : '<span class="mono">' + esc(p) + "</span>"; }
  function bare(u) { return u.replace(/^https?:\/\//, ""); }
  function ours(u) { return u.indexOf(D.origin) === 0; }
  function show(f, v) { var t = REG[f].type; return t === "money" ? "$" + v + " a month" : t === "days" ? v + " days" : String(v); }
  function btn(label, act, o) {
    o = o || {};
    return '<button type="button" class="btn' + (o.quiet ? " quiet" : "") + '" data-do="' + esc(act) + '"' + (o.off ? ' aria-disabled="true" title="' + esc(o.off) + '"' : "") + ">" + esc(label) + "</button>";
  }
  function tabs(list, on, label) {
    return '<nav class="tabs" aria-label="' + label + '">' + list.map(function (t) { return '<a href="#' + t[0] + '"' + (t[0] === on ? ' aria-current="page"' : "") + ">" + t[1] + "</a>"; }).join("") + "</nav>";
  }
  function head(title, inner) { document.title = title + " · Sightline"; return '<div class="head"><h1>' + title + "</h1>" + (inner || "") + "</div>"; }
  function closer(to) { return '<button type="button" class="btn quiet closer" data-do="go:' + to + '">Close</button>'; }
  function list(items) { return items.length < 2 ? items.join("") : items.slice(0, -1).join(", ") + " and " + items[items.length - 1]; }

  function toast(text, undo) {
    var t = document.getElementById("toast");
    t.innerHTML = "<span>" + esc(text) + "</span>" + (undo ? '<button type="button" data-do="undo">Undo</button>' : "");
    t.classList.add("show");
    clearTimeout(toast.t);
    toast.t = setTimeout(function () { t.classList.remove("show"); }, undo ? 9000 : 5000);
  }
  function act(text, fn) { W.change(fn); render(); toast(text, true); }

  /* ---------- rail ---------- */
  var NAV = [["answers", "Answers"], ["facts", "Facts"], ["site", "Site"], ["fixes", "Fixes"], ["experiments", "Experiments"], ["settings", "Settings"]];
  function drawRail(on) {
    var S = W.S();
    rail.innerHTML = '<a class="brand" href="#answers"><svg width="24" height="16" viewBox="0 0 24 16" aria-hidden="true"><path d="M1 8C5 2 19 2 23 8C19 14 5 14 1 8Z" fill="none" stroke="#fff" stroke-width="1.8"/><rect x="9" y="5" width="6" height="6" fill="#d3f26f"/></svg>Sightline</a>' +
      '<nav aria-label="Main">' + NAV.map(function (n) { return '<a href="#' + n[0] + '"' + (n[0] === on ? ' aria-current="page"' : "") + ">" + n[1] + "</a>"; }).join("") + "</nav>" +
      '<div class="clock"><b>' + W.label(W.isoOf(S.now), true) + "</b>" +
      '<button type="button" data-do="next" title="Crawl the site and ask the assistants again">Run ' + W.label(W.nextIso()) + "</button></div>" +
      '<div class="whom"><label><span class="hide-s small">Signed in as</span><select data-on="as" aria-label="Signed in as">' + Object.keys(D.people).map(function (k) {
        var p = D.people[k]; return '<option value="' + k + '"' + (S.as === k ? " selected" : "") + ">" + esc(p.name.split(" ")[0] + ", " + ROLE[p.role]) + "</option>";
      }).join("") + '</select></label><div class="demo">Demo data · <a href="' + REPO + '">GitHub</a> <button type="button" class="link" data-do="reset">Reset</button></div></div>';
  }

  /* ---------- the week ruler ---------- */
  function range() {
    var S = W.S(), all = W.weeks(), b = S.until ? W.index(S.until) : all.length - 1, a = W.index(S.since);
    if (b < 1) b = all.length - 1;
    if (a < 0 || a >= b) a = b - 1;
    return {a: a, b: b, from: all[a], to: all[b]};
  }
  function dated(label) { // "3 Nov" to a day of the season the demo covers
    var p = label.split(" "), m = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"].indexOf(p[1]);
    return Date.UTC(m >= 8 ? 2026 : 2027, m, +p[0], 12) / 1000;
  }
  function events() {
    var S = W.S(), out = [], by = {};
    D.fixes.forEach(function (f) { var s = S.fix[f.id]; if (s.shipped && s.at) (by[s.at] = by[s.at] || []).push(f.id); });
    Object.keys(by).forEach(function (d) { out.push({ts: dated(d), kind: "ship", text: plural(by[d].length, "fix", "fixes") + " shipped " + d}); });
    D.alerts.forEach(function (a) { out.push({ts: dated(a.raised.split(" ").slice(1, 3).join(" ")), kind: "alert", text: D.rules[a.rule].title + " on " + a.path + ", closed the same day"}); });
    S.exps.forEach(function (x) { out.push({ts: dated(x.at), kind: "exp", text: x.id + " started"}); });
    return out;
  }
  var GLYPH = {ship: '<path d="M1 11L6 2L11 11Z" fill="currentColor"/>', alert: '<path d="M6 1L11 6L6 11L1 6Z" fill="#d1482b"/>', exp: '<circle cx="6" cy="6" r="4" fill="none" stroke="currentColor" stroke-width="2"/>'};
  function glyph(k) { return '<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">' + GLYPH[k] + "</svg>"; }
  function ruler(r) {
    var ev = events(), all = W.weeks();
    return '<div class="ruler" role="group" aria-label="Weeks to compare">' + all.map(function (w, i) {
      var start = Date.parse(w.iso + "T00:00:00Z") / 1000, mine = ev.filter(function (e) { return e.ts >= start && e.ts < start + 7 * 86400; });
      var cls = i === r.a ? "from" : i === r.b ? "to" : i > r.a && i < r.b ? "in" : "";
      return '<button type="button" class="' + cls + '" data-do="week:' + w.iso + '"' + (i === r.a || i === r.b ? ' aria-pressed="true"' : "") + ' title="' + esc([W.label(w.iso)].concat(mine.map(function (e) { return e.text; })).join("\n")) + '">' + W.label(w.iso) +
        '<span class="marks">' + mine.map(function (e) { return glyph(e.kind); }).join("") + "</span></button>";
    }).join("") + "</div>";
  }

  /* ---------- charts ---------- */
  function chart(o) { // o: {w, h, weeks, lines: [{values, color, dash, name}], band, marks: [{ts, text}], on: [iso]}
    var L = 32, R = o.right || 12, T = 8, B = 22, w = o.w, h = o.h, n = o.weeks.length, t0 = o.weeks[0].ts, t1 = o.weeks[n - 1].ts || 1;
    function x(ts) { return L + (w - L - R) * (ts - t0) / Math.max(1, t1 - t0); }
    function y(v) { return T + (h - T - B) * (1 - v); }
    var s = '<svg width="100%" viewBox="0 0 ' + w + " " + h + '" role="img" aria-label="' + esc(o.label) + '">';
    [0, 0.5, 1].forEach(function (v) { s += '<line class="ax" x1="' + L + '" x2="' + (w - R) + '" y1="' + y(v) + '" y2="' + y(v) + '"/><text x="0" y="' + (y(v) + 4) + '">' + 100 * v + "%</text>"; });
    if (o.band) s += '<path d="M' + o.band.map(function (b, i) { return x(o.weeks[i].ts).toFixed(1) + " " + y(b[1]).toFixed(1); }).join("L") + "L" + o.band.slice().reverse().map(function (b, i) { return x(o.weeks[n - 1 - i].ts).toFixed(1) + " " + y(b[0]).toFixed(1); }).join("L") + 'Z" fill="#d3f26f" opacity=".55"/>';
    (o.marks || []).forEach(function (m) {
      if (m.ts < t0 || m.ts > t1 + 86400) return;
      var mx = Math.min(x(m.ts), w - R);
      s += '<line x1="' + mx + '" x2="' + mx + '" y1="' + T + '" y2="' + (h - B) + '" stroke="#0e1a16" stroke-dasharray="2 3"/>' + (m.short ? '<text x="' + (mx + (mx > w * 0.6 ? -4 : 4)) + '" y="' + (T + 10) + '" text-anchor="' + (mx > w * 0.6 ? "end" : "start") + '">' + esc(m.short) + "</text>" : "") + "<title>" + esc(m.text) + "</title>";
    });
    o.lines.forEach(function (l) {
      var pt = l.values.map(function (v, i) { return v === null ? null : [x(o.weeks[i].ts), y(v)]; }).filter(Boolean);
      s += '<polyline fill="none" stroke="' + l.color + '" stroke-width="2"' + (l.dash ? ' stroke-dasharray="5 4"' : "") + ' points="' + pt.map(function (p) { return p[0].toFixed(1) + "," + p[1].toFixed(1); }).join(" ") + '"/>';
      l.values.forEach(function (v, i) { if (v !== null) s += '<circle cx="' + x(o.weeks[i].ts).toFixed(1) + '" cy="' + y(v).toFixed(1) + '" r="' + ((o.on || []).indexOf(o.weeks[i].iso) >= 0 ? 5 : 2.5) + '" fill="' + l.color + '"><title>' + W.label(o.weeks[i].iso) + ": " + pc(v) + "%</title></circle>"; });
    });
    s += '<text x="' + L + '" y="' + (h - 4) + '">' + W.label(o.weeks[0].iso) + '</text><text x="' + (w - R) + '" y="' + (h - 4) + '" text-anchor="end">' + W.label(o.weeks[n - 1].iso) + "</text>";
    return s + "</svg>";
  }

  /* ---------- answers ---------- */
  var ANSWER_TABS = [["answers", "Questions"], ["sources", "Sources"]];
  function overall(w) { var k = 0, n = 0; CELLS.forEach(function (c) { k += w.cells[c][0]; n += w.cells[c][1]; }); return k / n; }
  function vAnswers(arg) {
    var r = range(), m = G.movement(W.weeks(), W.site(), r.a, r.b), sel = CELLS.indexOf(arg.replace("/", "|")) >= 0 ? arg.replace("/", "|") : null, on = sel || "q2|google_aio";
    var real = CELLS.filter(function (c) { return m.cells[c].real; }).length, now = overall(r.to), was = overall(r.from);
    var rows = D.questions.map(function (q) {
      return '<tr><th scope="row">' + esc(q.text) + "<span>" + num(W.S().asks[q.id]) + " a month</span></th>" + ENG.map(function (e) {
        var c = q.id + "|" + e, d = W.read(c, r.to), mv = m.cells[c], cited = d.cited / d.n, wrong = d.wrong / d.n;
        var say = d.wrong ? d.wrong + " of " + d.n + " wrong" : cited < 0.5 ? (d.mentioned >= d.absent ? "Named, no link" : "Not mentioned") : "";
        return '<td><button type="button" class="cell' + (mv.real ? " isreal" : "") + '" data-f="' + c + '" data-do="cell:' + c + '" aria-pressed="' + (c === on) + '" aria-label="' + esc(q.text + " " + eng(e) + ": correct in " + pc(cited) + " percent, " + pts(mv.delta) + " points, " + (mv.real ? "a real change" : "within the noise") + (say ? ", " + say : "")) + '">' +
          '<i style="width:' + pc(cited) + '%"></i><i class="w" style="width:' + pc(wrong) + '%"></i><em>' + eng(e) + "</em><span><b>" + pc(cited) + '%</b><span class="d' + (mv.real ? " real" : "") + '">' + (mv.real ? (mv.delta > 0 ? "▲ " : "▼ ") : "") + pts(mv.delta) + "</span></span><small>" + say + "</small></button></td>";
      }).join("") + "</tr>";
    }).join("");
    return head("Answers", tabs(ANSWER_TABS, "answers", "Answers") + '<span class="push row"><label class="check"><input type="checkbox" data-on="real" data-f="real"' + (UI.real ? " checked" : "") + "> Real changes only</label>" + btn("Export CSV", "csv", {quiet: true}) + "</span>") +
      ruler(r) + '<div class="split' + (sel ? " show" : "") + '"><div><h2 style="margin-bottom:12px">' + pc(now) + "% correct, " + (pc(now) === pc(was) ? "unchanged since " : (now > was ? "up" : "down") + " from " + pc(was) + "% on ") + W.label(r.from.iso) + ". " + (real ? plural(real, "answer") + " really changed." : "No answer really changed.") + "</h2>" +
      '<table class="grid' + (UI.real ? " dim" : "") + '"><colgroup><col class="q"><col span="4"></colgroup><thead><tr><th scope="col"><span class="skip">Question</span></th>' + ENG.map(function (e) {
        var band = pc(1.96 * Math.sqrt(2 * 0.25 * m.phi[e] / r.to.cells[CELLS[0]][1]));
        return '<th scope="col" title="How far an even answer moves between two weeks in which nothing changed, 95% of the time"><b>' + eng(e) + "</b><br>noise ±" + band + "</th>";
      }).join("") + "</tr></thead><tbody>" + rows + "</tbody></table>" +
      '<div class="key"><span><i class="c"></i>Cites the site, facts right</span><span><i class="w"></i>Wrong or outdated</span><span><b style="color:var(--ink)">▲ +40</b> real change in points</span><span>+15 within the noise</span></div></div>' + evidence(on, r, m) + "</div>";
  }
  function quote(a) {
    var t = esc(a.entry.text).replace(new RegExp("\\b" + D.brand + "\\b", "g"), "<mark>$&</mark>");
    a.wrong.forEach(function (w) {
      var type = REG[w.fact].type, rx = new RegExp((type === "money" ? "\\$" : "\\b") + String(w.said).replace(/[^\w ]/g, "\\$&") + "\\b(?!\\d)", "g");
      t = t.replace(rx, function (x) { return '<mark class="x">' + x + "</mark>"; });
    });
    return t;
  }
  var VERDICT = {cited: "Correct", wrong: "Wrong", mentioned: "Named, no link", absent: "Not mentioned"};
  function fixesFor(k) { return D.fixes.filter(function (f) { return f.clears.indexOf(k) >= 0; }); }
  function causeText(k) { var i = k.indexOf(":"), rule = k.slice(0, i); return {rule: rule, path: k.slice(i + 1), title: D.rules[rule] ? D.rules[rule].title : rule === "missing_page" ? "No page answers this" : rule}; }
  function evidence(c, r, m) {
    var q = Q[G.q[c]], e = G.e[c], d = W.read(c, r.to), phi = m.phi[e], mv = m.cells[c], all = W.weeks(), S = W.S();
    var ci = ENGINE.interval(d.cited, d.n, phi), before = r.from.cells[c], up = mv.delta >= 0, need = ENGINE.needed(before, d.n, phi, up);
    var moved = pc(Math.abs(mv.delta)) === 0 ? "No change since " + W.label(r.from.iso) + "." : (up ? "Up " : "Down ") + plural(pc(Math.abs(mv.delta)), "point") + " since " + W.label(r.from.iso) + ". " +
      (mv.real ? "A real change." : "Within the noise" + (need === null ? "." : "; " + need + " of " + d.n + " correct would be real."));
    var open = W.open(), why = D.panel.bases[c].map(function (k) {
      var x = causeText(k), here = open.indexOf(k) >= 0, fx = fixesFor(k)[0], s = fx && S.fix[fx.id], due = null;
      if (!here) {
        var gone = W.site().filter(function (v, i, l) { return i && v.keys.indexOf(k) < 0 && l[i - 1].keys.indexOf(k) >= 0; }).pop();
        due = gone ? gone.ts + D.panel.lag[e] * 86400 : 0;
        if (due <= all[all.length - 1].ts) return "";
      }
      return "<li><b>" + esc(x.title) + "</b><br>" + pageLink(x.path) + (fx ? ' · <a href="#fixes/' + fx.id + '">' + (here ? (fx.ticket ? (s.assignee ? "With " + esc(s.assignee.split(" ")[0]) : "Open ticket") : "Open fix") : "Fixed") + "</a>" : "") +
        (here ? "" : ". " + eng(e) + " re-reads by " + W.label(W.isoOf(due)) + ".") + "</li>";
    }).join("");
    var marks = D.fixes.filter(function (f) { return S.fix[f.id].shipped && G.relevant(c, f.clears).length; }).map(function (f) { return {ts: dated(S.fix[f.id].at), text: f.id + " shipped"}; });
    return '<aside class="panel" aria-label="Evidence" tabindex="-1">' + closer("answers") + "<h2>" + esc(q.text) + '</h2><p class="mute">' + eng(e) + ", " + W.label(r.to.iso) + ", asked " + d.n + " times</p>" +
      '<div class="row" style="margin-top:12px;gap:12px"><span class="big">' + pc(d.cited / d.n) + '%</span><span class="mute small">likely between<br>' + pc(ci[0]) + "% and " + pc(ci[1]) + '%</span></div><p style="margin-top:4px">' + moved + "</p>" +
      '<div style="margin-top:12px">' + chart({w: 366, h: 132, weeks: all, on: [r.from.iso, r.to.iso], marks: marks, label: "Share of correct answers by week",
        band: all.map(function (w) { return ENGINE.interval(w.cells[c][0], w.cells[c][1], phi); }), lines: [{values: all.map(function (w) { return w.cells[c][0] / w.cells[c][1]; }), color: "#14573a"}]}) + "</div>" +
      (why ? '<section><h3>Why it is lost</h3><ul class="why">' + why + "</ul></section>" : "") +
      "<section><h3>What it said</h3><div>" + d.answers.map(function (a) {
        return '<div class="said"><span class="n">' + a.n + "×</span><div><b class=\"" + (a.status === "cited" ? "good" : a.status === "wrong" ? "fail" : "") + '">' + VERDICT[a.status] + "</b><p>" + quote(a) + "</p>" + a.entry.citations.map(function (u) { return '<div class="src">' + (ours(u) ? pageLink(u.slice(D.origin.length) || "/") : '<a href="#sources/' + encodeURIComponent(u) + '">' + esc(bare(u)) + "</a>") + "</div>"; }).join("") +
          (a.wrong.length ? '<p class="small">Should be ' + list(a.wrong.map(function (w) { return '<a href="#facts/' + w.fact + '">' + esc(show(w.fact, w.site)) + "</a>"; })) + "</p>" : "") + "</div></div>";
      }).join("") + "</div></section></aside>";
  }

  /* ---------- sources ---------- */
  function kindOf(u) { return ours(u) ? "Our site" : (D.sources[u] || [])[1] === "competitor" ? "Competitor" : "Independent"; }
  function vSources(arg) {
    var all = W.cited(W.last()), sel = arg ? decodeURIComponent(arg) : null, S = W.S();
    var on = all.filter(function (s) { return s.url === sel; })[0] || all.filter(function (s) { return !ours(s.url); })[0], total = CELLS.length * W.read(CELLS[0], W.last()).n;
    var shown = all.filter(function (s) { return UI.kind === "all" || (UI.kind === "ours") === ours(s.url); });
    var body = shown.map(function (s) {
      var bad = !ours(s.url) && W.wrongAt(s.url).length, cor = S.corr[s.url];
      return '<tr class="' + (s === on ? "on" : "") + '"><td><button type="button" class="rowbtn" data-f="' + esc(s.url) + '" data-do="go:sources/' + encodeURIComponent(s.url) + '"><b class="mono">' + esc(ours(s.url) ? s.url.slice(D.origin.length) || "/" : bare(s.url)) + "</b></button></td><td>" + kindOf(s.url) + '</td><td class="num">' + s.runs + '</td><td class="hide-s">' +
        esc(Object.keys(s.by).map(function (c) { return Q[G.q[c]].short; }).filter(function (x, i, l) { return l.indexOf(x) === i; }).join(", ")) + "</td><td>" + (cor ? (cor.status === "sent" ? "Correction sent" : '<span class="good">Corrected</span>') : bad ? '<span class="fail">' + plural(bad, "wrong fact") + "</span>" : "") + "</td></tr>";
    }).join("");
    return head("Answers", tabs(ANSWER_TABS, "sources", "Answers") + '<span class="push"><select data-on="kind" data-f="kind" aria-label="Show">' + [["all", "All sources"], ["theirs", "Other sites"], ["ours", "Our site"]].map(function (k) { return '<option value="' + k[0] + '"' + (UI.kind === k[0] ? " selected" : "") + ">" + k[1] + "</option>"; }).join("") + "</select></span>") +
      '<div class="split' + (sel ? " show" : "") + '"><div class="scroll"><table class="t"><thead><tr><th>Page</th><th>Kind</th><th class="num">Runs of ' + total + '</th><th class="hide-s">Cited for</th><th></th></tr></thead><tbody>' + body + "</tbody></table></div>" + (on ? source(on) : "") + "</div>";
  }
  function source(s) {
    var S = W.S(), qs = Object.keys(s.by).map(function (c) { return G.q[c]; }).filter(function (x, i, l) { return l.indexOf(x) === i; });
    var h = '<aside class="panel" aria-label="Source" tabindex="-1">' + closer("sources") + '<h2 class="mono" style="font-size:14px;overflow-wrap:anywhere">' + esc(bare(s.url)) + '</h2><p class="mute">' + kindOf(s.url) + "</p>";
    if (ours(s.url)) return h + "<section><h3>Cited by</h3><ul class=\"why\">" + Object.keys(s.by).map(function (c) { return '<li><a href="' + link(c) + '">' + esc(nameOf(c)) + "</a> · " + s.by[c] + " runs</li>"; }).join("") + "</ul><p>" + pageLink(s.url.slice(D.origin.length) || "/") + "</p></section></aside>";
    var wrong = W.wrongAt(s.url), cor = S.corr[s.url];
    if (wrong.length || cor) {
      h += "<section><h3>Wrong facts</h3>" + (wrong.length ? '<ul class="why">' + wrong.map(function (x) { return "<li>" + esc(REG[x.fact].label) + ': <mark class="x">' + esc(show(x.fact, x.value)) + "</mark> should be <a href=\"#facts/" + x.fact + '">' + esc(show(x.fact, S.facts[x.fact])) + "</a></li>"; }).join("") + "</ul>" : '<p class="good">Corrected ' + (cor.seen || "") + "</p>");
      if (wrong.length) h += cor && cor.status === "sent" ? '<p class="mute">Correction sent ' + cor.at + " by " + esc(first(cor.by)) + "</p>" : '<details style="margin:8px 0"><summary>Correction request</summary><pre style="margin-top:8px">' + esc(letter(s.url, wrong)) + "</pre></details>" + btn("Send correction", "correct:" + s.url, {off: may("correction") ? "" : "Only the SEO lead sends corrections"});
      h += "</section>";
    }
    qs.forEach(function (q) {
      var g = D.gaps[q], theirs = g && g.theirs[s.url];
      if (!theirs) return;
      h += "<section><h3>" + esc(Q[q].text) + '</h3><table class="t small"><thead><tr><th></th><th>This page</th><th>' + (g.page ? pageLink(g.page) : "Ours") + "</th></tr></thead><tbody>" + D.features.map(function (f) {
        function yn(v) { return '<span class="yn ' + (v ? "y" : "n") + '">' + (v ? "Yes" : "No") + "</span>"; }
        return "<tr><td>" + esc(f[1]) + "</td><td>" + yn(theirs[f[0]]) + "</td><td>" + (g.ours ? yn(g.ours[f[0]]) : '<span class="mute">No page</span>') + "</td></tr>";
      }).join("") + "</tbody></table>" + (function () {
        var f = D.fixes.filter(function (x) { return x.ticket && !S.fix[x.id].shipped && CELLS.some(function (c) { return G.q[c] === q && x.clears.some(function (k) { return D.panel.bases[c].indexOf(k) >= 0; }); }); })[0];
        return f ? '<p style="margin-top:8px"><a href="#fixes/' + f.id + '">' + esc(f.title) + "</a></p>" : "";
      })() + "</section>";
    });
    return h + "</aside>";
  }
  function letter(url, wrong) {
    var S = W.S(), one = wrong.length === 1;
    return "Subject: Correction for " + bare(url) + "\n\nHello,\n\nYour page about " + D.brand + " has " + (one ? "a detail that is" : "details that are") + " out of date:\n\n" + wrong.map(function (x) {
      return "- It says " + show(x.fact, x.value) + " for " + REG[x.fact].label + ". The current value is " + show(x.fact, S.facts[x.fact]) + ": " + D.origin + REG[x.fact].page;
    }).join("\n") + "\n\nCould you update it? We can confirm anything you need.\n\n" + D.brand + "\nhttps://" + D.domain + "\n";
  }

  /* ---------- facts ---------- */
  function vFacts(arg) {
    var S = W.S(), on = REG[arg] ? arg : "soc2";
    var rows = D.registry.map(function (f) {
      var st = W.statements(f.id), bad = st.filter(function (s) { return s.value !== S.facts[f.id]; }), said = W.said(f.id), n = said.right + said.wrongRuns;
      function where(own) { var l = st.filter(function (s) { return !!s.ours === own; }), b = l.filter(function (s) { return s.value !== S.facts[f.id]; }).length; return !l.length ? '<span class="mute">None</span>' : b ? '<span class="fail">' + b + " of " + l.length + " wrong</span>" : l.length + " right"; }
      return '<tr class="' + (f.id === on ? "on" : "") + '"><td><button type="button" class="rowbtn" data-f="' + f.id + '" data-do="go:facts/' + f.id + '"><b>' + esc(f.label) + "</b></button></td><td>" + esc(show(f.id, S.facts[f.id])) + (S.proposed[f.id] ? '<br><span class="small">' + esc(show(f.id, S.proposed[f.id].value)) + " proposed</span>" : "") + "</td><td>" + where(true) + "</td><td>" + where(false) + "</td><td>" +
        (!n ? '<span class="mute">Never said</span>' : said.wrongRuns ? '<span class="fail">' + said.wrongRuns + " of " + n + " wrong</span>" : n + " right") + "</td></tr>";
    }).join("");
    return head("Facts") + '<div class="split' + (REG[arg] ? " show" : "") + '"><div class="scroll"><table class="t"><thead><tr><th>Fact</th><th>Value</th><th>On the site</th><th>Elsewhere</th><th>In answers</th></tr></thead><tbody>' + rows + "</tbody></table></div>" + fact(on) + "</div>";
  }
  function fact(id) {
    var S = W.S(), f = REG[id], v = S.facts[id], p = S.proposed[id], said = W.said(id), st = W.statements(id), can = may("fact"), form;
    var no = can ? "" : "Only the SEO lead and the client change facts";
    if (p) {
      form = "<p>" + esc(first(p.by)) + " proposes <b>" + esc(show(id, p.value)) + '</b></p><div class="row" style="margin-top:8px">' + btn("Confirm", "confirm:" + id, {off: no || (p.by === S.as ? "A second person confirms a new value" : "")}) + btn("Withdraw", "withdraw:" + id, {quiet: true, off: no}) + "</div>" + (p.by === S.as ? '<p class="small mute" style="margin-top:8px">Someone else confirms it.</p>' : "");
    } else {
      var input = f.type === "choice" ? '<select id="newval" aria-label="New value">' + f.choices.map(function (c) { return "<option" + (c === v ? " selected" : "") + ">" + esc(c) + "</option>"; }).join("") + "</select>" : '<input id="newval" type="number" aria-label="New value" value="' + esc(v) + '" style="width:112px">';
      form = '<form class="row" data-form="propose:' + id + '">' + input + '<button class="btn quiet" type="submit"' + (no ? ' aria-disabled="true" title="' + no + '"' : "") + ">Propose</button></form>";
    }
    return '<aside class="panel" aria-label="Fact" tabindex="-1">' + closer("facts") + "<h2>" + esc(f.label) + '</h2><p class="big" style="margin:4px 0 12px">' + esc(show(id, v)) + "</p>" + form +
      (said.wrong.length ? "<section><h3>Wrong in answers</h3><ul class=\"why\">" + said.wrong.map(function (x) {
        return "<li><b>" + x.runs + '×</b> <mark class="x">' + esc(show(id, x.value)) + "</mark> in " + x.cells.filter(function (c, i, l) { return l.indexOf(c) === i; }).map(function (c) { return '<a href="' + link(c) + '">' + esc(nameOf(c)) + "</a>"; }).join("; ") +
          (x.from.length ? "<br>from " + x.from.map(function (u) { return u[0] === "/" ? pageLink(u) : '<a class="mono" href="#sources/' + encodeURIComponent(u) + '">' + esc(bare(u)) + "</a>"; }).join(", ") : "") + "</li>";
      }).join("") + "</ul></section>" : "") +
      "<section><h3>Stated on</h3>" + (st.length ? '<ul class="why">' + st.slice().sort(function (a, b) { return (a.value === v) - (b.value === v); }).map(function (s) {
        return "<li>" + (s.ours ? pageLink(s.where) : '<a class="mono" href="#sources/' + encodeURIComponent(s.where) + '">' + esc(bare(s.where)) + "</a>") + ' <span class="mute">' + esc(s.part) + "</span><br>" + (s.value === v ? esc(show(id, s.value)) : '<mark class="x">' + esc(show(id, s.value)) + "</mark>") + "</li>";
      }).join("") + "</ul>" : '<p class="mute">Nowhere.</p>') + "</section></aside>";
  }

  /* ---------- site ---------- */
  var SITE_TABS = [["site", "Pages"], ["issues", "Issues"], ["files", "Files"], ["crawls", "Crawls"]];
  function siteHead(on) { return head("Site", tabs(SITE_TABS, on, "Site")); }
  function sev(s) { return '<span class="sev ' + s + '">' + s.charAt(0).toUpperCase() + s.slice(1) + "</span>"; }
  function crawledAt() { return D.crawls[0].at.split(" ").slice(0, 3).join(" "); }
  function vSite(arg) {
    var path = D.pages[arg] ? arg : "/pricing", now = W.findings(), by = {}, groups = {};
    now.forEach(function (f) { by[f.path] = (by[f.path] || 0) + 1; });
    Object.keys(D.pages).sort().forEach(function (p) { var g = "/" + (p.split("/")[1] || ""), k = Object.keys(D.pages).filter(function (x) { return x.indexOf(g + "/") === 0; }).length ? g : "Other"; (groups[p === "/" ? "Other" : k] = groups[p === "/" ? "Other" : k] || []).push(p); });
    var tree = Object.keys(groups).sort(function (a, b) { return (a === "Other") - (b === "Other") || (a < b ? -1 : 1); }).map(function (g) {
      return "<h3>" + (g === "Other" ? "Top level" : esc(g)) + "</h3>" + groups[g].map(function (p) { return '<a href="#page' + esc(p) + '" data-f="' + esc(p) + '"' + (p === path ? ' aria-current="page"' : "") + "><span>" + esc(p) + "</span>" + (by[p] ? '<span class="fail" title="' + plural(by[p], "issue") + '">' + by[p] + "</span>" : "") + "</a>"; }).join("");
    }).join("");
    return siteHead("site") + '<div class="site paged"><nav class="tree' + (D.pages[arg] ? "" : " open") + '" aria-label="Pages">' + tree + "</nav><div>" + page(path, now.filter(function (f) { return f.path === path; })) + "</div></div>";
  }
  function issueRow(f) {
    var fx = fixesFor(f.rule + ":" + f.path)[0];
    return "<tr><td>" + sev(f.severity) + "</td><td><b>" + esc(D.rules[f.rule].title) + '</b><br><span class="mute">' + esc(f.evidence) + "</span></td><td>" + (fx ? '<a href="#fixes/' + fx.id + '">' + (fx.ticket ? "Ticket" : "Fix") + "</a>" : "") + "</td></tr>";
  }
  function page(path, found) {
    var p = D.pages[path], S = W.S(), since = D.fixes.filter(function (f) { var s = S.fix[f.id]; return s.shipped && !D.state[f.id].shipped && (f.target === path || f.clears.some(function (k) { return k.slice(k.indexOf(":") + 1) === path; })); });
    var h = '<p class="back"><a href="#site">All pages</a></p><div class="row between" style="margin-bottom:16px"><h2 class="mono" style="font-size:16px">' + esc(path) + '</h2><span class="mute">Read ' + crawledAt() + (since.length ? ". Shipped since: " + since.map(function (f) { return '<a href="#fixes/' + f.id + '">' + f.id + "</a>"; }).join(", ") : "") + "</span></div>";
    if (found.length) h += '<table class="t" style="margin-bottom:24px"><tbody>' + found.map(issueRow).join("") + "</tbody></table>";
    if (p.chain && p.chain.length) h += "<p>Redirects: " + p.chain.concat([p.final]).map(function (x) { return pageLink(x); }).join(" → ") + "</p>";
    if (p.status !== 200) return h + "<p>HTTP " + p.status + ". Linked from " + (p.inlinks || []).map(pageLink).join(", ") + "</p>";
    var t = p.title || "(no title)", d = p.desc || p.lead || "", noidx = (p.robots || "").indexOf("noindex") >= 0, canon = p.canonical && p.canonical !== D.origin + path;
    h += '<div class="cols"><section><h3>Search result</h3><div class="serp"><div class="small mute">' + esc(D.domain + (path === "/" ? "" : path.replace(/\/$/, "").replace(/\//g, " › "))) + '</div><div class="t1">' + esc(t.length > 60 ? t.slice(0, 59) + "…" : t) + "</div><div>" + esc(d.length > 158 ? d.slice(0, 157) + "…" : d) + "</div>" + (p.desc ? "" : '<div class="small mute">No description, so the engine picks this text.</div>') + "</div></section>" +
      '<section><h3>Who can read it</h3><table class="t small"><thead><tr><th>Crawler</th><th>Allowed</th><th>Indexable</th><th class="num">Words</th></tr></thead><tbody>' + D.bots.map(function (b) {
        var ok = D.robots.bots[b];
        return '<tr><td class="mono">' + esc(b) + "</td><td>" + (ok ? "Yes" : '<span class="fail">No</span>') + "</td><td>" + (!ok ? "" : noidx ? '<span class="fail">Noindex</span>' : canon ? '<span class="fail">Canonical elsewhere</span>' : "Yes") + '</td><td class="num">' + (ok ? p.words : "") + "</td></tr>";
      }).join("") + "</tbody></table></section>" +
      '<section><h3>Head</h3><dl class="kv"><dt>Title</dt><dd>' + esc(p.title || "None") + "</dd><dt>Description</dt><dd>" + esc(p.desc || "None") + "</dd><dt>Robots</dt><dd>" + esc(p.robots || "None") + "</dd><dt>Canonical</dt><dd>" + esc(p.canonical || "None") + "</dd><dt>H1</dt><dd>" + ((p.h1 || []).map(esc).join("<br>") || "None") +
      "</dd><dt>hreflang</dt><dd>" + ((p.hreflang || []).map(function (x) { return esc(x[0] + " " + x[1].replace(D.origin, "")); }).join("<br>") || "None") + "</dd><dt>Weight</dt><dd>" + (p.page_bytes >= 1e5 ? (p.page_bytes / 1e6).toFixed(2) + " MB" : Math.max(1, Math.round((p.page_bytes || 0) / 1e3)) + " KB") + "</dd></dl></section>" +
      "<section><h3>Structured data</h3>" + ((p.jsonld || []).map(function (j) { return (j.problems.length ? '<p class="fail">' + esc(j.problems.join("; ")) + "</p>" : "") + "<pre>" + esc(pretty(j.raw)) + "</pre>"; }).join("") || '<p class="mute">None.</p>') + "</section>" +
      ((p.imgs || []).length ? '<section class="wide scroll"><h3>Images</h3><table class="t small"><thead><tr><th>File</th><th class="num">MB</th><th>Loading</th><th>Size</th><th>Alt</th></tr></thead><tbody>' + p.imgs.map(function (i) {
        return '<tr><td class="mono">' + esc(i.src) + '</td><td class="num">' + (i.bytes / 1e6).toFixed(2) + "</td><td>" + esc(i.loading || "eager") + "</td><td>" + (i.width ? i.width + " × " + i.height : '<span class="fail">Missing</span>') + "</td><td>" + (i.alt ? esc(i.alt) : '<span class="fail">Missing</span>') + "</td></tr>";
      }).join("") + "</tbody></table></section>" : "") + "</div>";
    return h;
  }
  function pretty(raw) { try { return JSON.stringify(JSON.parse(raw), null, 1); } catch (e) { return raw; } }

  function vIssues() {
    var now = W.findings(), keys = now.map(function (f) { return f.rule + ":" + f.path; }), done = D.findings.filter(function (f) { return keys.indexOf(f.rule + ":" + f.path) < 0; });
    function group(fs) {
      var g = {};
      fs.forEach(function (f) { var k = f.rule + "|" + f.template; (g[k] = g[k] || {rule: f.rule, severity: f.severity, items: []}).items.push(f); });
      return Object.keys(g).map(function (k) { g[k].weight = causeWeight(g[k].severity, g[k].items.length); return g[k]; }).sort(function (a, b) { return b.weight - a.weight || (a.rule < b.rule ? -1 : 1); });
    }
    function rows(gs) {
      return gs.map(function (g) {
        return "<tr><td>" + sev(g.severity) + '</td><td><b title="' + esc(D.rules[g.rule].why) + '">' + esc(D.rules[g.rule].title) + "</b>" + g.items.map(function (f) { return '<div class="small">' + pageLink(f.path) + ' <span class="mute">' + esc(f.evidence) + "</span></div>"; }).join("") + '</td><td class="nw">' +
          fixLinks(g.items) + "</td></tr>";
      }).join("");
    }
    function fixLinks(items) { var ids = {}; items.forEach(function (f) { fixesFor(f.rule + ":" + f.path).forEach(function (x) { ids[x.id] = x; }); }); return Object.keys(ids).map(function (k) { return '<a href="#fixes/' + k + '">' + (W.S().fix[k].shipped ? "Shipped" : ids[k].ticket ? "Ticket" : "Fix") + "</a>"; }).join("<br>"); }
    var gs = group(now), shown = gs.filter(function (g) { return UI.sev === "all" || g.severity === UI.sev; });
    return siteHead("issues") + '<div class="row between" style="margin-bottom:12px"><h2>Health ' + healthScore(now) + " of 100, was " + D.health + '</h2><select data-on="sev" data-f="sev" aria-label="Severity">' + ["all", "high", "medium", "low"].map(function (s) { return '<option value="' + s + '"' + (UI.sev === s ? " selected" : "") + ">" + (s === "all" ? "Every severity" : s.charAt(0).toUpperCase() + s.slice(1)) + "</option>"; }).join("") + "</select></div>" +
      (shown.length ? '<table class="t"><thead><tr><th style="width:80px">Severity</th><th>Issue</th><th style="width:80px"></th></tr></thead><tbody>' + rows(shown) + "</tbody></table>" : '<p class="empty">Nothing open.</p>') +
      (done.length ? '<details style="margin-top:20px"><summary>' + done.length + ' fixed since 2 Nov</summary><table class="t" style="margin-top:8px"><tbody>' + rows(group(done)) + "</tbody></table></details>" : "");
  }
  function vFiles() {
    var open = W.open();
    return siteHead("files") + '<div class="cols"><section><h3>robots.txt</h3><pre>' + esc(D.robots.text) + '</pre><table class="t small" style="margin-top:12px"><tbody>' + D.bots.map(function (b) { return '<tr><td class="mono">' + esc(b) + '</td><td class="num">' + (D.robots.bots[b] ? "May read the site" : '<span class="fail">Blocked</span>') + "</td></tr>"; }).join("") + "</tbody></table></section>" +
      "<section><h3>llms.txt" + (W.S().fix["F-llms"].shipped ? "" : ", not published") + "</h3><pre>" + esc(D.llms_txt) + "</pre></section>" +
      '<section class="wide"><h3>sitemap.xml</h3><table class="t small"><thead><tr><th>Page</th><th>Read as</th></tr></thead><tbody>' + D.sitemap.map(function (p) {
        var g = D.pages[p], bad = open.indexOf("sitemap_entry:" + p) >= 0 || (g && (g.robots || "").indexOf("noindex") >= 0), what = !g ? "Not reached" : g.chain && g.chain.length ? "Redirects to " + g.final : (g.robots || "").indexOf("noindex") >= 0 ? "Noindex" : g.status === 200 ? "OK" : "HTTP " + g.status;
        return "<tr><td>" + pageLink(p) + "</td><td>" + (bad ? '<span class="fail">' + esc(what) + "</span>" : esc(what)) + "</td></tr>";
      }).join("") + "</tbody></table></section></div>";
  }
  function vCrawls() {
    var S = W.S(), all = S.crawls.slice().reverse().concat(D.crawls), names = {baseline: "First audit", weekly: "Weekly", verify: "After shipping", confirm: "Requested", manual: "Requested"};
    function what(keys) { return keys.map(function (k) { var x = causeText(k); return '<div class="small">' + esc(x.title) + " " + pageLink(x.path) + "</div>"; }).join(""); }
    return siteHead("crawls") + (D.alerts.length ? '<section style="margin-bottom:24px"><h2>Alerts</h2><table class="t"><thead><tr><th>Raised</th><th>What changed</th><th class="hide-s">Answers at risk</th><th>Closed</th></tr></thead><tbody>' + D.alerts.map(function (a) {
      return '<tr><td class="nw">' + esc(a.raised) + "</td><td>" + esc(a.change) + '</td><td class="hide-s">' + a.at_risk + "</td><td>" + (a.resolved ? esc(a.resolved) : '<span class="fail">Open</span>') + "</td></tr>";
    }).join("") + "</tbody></table></section>" : "") + '<h2>Crawls</h2><div class="scroll"><table class="t"><thead><tr><th>Run</th><th class="hide-s">Why</th><th class="num">Health</th><th>New</th><th>Gone</th></tr></thead><tbody>' + all.map(function (c) {
      return '<tr><td class="nw">' + esc(c.at) + '</td><td class="hide-s">' + esc(names[c.reason] || c.reason) + '</td><td class="num">' + c.health + "</td><td>" + (c["new"].length ? what(c["new"]) : "") + "</td><td>" + (c.gone.length > 3 ? "<details><summary>" + c.gone.length + " issues</summary>" + what(c.gone) + "</details>" : what(c.gone)) + "</td></tr>";
    }).join("") + "</tbody></table></div>";
  }

  /* ---------- fixes ---------- */
  function stateOf(f) {
    var S = W.S(), s = S.fix[f.id], lock = W.locked()[f.id];
    if (s.shipped) return {k: "shipped", text: (f.ticket ? "Done " : "Shipped ") + s.at};
    if (s.rejected) return {k: "rejected", text: "Rejected"};
    if (W.openFixes().indexOf(f) < 0) return {k: "shipped", text: "Already clear"};
    if (f.ticket) return s.assignee ? {k: "tickets", text: s.assignee.split(" ")[0] + " has it"} : {k: "tickets", text: "Unassigned"};
    if (lock) return {k: "wait", text: "Waits for " + lock, lock: lock};
    if (W.ready(f)) return {k: "ready", text: "Ready to ship"};
    return {k: "wait", text: "Needs " + f.approvals.filter(function (r) { return !s.approved_by[r]; }).map(function (r) { return ROLE[r]; }).join(", ")};
  }
  function canApprove(f) { var s = W.S().fix[f.id]; return !f.ticket && !s.shipped && !s.rejected && f.approvals.indexOf(W.me().role) >= 0 && !s.approved_by[W.me().role]; }
  function planned(p) { return [].concat.apply([], p.steps.map(function (s) { return s.fixes; })).concat(p.rest); }
  function planOut() {
    var S = W.S(), p = W.plan(S.hours), ids = planned(p), left = Math.round((S.hours - p.hours - p.rest_hours) * 100) / 100;
    var ready = ids.filter(function (i) { return stateOf(W.FX[i]).k === "ready"; }), mine = ids.filter(function (i) { return canApprove(W.FX[i]); });
    var go = ready.length && may("ship") ? btn("Ship " + ready.length, "shipmany:" + ready.join(",")) : mine.length ? btn("Approve " + mine.length, "approvemany:" + mine.join(",")) : "";
    function seg(fixes, h, gain, cls) { return '<button type="button" class="' + cls + '" style="flex:' + h + ' 1 124px" data-do="go:fixes/' + fixes[0] + '" title="' + esc(fixes.map(function (i) { return W.FX[i].title; }).join("\n")) + '"><b>' + esc(fixes.map(function (i) { return W.FX[i].title; }).join(" + ")) + "</b>" + (gain ? "+" + num(gain) + ", " : "Site health, ") + hrs(h) + "</button>"; }
    return {go: go, sum: "<h2>" + (p.gain >= 0.5 ? "+" + num(p.gain) + " correct answers a month" : "No fix in this time wins answers") + "</h2><p class=\"mute\">" + num(p.now) + " a month now" + (p.stuck.length ? "; " + plural(p.stuck.length, "answer") + " wait for an experiment" : "") + "</p>",
      track: p.steps.map(function (s) { return seg(s.fixes, s.hours, s.gain, ""); }).join("") + p.rest.map(function (i) { return seg([i], W.FX[i].hours, 0, "rest"); }).join("") + (left > 0 ? '<div class="left" style="flex:' + left + ' 1 72px">' + hrs(left) + " free</div>" : "")};
  }
  var GROUPS = [["ready", "Ready to ship"], ["wait", "Waiting"], ["tickets", "Tickets"], ["rejected", "Rejected"], ["shipped", "Shipped"]];
  function vFixes(arg) {
    var S = W.S(), by = {}, all = W.plan(400), o = planOut();
    D.fixes.forEach(function (f) { var k = stateOf(f).k; (by[k] = by[k] || []).push(f); });
    var on = W.FX[arg] || W.FX[planned(W.plan(S.hours))[0]] || (by.ready || by.wait || by.tickets || by.shipped)[0], mineN = D.fixes.filter(canApprove).length;
    function row(f) {
      var st = stateOf(f), g = all.part[f.id];
      return '<button type="button" class="fixrow' + (f === on ? " on" : "") + '" data-f="' + f.id + '" data-do="go:fixes/' + f.id + '"><span><b>' + esc(f.title) + '</b><br><span class="mono mute">' + esc(f.target) + '</span></span><span class="num">' + (g ? "+" + num(g) : "") + '</span><span class="num">' + (st.k === "shipped" ? "" : hrs(f.hours)) + "</span><span>" + esc(st.text) + "</span></button>";
    }
    return head("Fixes", mineN ? '<span class="mute">' + mineN + " need your approval</span>" : "") +
      '<section class="plan" aria-label="Plan"><div class="top"><label>Hours available: <b id="hoursnow">' + S.hours + '</b><input type="range" id="hours" min="1" max="40" step="1" value="' + S.hours + '"></label><div id="plansum">' + o.sum + '</div><div id="plango">' + o.go + '</div></div><div class="track" id="plantrack">' + o.track + "</div></section>" +
      '<div class="split' + (W.FX[arg] ? " show" : "") + '"><div class="list"><div class="fixrow fixhead"><span></span><span class="num" title="Correct answers a month this fix helps win back">Answers</span><span class="num">Effort</span><span></span></div>' + GROUPS.filter(function (g) { return by[g[0]]; }).map(function (g) {
        var l = by[g[0]].slice().sort(function (a, b) { return (all.part[b.id] || 0) - (all.part[a.id] || 0); });
        return "<h2>" + g[1] + "</h2>" + l.map(row).join("");
      }).join("") + "</div>" + fixPanel(on, all) + "</div>";
  }
  function fixPanel(f, all) {
    var S = W.S(), s = S.fix[f.id], st = stateOf(f), a = "", role = W.me().role;
    if (st.k === "rejected") a = "<p>" + esc(first(s.rejected.by)) + ": " + esc(s.rejected.reason) + '</p><div class="row" style="margin-top:8px">' + btn("Reopen", "reopen:" + f.id, {quiet: true, off: may("ship") ? "" : "Only the leads reopen fixes"}) + "</div>";
    else if (st.k === "shipped") a = "<p>" + esc(st.text) + (s.by && !f.ticket ? " by " + esc(first(s.by)) : "") + (s.verified ? ". Verified by crawl " + esc(s.verified) : "") + ".</p>";
    else if (f.ticket) a = '<label class="row">Assign to <select data-on="assign:' + f.id + '" data-f="assign"' + (may("assign") ? "" : " disabled") + ">" + ["", "Owen Park", "Rhea Malik"].map(function (n) { return '<option value="' + n + '"' + (s.assignee === n || (n && s.assignee && s.assignee.indexOf(n) === 0) ? " selected" : "") + ">" + (n || "Nobody") + "</option>"; }).join("") + "</select></label>";
    else {
      var why = st.lock ? st.lock + " is still measuring answers this would change" : !W.ready(f) ? st.text : may("ship") ? "" : "Only the leads ship";
      a = '<div class="row">' + (canApprove(f) ? btn("Approve", "approve:" + f.id) : "") + btn("Ship", "ship:" + f.id, {off: why, quiet: canApprove(f)}) + btn("Test it", "go:experiments/new/" + f.id, {quiet: true}) + "</div>" +
        '<p class="small mute" style="margin-top:8px">' + f.approvals.map(function (r) { return ROLE[r] + ": " + (s.approved_by[r] ? "approved by " + esc(first(s.approved_by[r])) : "waiting"); }).join("<br>") + (st.lock ? "<br>" + esc(why) + "." : "") + "</p>" +
        (role === "seo" || role === "web" ? '<details style="margin-top:8px"><summary>Reject</summary><form class="row" style="margin-top:8px" data-form="reject:' + f.id + '"><input type="text" id="reason" aria-label="Reason" placeholder="Reason" maxlength="200"><button class="btn quiet" type="submit">Reject</button></form></details>' : "");
    }
    var wins = CELLS.filter(function (c) { return f.clears.some(function (k) { return D.panel.bases[c].indexOf(k) >= 0; }); }), extra = [];
    all.steps.forEach(function (x) { if (x.fixes.indexOf(f.id) >= 0) extra = x.fixes.filter(function (i) { return i !== f.id; }); });
    var dr = f.draft && f.draft.text ? f.draft : null;
    return '<aside class="panel" aria-label="Fix" tabindex="-1">' + closer("fixes") + "<h2>" + esc(f.title) + '</h2><p style="margin-bottom:12px">' + pageLink(f.target) + ' <span class="mute">' + f.id + "</span></p>" + a +
      "<section><h3>Now</h3><pre class=\"was\">" + esc(f.before || "Nothing") + "</pre><h3 style=\"margin-top:12px\">" + (f.ticket ? "Done when" : "After") + "</h3><pre class=\"now\">" + esc(f.after || "Nothing") + "</pre>" + (f.note ? '<p class="small mute" style="margin-top:8px">' + esc(f.note) + "</p>" : "") + "</section>" +
      (dr && dr.problems.length ? "<section><h3>" + (f.ticket ? "Brief, with lines to check" : "Model draft held back") + "</h3><p>" + esc(dr.text) + '</p><ul class="why small fail">' + dr.problems.map(function (p) { return "<li>" + esc(p) + "</li>"; }).join("") + "</ul></section>" : "") +
      (wins.length ? "<section><h3>Answers it reaches</h3>" + map(wins, null, {}) + (extra.length ? '<p class="small" style="margin-top:8px">Pays off with ' + extra.map(function (i) { return '<a href="#fixes/' + i + '">' + i + "</a>"; }).join(", ") + ".</p>" : "") + "</section>" : "") +
      (f.resolves.length ? "<section><h3>Clears</h3><ul class=\"small\">" + f.resolves.map(function (k) { return "<li>" + esc(D.rules[k[0]].title) + " " + pageLink(k[1]) + "</li>"; }).join("") + "</ul></section>" : "") +
      (f.payloads.length ? "<section><details><summary>" + plural(f.payloads.length, "request") + "</summary><pre style=\"margin-top:8px\">" + esc(f.payloads.map(function (c) { return c.method + " " + c.endpoint + "\n" + JSON.stringify(c.body, null, 1); }).join("\n\n")) + "</pre></details></section>" : "") + "</aside>";
  }

  /* ---------- experiments ---------- */
  function map(treated, control, out) {
    return '<table class="map"><thead><tr><th></th>' + ENG.map(function (e) { return '<th scope="col">' + eng(e).split(" ")[0] + "</th>"; }).join("") + "</tr></thead><tbody>" + D.questions.map(function (q) {
      return '<tr><th scope="row">' + esc(q.short) + "</th>" + ENG.map(function (e) {
        var c = q.id + "|" + e, k = treated.indexOf(c) >= 0 ? "tr" : control && control.indexOf(c) >= 0 ? "co" : out[c] ? "ex" : "", t = {tr: "Measured", co: "Compared with", ex: "Left out: " + out[c]}[k] || "";
        return '<td class="' + k + '"' + (t ? ' title="' + esc(t) + '"' : "") + '><span class="skip">' + t + "</span></td>";
      }).join("") + "</tr>";
    }).join("") + "</tbody></table>";
  }
  var SWATCH = '<div class="key"><span><i class="c"></i>Measured</span><span><i style="background:#c9d1c6"></i>Compared with</span><span><i style="background:repeating-linear-gradient(135deg,#fcfdf9 0 3px,#cfd6c8 3px 4px)"></i>Left out</span></div>';
  function outOf(xs) { var o = {}; xs.forEach(function (x) { o[x.cell] = x.why; }); return o; }
  function reasons(xs) {
    var by = {};
    xs.forEach(function (x) { (by[x.why] = by[x.why] || []).push(x.cell); });
    return Object.keys(by).length ? '<details style="margin-top:12px"><summary>' + plural(xs.length, "answer") + ' left out</summary><ul class="why small">' + Object.keys(by).map(function (w) { return "<li>" + esc(w.charAt(0).toUpperCase() + w.slice(1)) + ': <span class="mute">' + esc(by[w].map(nameOf).join("; ")) + "</span></li>"; }).join("") + "</ul></details>" : "";
  }
  var SAY = {worked: "Worked", hurt: "Hurt", "no effect": "No effect found", running: "Running", stopped: "Stopped", invalid: "Cannot be read"};
  function vExperiments(arg) {
    var S = W.S(), xs = S.exps.slice().reverse(), isNew = arg.indexOf("new") === 0, on = xs.filter(function (x) { return x.id === arg; })[0] || xs[0];
    var nav = xs.map(function (x) {
      var r = W.analyse(x);
      return '<a href="#experiments/' + x.id + '" data-f="' + x.id + '" style="font-family:var(--sans);font-size:14px"' + (!isNew && x === on ? ' aria-current="page"' : "") + "><span>" + esc(x.fixes.map(function (i) { return W.FX[i].title; }).join(" + ")) + "<br><span class=\"small\">" + SAY[r.verdict] + (r.effect !== null && r.verdict !== "running" && r.verdict !== "stopped" ? ", " + pts(r.effect) + " points" : r.verdict === "running" ? ", decides " + W.label(W.isoOf(x.decide)) : "") + "</span></span></a>";
    }).join("");
    return head("Experiments", '<span class="push">' + (isNew ? "" : btn("New experiment", "go:experiments/new")) + "</span>") + '<div class="site"><nav class="tree" aria-label="Experiments">' + nav + "</nav><div>" + (isNew ? newExperiment(arg.split("/")[1]) : experiment(on)) + "</div></div>";
  }
  function chartWidth() { var v = view.clientWidth || 900; return window.innerWidth <= 760 ? v - 32 : window.innerWidth <= 1180 ? v - 316 : Math.min(980, v - 376); }
  function experiment(x) {
    var r = W.analyse(x), all = W.weeks().filter(function (w) { return w.ts <= (x.ended || x.decide + 86400); }), S = W.S();
    var tr = r.cells.filter(function (c) { return c.treated; }).map(function (c) { return c.cell; }), co = r.cells.filter(function (c) { return !c.treated; }).map(function (c) { return c.cell; });
    function avg(cs) { return all.map(function (w) { return cs.length ? cs.reduce(function (s, c) { return s + w.cells[c][0] / w.cells[c][1]; }, 0) / cs.length : null; }); }
    var over = r.verdict !== "running" && r.verdict !== "stopped" && r.verdict !== "invalid", h = "<h2>" + esc(x.fixes.map(function (i) { return W.FX[i].title; }).join(" + ")) + '</h2><p class="mute">' + x.id + ", started " + x.at + " by " + esc(first(x.by)) + ", " + (x.ended ? "stopped " + W.label(W.isoOf(x.ended)) : (S.now >= x.decide ? "decided " : "decides ") + W.label(W.isoOf(x.decide))) + "</p>";
    h += '<p style="margin:16px 0 4px" class="big">' + SAY[r.verdict] + (over ? ", " + pts(r.effect) + " points" : "") + "</p>";
    if (over) h += "<p>Between " + (pts(r.low) || 0) + " and " + (pts(r.high) || 0) + " points. A gap this large by chance: " + (r.p < 0.001 ? "less than 1 in 1,000" : pc(r.p) + " in 100") + ".</p>";
    else if (r.verdict === "running") h += '<p class="row">' + (r.effect === null ? "No assistant has read the change twice yet." : "Waiting for two readings from " + (list(r.waiting.map(eng)) || "every assistant") + ".") + btn("Stop", "stop:" + x.id, {quiet: true, off: may("experiment") ? "" : "Only the leads stop experiments"}) + "</p>";
    var marks = [{ts: x.started, text: "Shipped " + x.at, short: "Shipped"}];
    h += '<div style="margin:16px 0 0;max-width:980px">' + chart({w: Math.max(300, chartWidth()), h: 240, weeks: all, marks: marks, label: "Correct answers by week, measured and compared", lines: [{values: avg(co), color: "#7d8b83", dash: true}, {values: avg(tr), color: "#14573a"}]}) + "</div>" +
      '<div class="key" style="margin-top:4px"><span><svg width="24" height="8" aria-hidden="true"><line x1="0" x2="24" y1="4" y2="4" stroke="#14573a" stroke-width="2"/></svg> ' + plural(tr.length, "measured answer") + '</span><span><svg width="24" height="8" aria-hidden="true"><line x1="0" x2="24" y1="4" y2="4" stroke="#7d8b83" stroke-width="2" stroke-dasharray="5 4"/></svg> ' + co.length + " to compare with</span></div>";
    return h + '<div style="margin-top:24px">' + map(tr, co, outOf(r.excluded)) + SWATCH + reasons(r.excluded) + "</div>";
  }
  function newExperiment(id) {
    var S = W.S(), can = W.openFixes().filter(function (f) { return !f.ticket; });
    if (!can.length) return '<p class="empty">Every fix has shipped. There is nothing left to test.</p>';
    var gain = W.plan(400).part, f = W.FX[id] && can.indexOf(W.FX[id]) >= 0 ? W.FX[id] : can.slice().sort(function (a, b) { return (gain[b.id] || 0) - (gain[a.id] || 0); })[0], d = W.design([f.id]), st = stateOf(f);
    var decide = W.S().now + (d.decide_days - 7) * 86400, off = d.problem || (!may("experiment") ? "Only the leads start experiments" : st.lock ? "It would disturb " + st.lock : st.k !== "ready" ? st.text : "");
    var noon = Math.floor(decide / 86400) * 86400 + 43200;
    while (noon < decide || new Date(noon * 1000).getUTCDay() !== 1) noon += 86400;
    return '<h2>New experiment</h2><div class="row" style="margin:12px 0"><select data-on="expfix" data-f="expfix" aria-label="Fix to test">' + can.map(function (x) { return '<option value="' + x.id + '"' + (x === f ? " selected" : "") + ">" + esc(x.title) + "</option>"; }).join("") + "</select>" + btn("Ship and measure", "start:" + f.id, {off: off}) + "</div>" +
      (off ? "<p>" + esc(off) + (/[.]$/.test(off) ? "" : ".") + (st.k === "wait" && !d.problem ? ' <a href="#fixes/' + f.id + '">Open the fix</a>' : "") + "</p>" : "") +
      (d.problem ? "" : '<dl class="kv" style="margin:12px 0 20px;grid-template-columns:200px 1fr"><dt>Decides</dt><dd>' + W.label(W.isoOf(noon), true) + '</dd><dt title="Found four times out of five">Smallest effect it can find</dt><dd>' + pc(d.detectable) + " points</dd><dt>Until then</dt><dd>Fixes that touch these answers wait</dd></dl>") +
      map(d.treated, d.control, outOf(d.excluded)) + SWATCH + reasons(d.excluded);
  }

  /* ---------- settings ---------- */
  var SET_TABS = [["settings", "Sampling"], ["jobs", "Jobs"], ["access", "Access"], ["audit", "Audit log"], ["rules", "Rules"], ["evals", "Checks"]];
  function denied(what) { return '<p class="empty">' + esc(first(W.S().as)) + " can't open " + what + ". Iris Novak gives access.</p>"; }
  function vSettings(which) {
    var S = W.S(), O = D.ops, h = head("Settings", tabs(SET_TABS, which, "Settings")), ed = may("settings");
    if (which === "settings") {
      return h + '<form data-form="settings" class="stack2" style="max-width:720px"><dl class="kv" style="grid-template-columns:200px 1fr;align-items:center"><dt><label for="runs">Times each question is asked</label></dt><dd><input type="number" id="runs" min="5" max="50" value="' + S.runs + '"' + (ed ? "" : " disabled") + '></dd><dt>Site crawl</dt><dd>Monday ' + ("0" + O.settings.crawl_hour).slice(-2) + ":00, and " + O.settings.verify_after_min + " minutes after shipping</dd><dt>Questions asked</dt><dd>Monday " + O.settings.poll_hour + ":00</dd><dt>Alerts</dt><dd>" + esc(O.settings.alert_channel) + "</dd></dl>" +
        '<table class="t"><thead><tr><th>Question</th><th class="num">Asked a month</th></tr></thead><tbody>' + D.questions.map(function (q) { return "<tr><td>" + esc(q.text) + '</td><td class="num"><input type="number" min="0" max="1000000" data-ask="' + q.id + '" aria-label="' + esc(q.text) + ', asked a month" style="width:104px;text-align:right" value="' + S.asks[q.id] + '"' + (ed ? "" : " disabled") + "></td></tr>"; }).join("") + "</tbody></table>" +
        (ed ? '<button class="btn" type="submit">Save</button>' : '<p class="mute">Only the admin changes these.</p>') + "</form>";
    }
    if (which === "jobs") {
      if (!may("ops")) return h + denied("jobs");
      var kinds = {"crawl.run": "Crawl", "answers.poll": "Ask", "fix.ship": "Ship", notify: "Notify"}, bad = O.jobs.filter(function (j) { return j.error; }), rest = O.jobs.filter(function (j) { return !j.error; });
      var table = function (js) { return '<div class="scroll"><table class="t"><thead><tr><th>Queued</th><th>Job</th><th class="num">Attempts</th><th>State</th></tr></thead><tbody>' + js.map(function (j) { return '<tr><td class="nw">' + esc(j.at) + "</td><td>" + (kinds[j.kind] || esc(j.kind)) + " " + esc(D.engines[j.what] ? eng(j.what) : j.what) + (j.error ? '<br><span class="small mute">' + esc(j.error) + "</span>" : "") + '</td><td class="num">' + j.attempts + "</td><td>" + (j.status === "done" ? "Done" : '<span class="fail">' + esc(j.status) + "</span>") + "</td></tr>"; }).join("") + "</tbody></table></div>"; };
      return h + (bad.length ? "<h2>Failed, then recovered</h2>" + table(bad) : "") + '<h2 style="margin-top:20px">Last 20</h2>' + table(rest.slice(0, 20));
    }
    if (which === "access") {
      var names = {"crawl.run": "Run a crawl", "fix.approve": "Approve a fix", "fix.ship": "Ship a fix", "ticket.assign": "Assign a ticket", "errors.manage": "Retry failed jobs", "settings.edit": "Change settings", read: "Read results", "ops.read": "Read jobs and the audit log", "experiment.run": "Run an experiment", "fact.change": "Change a fact", "correction.send": "Send a correction"};
      return h + '<div class="cols"><section class="scroll"><h2>Roles</h2><table class="t"><thead><tr><th></th>' + O.roles.roles.map(function (r) { return "<th>" + esc(r) + "</th>"; }).join("") + "</tr></thead><tbody>" + Object.keys(O.roles.actions).map(function (a) { return "<tr><td>" + (names[a] || esc(a)) + "</td>" + O.roles.actions[a].map(function (v) { return "<td>" + (v ? "Yes" : '<span class="mute">No</span>') + "</td>"; }).join("") + "</tr>"; }).join("") + "</tbody></table></section>" +
        '<section><h2>Connections</h2><table class="t"><thead><tr><th>Service</th><th>Mode</th><th class="num">Calls</th></tr></thead><tbody>' + O.integrations.map(function (i) { return "<tr><td>" + esc(i.name) + '<br><span class="mono mute">' + esc(i.env.join(", ")) + "</span></td><td>" + (i.mode === "mock" ? "Simulated" : esc(i.mode)) + '</td><td class="num">' + num(i.calls) + "</td></tr>"; }).join("") + "</tbody></table></section></div>";
    }
    if (which === "audit") {
      if (!may("ops")) return h + denied("the audit log");
      return h + '<h2 style="margin-bottom:8px">' + (O.verify.ok ? "The chain is intact" : '<span class="fail">The chain is broken</span>') + '</h2><div class="scroll"><table class="t"><thead><tr><th>When</th><th>Who</th><th>What</th><th style="min-width:190px">On</th><th class="hide-s">Hash</th></tr></thead><tbody>' + S.log.concat(O.audit).slice(0, 120).map(function (a) {
        return '<tr><td class="nw">' + esc(a.at) + "</td><td>" + esc(D.people[a.actor] ? first(a.actor) : a.actor === "scheduler" || a.actor === "system" ? "System" : a.actor) + "</td><td>" + esc(a.action.replace(/[._]/g, " ")) + (a.detail ? '<br><span class="small mute">' + esc(a.detail) + "</span>" : "") + '</td><td class="mono" style="overflow-wrap:anywhere">' + esc(a.target) + '</td><td class="mono mute hide-s">' + esc(a.hash || "This session") + "</td></tr>";
      }).join("") + "</tbody></table></div>";
    }
    if (which === "rules") return h + '<table class="t"><thead><tr><th style="width:80px">Severity</th><th>Rule</th><th>Why it matters</th></tr></thead><tbody>' + ["high", "medium", "low"].map(function (s) { return Object.keys(D.rules).filter(function (k) { return D.rules[k].severity === s; }).map(function (k) { return "<tr><td>" + sev(s) + "</td><td><b>" + esc(D.rules[k].title) + "</b></td><td>" + esc(D.rules[k].why) + "</td></tr>"; }).join(""); }).join("") + "</tbody></table>";
    var E = D.evals;
    function res(ok) { return ok ? '<span class="good">Pass</span>' : '<span class="fail">Fail</span>'; }
    function tbl(title, rows) { return "<section><h2>" + title + '</h2><table class="t"><tbody>' + rows.map(function (r) { return "<tr><td>" + r[0] + '</td><td class="num">' + res(r[1]) + "</td></tr>"; }).join("") + "</tbody></table></section>"; }
    return h + '<div class="cols">' + tbl("Measuring", E.signal.map(function (x) { return [esc(x.case), x.ok]; })) + tbl("Reading answers", E.answers.map(function (x) { return [esc(x.case), x.ok]; })) + tbl("Planted faults", E.recall.map(function (x) { return [esc(D.rules[x.rule].title) + " " + pageLink(x.path), x.found]; })) +
      '<div class="stack2">' + tbl("Clean pages", E.control.map(function (x) { return [pageLink(x.path), !x.findings.length]; })) + tbl("Bad drafts", E.drafts.map(function (x) { return [esc(x.case), x.ok]; })) + tbl("Guards", E.guards.map(function (x) { return [esc(x.guard), x.held]; })) + "</div></div>";
  }

  /* ---------- routing ---------- */
  var OLD = {causes: "issues", monitor: "crawls", admin: "jobs"};
  function route() {
    var h = location.hash.slice(1) || "answers", i = h.indexOf("/"), v = i < 0 ? h : h.slice(0, i), arg = i < 0 ? "" : h.slice(i + 1);
    if (OLD[v]) { v = OLD[v]; history.replaceState(null, "", "#" + v); }
    if (v === "page") return {nav: "site", html: function () { return vSite("/" + arg); }};
    var R = {answers: ["answers", vAnswers], sources: ["answers", vSources], facts: ["facts", vFacts], site: ["site", vSite], issues: ["site", vIssues], files: ["site", vFiles], crawls: ["site", vCrawls], fixes: ["fixes", vFixes], experiments: ["experiments", vExperiments]};
    if (R[v]) return {nav: R[v][0], html: function () { return R[v][1](arg); }};
    if (SET_TABS.some(function (t) { return t[0] === v; })) return {nav: "settings", html: function () { return vSettings(v); }};
    return {nav: "", html: function () { return head("Not found") + '<p class="empty">No such page. <a href="#answers">Answers</a></p>'; }};
  }
  function render() {
    var a = document.activeElement, f = a && a.getAttribute && a.getAttribute("data-f"), inRail = rail.contains(a) ? a.getAttribute("data-do") || a.getAttribute("data-on") : null, r = route(), ru = view.querySelector(".ruler"), x = ru ? ru.scrollLeft : 1e6;
    try { view.innerHTML = r.html(); } catch (e) { console.error(e); view.innerHTML = head("Something went wrong") + "<p>The saved demo state could not be read.</p><p style=\"margin-top:12px\">" + btn("Reset the demo", "reset") + "</p>"; }
    drawRail(r.nav);
    ru = view.querySelector(".ruler");
    if (ru) ru.scrollLeft = x;
    var back = f ? Array.prototype.filter.call(view.querySelectorAll("[data-f]"), function (n) { return n.getAttribute("data-f") === f; })[0] : inRail ? rail.querySelector('[data-do="' + inRail + '"],[data-on="' + inRail + '"]') : null;
    if (back) back.focus({preventScroll: true});
  }
  function narrow() { return window.innerWidth <= 1180; }
  function go(to) { if (location.hash === "#" + to) render(); else location.hash = to; }
  var shown = "";
  window.addEventListener("hashchange", function () {
    var top = location.hash.split("/")[0], same = top === shown;
    shown = top;
    render();
    if (!same) { window.scrollTo(0, 0); if (document.activeElement === document.body) view.focus({preventScroll: true}); }
    var p = view.querySelector(".split.show>.panel");
    if (p && narrow()) { p.scrollTop = 0; p.focus({preventScroll: true}); }
    else if (top === "#page" && window.innerWidth <= 760) window.scrollTo(0, 0);
  });
  window.addEventListener("resize", function () { clearTimeout(render.t); render.t = setTimeout(function () { if (location.hash.indexOf("#experiments") === 0) render(); }, 150); });

  /* ---------- actions ---------- */
  function csv() {
    var w = range().to;
    function cell(v) { v = String(v); if (/^\s*[=+\-@]/.test(v) || /^[\t\r\n]/.test(v)) v = "'" + v; return '"' + v.replace(/"/g, '""') + '"'; }
    var rows = [["question", "assistant", "runs", "cited", "wrong", "named", "not mentioned", "most frequent answer", "sources"]];
    CELLS.forEach(function (c) { var d = W.read(c, w), a = d.answers[0]; rows.push([Q[G.q[c]].text, eng(G.e[c]), d.n, d.cited, d.wrong, d.mentioned, d.absent, a.entry.text, a.entry.citations.join(" ")]); });
    var link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([rows.map(function (r) { return r.map(cell).join(","); }).join("\r\n") + "\r\n"], {type: "text/csv"}));
    link.download = "answers-" + w.iso + ".csv";
    link.click();
    setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
  }
  function reread(f) {
    var lag = {};
    CELLS.forEach(function (c) { if (G.relevant(c, f.clears).length) lag[D.panel.lag[G.e[c]]] = 1; });
    var days = Object.keys(lag).map(Number).sort(function (a, b) { return a - b; });
    return days.length ? " Assistants re-read in " + (days.length > 1 ? days[0] + " to " + days[days.length - 1] : days[0]) + " days." : "";
  }
  var DO = {
    go: function (a) { go(a); },
    cell: function (c) { go("answers/" + c.replace("|", "/")); },
    undo: function () { if (W.back()) { render(); toast("Undone."); } },
    reset: function () { W.reset(); render(); toast("Demo data reset."); },
    csv: csv,
    week: function (iso) {
      var r = range(), i = W.index(iso), S = W.S();
      if (i === r.b || i === r.a) { if (i === r.b && i > 1) { S.until = W.weeks()[i - 1].iso; if (r.a >= i - 1) S.since = W.weeks()[i - 2].iso; } }
      else if (i < r.b) S.since = iso; else S.until = iso;
      render();
    },
    next: function () { var r; W.change(function () { r = W.next(); }); render(); toast(W.label(r.iso, true) + (r.events.length ? ": " + r.events.join(", ") + "." : ": site crawled, assistants asked."), true); },
    approve: function (id) { act("Approved.", function () { W.approve(id); }); },
    approvemany: function (ids) { ids = ids.split(","); act(plural(ids.length, "fix", "fixes") + " approved.", function () { ids.forEach(W.approve); }); },
    ship: function (id) { act("Shipped." + reread(W.FX[id]), function () { W.ship(id); }); },
    shipmany: function (ids) { ids = ids.split(","); act(plural(ids.length, "fix", "fixes") + " shipped.", function () { ids.forEach(W.ship); }); },
    reopen: function (id) { act("Reopened. It needs approval again.", function () { W.S().fix[id].rejected = null; W.S().fix[id].approved_by = {}; W.note("reopened", id); }); },
    correct: function (url) { act("Correction sent.", function () { var S = W.S(), v = {}; Object.keys(S.facts).forEach(function (k) { v[k] = S.facts[k]; }); S.corr[url] = {status: "sent", at: W.label(W.isoOf(S.now)), by: S.as, values: v}; W.note("correction sent", bare(url)); }); },
    confirm: function (id) { act(REG[id].label + " is now " + show(id, W.S().proposed[id].value) + ".", function () { var S = W.S(); W.note("fact changed", id, show(id, S.facts[id]) + " to " + show(id, S.proposed[id].value)); S.facts[id] = S.proposed[id].value; delete S.proposed[id]; }); },
    withdraw: function (id) { act("Withdrawn.", function () { delete W.S().proposed[id]; W.note("fact withdrawn", id); }); },
    start: function (id) { var x; W.change(function () { x = W.start([id]); }); go("experiments/" + x.id); toast("Shipped. " + x.id + " decides " + W.label(W.isoOf(x.decide)) + ".", true); },
    stop: function (id) { act(id + " stopped.", function () { var S = W.S(); S.exps.filter(function (x) { return x.id === id; })[0].ended = W.tick(); W.note("stopped", id); }); }
  };
  document.addEventListener("click", function (e) {
    var t = e.target.closest("[data-do]");
    if (!t) { var s = e.target.closest("button[aria-disabled=true]"); if (s) { e.preventDefault(); toast(s.title + "."); } return; }
    if (t.getAttribute("aria-disabled") === "true") return toast(t.title.replace(/\.?$/, "."));
    var d = t.getAttribute("data-do"), i = d.indexOf(":");
    DO[i < 0 ? d : d.slice(0, i)](i < 0 ? "" : d.slice(i + 1));
  });
  var ON = {
    as: function (v) { W.S().as = v; W.change(function () {}); W.S().as = v; render(); },
    real: function (v, el) { UI.real = el.checked; render(); }, sev: function (v) { UI.sev = v; render(); }, kind: function (v) { UI.kind = v; render(); },
    expfix: function (v) { go("experiments/new/" + v); },
    assign: function (v, el, id) { act(v ? "Assigned to " + v + "." : "Unassigned.", function () { W.S().fix[id].assignee = v || null; W.note(v ? "assigned" : "unassigned", id, v); }); }
  };
  document.addEventListener("change", function (e) {
    var on = e.target.getAttribute("data-on");
    if (on) { on = on.split(":"); ON[on[0]](e.target.value, e.target, on[1]); }
    if (e.target.id === "hours") { W.change(function () {}); }
  });
  document.addEventListener("input", function (e) {
    if (e.target.id !== "hours") return;
    W.S().hours = +e.target.value;
    var o = planOut();
    document.getElementById("hoursnow").textContent = e.target.value;
    document.getElementById("plansum").innerHTML = o.sum; document.getElementById("plango").innerHTML = o.go; document.getElementById("plantrack").innerHTML = o.track;
  });
  document.addEventListener("submit", function (e) {
    e.preventDefault();
    var d = (e.target.getAttribute("data-form") || "").split(":"), S = W.S();
    if (d[0] === "propose") {
      if (!may("fact")) return toast("Only the SEO lead and the client change facts.");
      var f = REG[d[1]], raw = document.getElementById("newval").value, v = f.type === "choice" ? raw : Number(raw), max = {money: 100000, days: 365, year: 2100}[f.type];
      if (f.type !== "choice" && (raw === "" || v % 1 || v < (f.type === "year" ? 1900 : 1) || v > max)) return toast("Enter a whole number" + (f.type === "year" ? " from 1900 to 2100." : " from 1 to " + num(max) + "."));
      if (v === S.facts[d[1]]) return toast("That is the current value.");
      act("Proposed. Someone else confirms it.", function () { W.S().proposed[d[1]] = {value: v, by: S.as}; W.note("fact proposed", d[1], show(d[1], v)); });
    } else if (d[0] === "reject") {
      var why = document.getElementById("reason").value.trim();
      if (why.split(/\s+/).length < 3) return toast("Say why in a few words.");
      act("Rejected.", function () { W.S().fix[d[1]].rejected = {by: S.as, reason: why}; W.note("rejected", d[1], why); });
    } else if (d[0] === "settings") {
      if (!may("settings")) return;
      var runs = +document.getElementById("runs").value, asks = {}, ok = runs % 1 === 0 && runs >= 5 && runs <= 50;
      Array.prototype.forEach.call(view.querySelectorAll("[data-ask]"), function (i) { var n = i.value === "" ? NaN : +i.value; asks[i.getAttribute("data-ask")] = n; if (!(n >= 0 && n <= 1000000 && n % 1 === 0)) ok = false; });
      if (!ok) return toast("Runs go from 5 to 50, and demand from 0 to 1,000,000.");
      act("Saved.", function () { W.S().runs = runs; W.S().asks = asks; W.note("settings changed", "sampling"); });
    }
  });
  document.addEventListener("keydown", function (e) {
    var t = e.target;
    if (e.key === "Escape" && narrow() && view.querySelector(".split.show")) return go(location.hash.slice(1).split("/")[0]);
    var c = t.getAttribute && t.classList.contains("cell") && t.getAttribute("data-f"), mv = {ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1]}[e.key];
    if (!c || !mv) return;
    e.preventDefault();
    var qi = D.questions.map(function (q) { return q.id; }).indexOf(G.q[c]) + mv[0], ei = ENG.indexOf(G.e[c]) + mv[1];
    if (qi < 0 || ei < 0 || qi >= D.questions.length || ei >= ENG.length) return;
    var next = D.questions[qi].id + "|" + ENG[ei];
    if (narrow()) return view.querySelector('[data-f="' + next + '"]').focus();
    history.replaceState(null, "", link(next));
    render();
    view.querySelector('[data-f="' + next + '"]').focus();
  });

  // ?as=dana opens as another person; ?approve=all and ?ship=all start from there. None of it is saved.
  var qs = new URLSearchParams(location.search);
  if (qs.get("as") || qs.get("approve") || qs.get("ship")) {
    W.reset(true);
    if (qs.get("approve") || qs.get("ship")) ["maya", "owen"].forEach(function (p) { W.S().as = p; D.fixes.filter(canApprove).forEach(function (f) { W.approve(f.id); }); });
    if (qs.get("ship")) D.fixes.filter(function (f) { return stateOf(f).k === "ready"; }).forEach(function (f) { W.ship(f.id); });
    W.S().as = D.people[qs.get("as")] ? qs.get("as") : "maya";
  }
  shown = (location.hash || "#answers").split("/")[0];
  render();
})();
