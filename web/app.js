/* Sightline demo. Every finding, answer judgement, fix and proof comes from Python (window.SIGHT);
   this file only keeps the approval state and recalculates the projection with web/score.js. */
(function () {
  var D = window.SIGHT, $ = function (s, el) { return (el || document).querySelector(s); };
  var ENG = Object.keys(D.engines), FX = {}, S = {view: "answers", sel: "q2|google_aio", page: "/pricing", as: "maya", st: {}, log: [], filter: "all", sev: "all"};
  D.fixes.forEach(function (f) { FX[f.id] = f; S.st[f.id] = {approved: {}, shipped: false, rejected: null, assignee: null}; });
  var STATUS = {cited: "Cited, correct", wrong: "Wrong or stale", mentioned: "Named, not linked", absent: "Not mentioned"};
  var ROLE = {seo: "SEO lead", web: "Web lead"};

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]; }); }
  function key(r, p) { return r + "|" + p; }
  function toast(t) { var el = $("#toast"); el.textContent = t; el.classList.add("show"); clearTimeout(toast.t); toast.t = setTimeout(function () { el.classList.remove("show"); }, 2600); }
  function me() { return D.people[S.as]; }
  function resolved() {
    var out = {};
    D.fixes.forEach(function (f) { if (S.st[f.id].shipped) f.resolves.forEach(function (k) { out[key(k[0], k[1])] = f.id; }); });
    return out;
  }
  function remaining() { var r = resolved(); return D.findings.filter(function (f) { return !r[key(f.rule, f.path)]; }); }
  function expected(c) {
    if (c.status === "cited" || !c.causes.length) return false;
    var r = resolved();
    return c.causes.every(function (k) { return k.rule !== "missing_page" && r[key(k.rule, k.path)]; });
  }
  function fixesFor(rule, path) {
    return D.fixes.filter(function (f) {
      return f.resolves.some(function (k) { return k[0] === rule && k[1] === path; }) || (f.ticket && (f.target === path));
    });
  }
  function ready(f) { var s = S.st[f.id]; return !f.ticket && !s.rejected && !s.shipped && f.approvals.every(function (r) { return s.approved[r]; }); }
  function sevPill(s) { return '<span class="sev ' + s + '">' + s + "</span>"; }
  function fixLink(f) { var s = S.st[f.id]; return '<a href="#fixes/' + f.id + '" class="mono">' + f.id + "</a>" + (s.shipped ? ' <span class="ok">shipped</span>' : f.ticket ? ' <span class="muted">ticket</span>' : ""); }

  /* ---------- top bar ---------- */
  function top() {
    var h = healthScore(remaining()), exp = D.cells.filter(expected).length, open = D.fixes.filter(function (f) { return !S.st[f.id].shipped && !S.st[f.id].rejected; }).length;
    $("#scoreline").innerHTML =
      '<div class="sc"><b>' + h + '</b><span>site health out of 100</span>' + (h !== D.health ? "<em>was " + D.health + "</em>" : "") + "</div>" +
      '<div class="sc"><b>' + D.visibility + '%</b><span>of AI answers cite the site correctly</span>' + (exp ? "<em>+" + exp + " expected</em>" : "") + "</div>" +
      '<div class="sc"><b>' + open + '</b><span>fixes and tickets open</span></div>';
    $("#who").innerHTML = Object.keys(D.people).map(function (k) {
      var p = D.people[k]; return '<button data-as="' + k + '" class="' + (S.as === k ? "on" : "") + '" title="' + esc(p.title) + '">' + esc(p.name.split(" ")[0]) + " · " + esc(p.title.split(",")[0]) + "</button>";
    }).join("");
  }

  /* ---------- AI answers ---------- */
  function answerText(c) {
    var t = esc(c.text);
    t = t.replace(new RegExp("\\b(" + D.brand + ")\\b", "g"), '<span class="hl">$1</span>');
    c.wrong.forEach(function (w) {
      var rx = w.fact === "soc2" ? new RegExp("SOC 2 " + w.said, "g") : new RegExp("\\$" + w.said + "\\s*/\\s*month", "g");
      t = t.replace(rx, function (m) { return '<span class="bad" title="The site says ' + esc(w.fact === "soc2" ? "SOC 2 " + w.site : "$" + w.site + "/month") + '">' + m + "</span>"; });
    });
    return t;
  }
  function vAnswers() {
    var parts = S.sel.split("|"), cell = D.cells.find(function (c) { return c.q === parts[0] && c.engine === parts[1]; }) || D.cells[0];
    var rows = D.questions.map(function (q) {
      return '<tr><td class="q"><span>' + esc(q.intent) + "</span><b>" + esc(q.text) + "</b></td>" + ENG.map(function (e) {
        var c = D.cells.find(function (x) { return x.q === q.id && x.engine === e; });
        var sub = c.ours.length ? c.ours[0] : c.competitors.length ? c.competitors.join(", ") : c.citations.length ? "other sources" : "no sources";
        return '<td><button class="cell ' + c.status + (c === cell ? " sel" : "") + '" data-cell="' + q.id + "|" + e + '" aria-label="' + esc(D.engines[e].name + ": " + STATUS[c.status]) + '">' +
          "<b>" + STATUS[c.status] + "</b><small>" + esc(sub) + "</small>" + (expected(c) ? '<span class="exp" title="Every cause is fixed">FIXED</span>' : "") + "</button></td>";
      }).join("") + "</tr>";
    }).join("");
    var bars = ENG.map(function (e) {
      var cs = D.cells.filter(function (c) { return c.engine === e; }), n = cs.length;
      var seg = ["cited", "wrong", "mentioned", "absent"].map(function (s) {
        var k = cs.filter(function (c) { return c.status === s; }).length;
        return k ? '<s style="width:' + (100 * k / n) + "%;background:var(--" + {cited: "cite", wrong: "wrong", mentioned: "ment", absent: "line"}[s] + ')" title="' + k + " " + STATUS[s] + '"></s>' : "";
      }).join("");
      var cited = cs.filter(function (c) { return c.status === "cited"; }).length;
      return '<div class="bar"><span>' + esc(D.engines[e].name) + "</span><div>" + seg + '</div><b class="mono">' + cited + "/" + n + "</b></div>";
    }).join("");
    var comp = {};
    D.cells.forEach(function (c) { c.competitors.forEach(function (n) { comp[n] = (comp[n] || 0) + 1; }); });
    var ours = D.cells.filter(function (c) { return c.ours.length; }).length;
    $("#view").innerHTML =
      "<h1>What AI assistants say about " + esc(D.brand) + "</h1>" +
      '<p class="lede">Eight questions buyers ask, put to four assistants. Code reads each answer: is the brand named, is a page of the site cited, are the prices and facts right? Where it isn\'t, the reasons come from the crawl, and each reason links to the fix.</p>' +
      '<div class="ans"><div><div class="card pad"><table class="matrix"><thead><tr><th>Question</th>' + ENG.map(function (e) { return "<th>" + esc(D.engines[e].name) + "</th>"; }).join("") + "</tr></thead><tbody>" + rows + "</tbody></table>" +
      '<div class="legend"><span><i style="background:var(--hi2)"></i>Cited, correct</span><span><i style="background:#fff1eb"></i>Wrong or stale</span><span><i></i>Named, not linked</span><span><i></i>Not mentioned</span><span><b style="color:var(--expect)" class="mono">FIXED</b> every cause shipped; re-ask after the next crawl</span><span><kbd>←</kbd><kbd>→</kbd><kbd>↑</kbd><kbd>↓</kbd> move</span></div></div>' +
      '<div class="grid2" style="margin-top:16px"><div class="card pad"><h3>Answers per assistant</h3><div class="bars">' + bars + "</div></div>" +
      '<div class="card pad"><h3>Who gets cited instead</h3><div class="bars">' +
      '<div class="bar"><span>' + esc(D.brand) + '</span><div><s style="width:' + (100 * ours / D.cells.length) + '%;background:var(--cite)"></s></div><b class="mono">' + ours + "</b></div>" +
      Object.keys(comp).map(function (n) { return '<div class="bar"><span>' + esc(n) + '</span><div><s style="width:' + (100 * comp[n] / D.cells.length) + '%;background:var(--ink2)"></s></div><b class="mono">' + comp[n] + "</b></div>"; }).join("") +
      '</div><p class="muted" style="font-size:12px;margin:8px 0 0">Answers that cite at least one page, out of ' + D.cells.length + ".</p></div></div></div>" +
      '<aside class="drawer card pad">' + drawer(cell) + "</aside></div>";
  }
  function drawer(c) {
    var q = D.questions.find(function (x) { return x.id === c.q; }), e = D.engines[c.engine], botOk = D.robots.bots[e.bot];
    var cites = c.citations.length ? '<ul class="cites">' + c.citations.map(function (u) {
      var ours = u.indexOf(D.domain) >= 0, p = ours ? (u.slice(D.origin.length) || "/") : null, pg = p && D.pages[p];
      var note = ours ? (pg ? (pg.chain && pg.chain.length ? "redirects" : pg.status === 200 ? "200" : pg.status) : "not crawled") : "competitor";
      return '<li class="' + (ours ? "ours" : "") + '"><span>' + (ours ? '<a href="#page' + esc(p) + '">' + esc(u.replace("https://", "")) + "</a>" : esc(u.replace("https://", ""))) + "</span><span>" + esc(note) + "</span></li>";
    }).join("") + "</ul>" : '<p class="muted">No sources cited.</p>';
    var causes = c.causes.length ? c.causes.map(function (k) {
      var fs = k.rule === "missing_page" ? D.fixes.filter(function (f) { return f.target === k.path; }) : fixesFor(k.rule, k.path);
      var rule = D.rules[k.rule] || {title: "No page for this question", severity: "high"};
      return '<div class="cause">' + sevPill(rule.severity) + "<div><b>" + esc(rule.title) + '</b><div class="mono" style="font-size:12px;color:var(--ink2)">' + esc(k.text) + "</div>" +
        (fs.length ? '<div style="margin-top:3px;font-size:12.5px">Fixed by ' + fs.map(fixLink).join(", ") + "</div>" : "") + "</div></div>";
    }).join("") : '<p class="muted" style="margin:0">Nothing to fix: the answer cites a correct page.</p>';
    return '<div class="eng"><h2>' + esc(e.name) + '</h2><span class="pill">reads with <b class="mono">' + esc(e.bot) + "</b> " + (botOk ? '<span class="yes">allowed</span>' : '<span class="no">blocked</span>') + "</span></div>" +
      '<div class="muted" style="font-size:12.5px;margin-bottom:6px">“' + esc(q.text) + "”</div>" +
      '<div class="bubble">' + answerText(c) + "</div>" + cites +
      (c.wrong.length ? '<p style="font-size:13px;margin:10px 0 0"><b class="fail">Wrong facts:</b> ' + c.wrong.map(function (w) {
        return esc(w.fact === "soc2" ? "SOC 2 " + w.said + " (site: " + w.site + ")" : w.fact.replace("price_", "").replace(/^./, function (m) { return m.toUpperCase(); }) + " $" + w.said + " (site: $" + w.site + ")");
      }).join(", ") + "</p>" : "") +
      '<h3 style="margin-top:16px">Why · from the crawl</h3>' + causes +
      (expected(c) ? '<p style="margin:12px 0 0;color:var(--expect);font-size:13px"><b>Every cause is shipped.</b> Assistants refresh on their own schedule: re-ask this question after the next crawl, usually within 2–4 weeks.</p>' : "");
  }

  /* ---------- site x-ray ---------- */
  function cls(p) { return p.chain && p.chain.length ? "redirect" : p.status !== 200 ? "error" : (p.robots || "").indexOf("noindex") >= 0 ? "noindex" : ""; }
  function vSite() {
    var rem = remaining(), counts = {};
    rem.forEach(function (f) { counts[f.path] = (counts[f.path] || 0) + 1; });
    var groups = [["Pages", function (p) { return !/^\/(features|integrations|blog|templates)/.test(p); }], ["Features", function (p) { return /^\/features/.test(p); }],
      ["Integrations", function (p) { return /^\/integrations/.test(p); }], ["Blog and templates", function (p) { return /^\/(blog|templates)/.test(p); }]];
    var paths = Object.keys(D.pages).sort();
    var tree = groups.map(function (g) {
      return '<div class="grp">' + g[0] + "</div>" + paths.filter(g[1]).map(function (p) {
        var pg = D.pages[p];
        return '<a href="#page' + esc(p) + '" class="' + (S.page === p ? "on" : "") + '"><span class="dot ' + cls(pg) + '"></span><span>' + esc(p) + "</span><span class=\"n\">" + (counts[p] || "") + "</span></a>";
      }).join("");
    }).join("") + '<div class="grp">Site files</div>' + ["/robots.txt", "/llms.txt"].map(function (p) {
      return '<a href="#files"><span class="dot ' + (counts[p] ? "error" : "") + '"></span><span>' + p + '</span><span class="n">' + (counts[p] || "") + "</span></a>";
    }).join("");
    $("#view").innerHTML = "<h1>Site x-ray</h1><p class=\"lede\">Every URL the crawler reached from the home page and the sitemap, and exactly what a search engine or an AI crawler reads from it. Red numbers are open findings.</p>" +
      '<div class="xray"><nav class="tree card" aria-label="Pages">' + tree + '</nav><section id="insp">' + inspector(S.page) + "</section></div>";
  }
  function inspector(path) {
    var p = D.pages[path];
    if (!p) return '<div class="empty">Pick a page on the left.</div>';
    var fs = remaining().filter(function (f) { return f.path === path; });
    var head = '<div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:12px"><h2 class="mono">' + esc(path) + '</h2><span class="pill">' + (p.chain && p.chain.length ? "redirects" : "HTTP " + p.status) + "</span>" +
      (p.in_sitemap ? '<span class="pill">in sitemap</span>' : "") + '<span class="pill">' + (p.inlinks || []).length + " internal links in</span>" + (p.depth != null ? '<span class="pill">depth ' + p.depth + "</span>" : '<span class="pill">found only in sitemap</span>') + "</div>";
    var findings = '<div class="card pad" style="margin-bottom:14px"><h3>Open findings on this URL</h3>' + (fs.length ? fs.map(function (f) {
      var r = D.rules[f.rule];
      return '<div class="finding">' + sevPill(f.severity) + "<div><b>" + esc(r.title) + "</b><p>" + esc(f.evidence) + "</p></div><div>" + fixesFor(f.rule, f.path).map(fixLink).join("<br>") + "</div></div>";
    }).join("") : '<p class="muted" style="margin:0">None. ' + (D.findings.some(function (f) { return f.path === path; }) ? "Everything found here is fixed." : "This page is clean.") + "</p>") + "</div>";
    if (p.chain && p.chain.length) {
      return head + findings + '<div class="card pad"><h3>Redirect hops</h3><pre class="code">' + p.chain.map(function (h) { return esc(h.from + "  →  " + h.to + "   (" + h.status + (h.status === 302 ? ", temporary" : "") + ")"); }).join("\n") +
        "</pre><p class=\"muted\" style=\"margin:8px 0 0\">Linked from: " + esc((p.inlinks || []).join(", ") || "nowhere") + "</p></div>";
    }
    if (p.status !== 200) return head + findings + '<div class="card pad"><h3>Linked from</h3><p class="mono" style="font-size:12.5px;margin:0">' + esc((p.inlinks || []).join("  ·  ")) + "</p></div>";
    var t = p.title || "(no title)", d = p.desc || p.lead || "";
    var serp = '<div class="serp"><div class="u">' + esc(D.domain + (path === "/" ? "" : path.replace(/\//g, " › ").replace(/^ › /, " › "))) + '</div><div class="t">' + esc(t.length > 60 ? t.slice(0, 59) + "…" : t) +
      '</div><div class="d">' + (p.desc ? "" : '<span class="bad" style="text-decoration:none" title="No meta description: this is page text picked by the engine">No description, engine picks:</span> ') + esc(d.length > 158 ? d.slice(0, 157) + "…" : d) + "</div></div>";
    var noidx = (p.robots || "").indexOf("noindex") >= 0, canonOther = p.canonical && p.canonical !== D.origin + path;
    var bots = '<table class="bots"><thead><tr><th>Crawler</th><th>robots.txt</th><th>Can index</th><th>Reads</th></tr></thead><tbody>' + D.bots.map(function (b) {
      var ok = D.robots.bots[b], js = p.words < 50 && (p.scripts || []).length;
      return "<tr><td class=\"mono\">" + b + "</td><td>" + (ok ? '<span class="yes">allowed</span>' : '<span class="no">blocked</span>') + "</td><td>" +
        (!ok ? "—" : noidx ? '<span class="no">noindex</span>' : canonOther ? '<span class="no">canonical elsewhere</span>' : '<span class="yes">yes</span>') + "</td><td>" +
        (!ok ? "nothing" : js ? '<span class="no">' + p.words + " words (needs JavaScript)</span>" : p.words + " words") + "</td></tr>";
    }).join("") + "</tbody></table>";
    var kv = '<dl class="kv"><dt>Title</dt><dd>' + esc(p.title || "—") + " <span class=\"muted\">(" + (p.title || "").length + ')</span></dd><dt>Description</dt><dd>' + esc(p.desc || "—") +
      (p.desc ? ' <span class="muted">(' + p.desc.length + ")</span>" : "") + "</dd><dt>Meta robots</dt><dd>" + esc(p.robots || "—") + "</dd><dt>Canonical</dt><dd>" + esc(p.canonical || "—") +
      "</dd><dt>H1</dt><dd>" + (p.h1 || []).map(esc).join("<br>") + (p.h1 && p.h1.length ? "" : "—") + "</dd><dt>hreflang</dt><dd>" + ((p.hreflang || []).map(function (h) { return esc(h[0] + " → " + h[1].replace(D.origin, "")); }).join("<br>") || "—") +
      "</dd><dt>Weight</dt><dd>" + ((p.page_bytes || 0) / 1e6).toFixed(2) + " MB</dd></dl>";
    var imgs = (p.imgs || []).length ? '<table class="t"><thead><tr><th>Image</th><th>Size</th><th>Loading</th><th>Width × height</th><th>Alt</th></tr></thead><tbody>' + p.imgs.map(function (i, n) {
      return '<tr><td class="mono">' + esc(i.src) + (n === 0 ? ' <span class="pill">first</span>' : "") + "</td><td class=\"mono\">" + (i.bytes / 1e6).toFixed(2) + " MB</td><td>" + (i.loading === "lazy" && n === 0 ? '<span class="no">lazy</span>' : esc(i.loading || "eager")) +
        "</td><td>" + (i.width ? i.width + " × " + i.height : '<span class="no">missing</span>') + "</td><td>" + (i.alt ? esc(i.alt) : '<span class="no">empty</span>') + "</td></tr>";
    }).join("") + "</tbody></table>" : '<p class="muted" style="margin:0">No images.</p>';
    var ld = (p.jsonld || []).length ? p.jsonld.map(function (j) {
      return (j.problems.length ? '<p class="fail" style="margin:0 0 6px;font-size:12.5px">' + esc(j.problems.join("; ")) + "</p>" : '<p class="ok" style="margin:0 0 6px;font-size:12.5px">Valid</p>') + '<pre class="code">' + esc(j.raw) + "</pre>";
    }).join("<br>") : '<p class="muted" style="margin:0">None.</p>';
    return head + findings + '<div class="grid2" style="margin-bottom:14px"><div class="card pad"><h3>In a search result</h3>' + serp + '</div><div class="card pad"><h3>Who can read it</h3>' + bots + "</div></div>" +
      '<div class="grid2"><div class="card pad"><h3>What the HTML says</h3>' + kv + '</div><div class="card pad"><h3>Structured data</h3>' + ld + "</div></div>" +
      '<div class="card pad" style="margin-top:14px"><h3>Images</h3>' + imgs + "</div>";
  }

  /* ---------- root causes ---------- */
  function vCauses() {
    var r = resolved();
    var list = D.causes.filter(function (g) { return S.sev === "all" || g.severity === S.sev; });
    var done = function (g) { return g.paths.every(function (p) { return r[key(g.rule, p)]; }); };
    $("#view").innerHTML = "<h1>Root causes</h1><p class=\"lede\">Findings grouped by rule and template, so one fault in the blog theme is one item, not one per page. Weight is what each cause costs the health score.</p>" +
      '<div class="filters">' + ["all", "high", "medium", "low"].map(function (s) { return '<button data-sev="' + s + '" class="' + (S.sev === s ? "on" : "") + '">' + (s === "all" ? "All " + D.causes.length : s + " " + D.causes.filter(function (g) { return g.severity === s; }).length) + "</button>"; }).join("") + "</div>" +
      '<div class="causes">' + list.map(function (g) {
        var fs = {};
        g.paths.forEach(function (p) { fixesFor(g.rule, p).forEach(function (f) { fs[f.id] = f; }); });
        return '<div class="cz card' + (done(g) ? " done" : "") + '"><div class="w">' + g.weight + "<small>weight</small></div><div>" +
          '<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">' + sevPill(g.severity) + "<h2>" + esc(g.title) + '</h2><span class="pill mono">' + esc(g.template) + "</span></div>" +
          '<div class="muted" style="font-size:13px;margin-top:3px">' + esc(g.why) + "</div><ul>" + g.paths.map(function (p, i) { return '<li><a href="#page' + esc(p) + '">' + esc(p) + "</a> · " + esc(g.evidence[i]) + "</li>"; }).join("") + "</ul></div>" +
          '<div class="fixby">' + (done(g) ? '<b class="ok">Fixed</b><br>' : "<b>Fix</b><br>") + Object.keys(fs).map(function (k) { return fixLink(fs[k]); }).join("<br>") + "</div></div>";
      }).join("") + "</div>";
  }

  /* ---------- change set ---------- */
  function sourceTag(f) {
    if (f.source === "claude") return '<span class="pill" style="background:var(--hi2)">Drafted by Claude, checked by code</span>';
    if (f.draft && f.draft.problems && f.draft.problems.length) return '<span class="pill">Built by code · Claude\'s draft held back</span>';
    return '<span class="pill">Built by code</span>';
  }
  function fixCard(f) {
    var s = S.st[f.id], role = me().role, cls = s.shipped ? " shipped" : s.rejected ? " rejected" : "";
    var keys = f.ticket ? '<span class="key' + (s.assignee ? " ok" : "") + '">' + (s.assignee ? "Assigned to " + esc(s.assignee) : "Ticket for the " + esc(f.owner === "web" ? "developer" : "writer")) + "</span>" :
      f.approvals.map(function (r) { return '<span class="key' + (s.approved[r] ? " ok" : "") + '">' + (s.approved[r] ? "✓ " : "") + ROLE[r] + (s.approved[r] ? " · " + esc(D.people[s.approved[r]].name.split(" ")[0]) : "") + "</span>"; }).join("");
    var btns = "";
    if (s.shipped) btns = '<span class="ok">Shipped</span>';
    else if (s.rejected) btns = '<span class="muted">Rejected by ' + esc(D.people[s.rejected.by].name) + ": " + esc(s.rejected.reason) + "</span>";
    else if (f.ticket) btns = role === "seo" ? '<select data-assign="' + f.id + '" aria-label="Assign"><option value="">Assign to…</option><option>Owen Park (web)</option><option>Rhea Malik (content)</option><option>Agency writer</option></select>' : "";
    else {
      if (f.approvals.indexOf(role) >= 0 && !s.approved[role]) btns += '<button class="btn small" data-approve="' + f.id + '">Approve as ' + ROLE[role] + "</button>";
      if (role === "seo" || role === "web") btns += '<button class="btn small' + (ready(f) ? "" : " ghost") + '" data-ship="' + f.id + '"' + (ready(f) ? "" : ' aria-disabled="true"') + ">Ship to WordPress</button>" +
        '<details style="display:inline-block"><summary class="btn small ghost" style="list-style:none">Reject…</summary><span style="display:inline-flex;gap:6px;margin-left:6px"><input data-reason="' + f.id + '" placeholder="Why, in a few words" style="border:1px solid var(--line);border-radius:6px;padding:4px 8px;font-size:12.5px;width:200px"><button class="btn small ghost" data-reject="' + f.id + '">Reject</button></span></details>';
      if (role === "client") btns = '<span class="muted">View only</span>';
    }
    var long = function (t) { return t && t.length > 600 ? t.slice(0, 600) + "\n…" : t; };
    var draft = "";
    if (f.draft && f.draft.text) {
      var bad = f.draft.problems.length;
      draft = '<div class="draftbox' + (bad ? "" : " ok") + '"><b>' + (bad ? (f.ticket ? "Claude's brief, with lines to verify" : "Claude's draft, held back") : "Claude's draft, passed the checks") + ":</b> " +
        (bad && !f.ticket ? "<s>" + esc(f.draft.text) + "</s>" : esc(f.draft.text)) + (bad ? "<ul style=\"margin:6px 0 0;padding-left:18px\">" + f.draft.problems.map(function (p) { return "<li>" + esc(p) + "</li>"; }).join("") + "</ul>" : "") + "</div>";
    }
    var res = f.resolves.length ? '<div style="font-size:12.5px"><b>Proved by re-crawl:</b> resolves ' + f.resolves.map(function (k) { return '<span class="pill mono">' + esc(k[0]) + " " + esc(k[1]) + "</span>"; }).join(" ") + (f.introduces.length ? ' <span class="fail">introduces ' + f.introduces.length + "</span>" : ' <span class="muted">· introduces nothing</span>') + "</div>" : "";
    var calls = f.payloads.length ? '<details><summary style="cursor:pointer;font-size:12.5px;font-weight:600">' + f.payloads.length + " WordPress call" + (f.payloads.length > 1 ? "s" : "") + '</summary><pre class="code" style="margin-top:6px">' + f.payloads.map(function (c) { return esc(c.method + " " + c.endpoint + "\n" + JSON.stringify(c.body, null, 1)); }).join("\n\n") + "</pre></details>" : "";
    return '<article class="fx card' + cls + '" id="fx-' + f.id + '"><header><span class="id">' + f.id + "</span><div><h2>" + esc(f.title) + '</h2><div class="mono muted" style="font-size:12px">' + esc(f.target) + '</div></div><div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end">' + sourceTag(f) + "</div></header>" +
      '<div class="body"><div class="diff"><div><h3>Now</h3><pre class="code"><span class="del">' + esc(long(f.before)) + '</span></pre></div><div><h3>' + (f.ticket ? "Done when" : "After") + '</h3><pre class="code"><span class="add">' + esc(long(f.after)) + "</span></pre></div></div>" +
      (f.note ? '<div style="font-size:13px;color:var(--ink2)">' + esc(f.note) + "</div>" : "") + draft + res + calls + "</div><footer>" + keys + '<span style="flex:1"></span>' + btns + "</footer></article>";
  }
  function vFixes(focus) {
    var role = me().role, tabs = {
      all: function () { return true; },
      mine: function (f) { return !f.ticket && !S.st[f.id].shipped && !S.st[f.id].rejected && f.approvals.indexOf(role) >= 0 && !S.st[f.id].approved[role]; },
      ready: function (f) { return ready(f); }, shipped: function (f) { return S.st[f.id].shipped; }, tickets: function (f) { return f.ticket; }};
    var names = {all: "All", mine: "Needs my approval", ready: "Ready to ship", shipped: "Shipped", tickets: "Tickets"};
    var list = D.fixes.filter(tabs[S.filter]);
    var rem = remaining(), h = healthScore(rem), exp = D.cells.filter(expected).length;
    var openPaths = {};
    rem.forEach(function (f) { openPaths[f.path] = 1; });
    $("#view").innerHTML = "<h1>Change set</h1><p class=\"lede\">Every fix was applied to a copy of the site and the copy was crawled again, so “resolves” is measured, not promised. The SEO lead approves each change; anything that can de-index the site also needs the web lead. Shipping sends the WordPress calls once.</p>" +
      '<div class="filters">' + Object.keys(tabs).map(function (k) { return '<button data-filter="' + k + '" class="' + (S.filter === k ? "on" : "") + '">' + names[k] + " " + D.fixes.filter(tabs[k]).length + "</button>"; }).join("") + "</div>" +
      '<div class="cs"><div>' + (list.length ? list.map(fixCard).join("") : '<div class="empty">' + (S.filter === "mine" ? "Nothing waits for you as " + esc(me().title) + "." : "Nothing here yet.") + "</div>") + "</div>" +
      '<aside class="proj"><div class="card pad"><h3>Projection</h3><div><span class="big">' + D.health + '</span><span class="arrow">→</span><span class="big" style="color:var(--cite)">' + h + "</span></div>" +
      '<p class="muted" style="margin:6px 0 10px;font-size:12.5px">Site health after what has shipped. With every fix: ' + D.after.health + ". The two tickets need a developer and a writer.</p>" +
      "<div style=\"font-size:13px\"><b>" + exp + "</b> AI answers have every cause fixed. <span class=\"muted\">Assistants re-read on their own schedule; re-ask after the next crawl.</span></div>" +
      (role !== "client" ? '<div style="display:flex;gap:6px;margin-top:12px;flex-wrap:wrap"><button class="btn small" data-bulk="approve">Approve all I can</button><button class="btn small ghost" data-bulk="ship">Ship all ready</button></div>' : "") +
      '</div><div class="card pad"><h3>Still open</h3><div class="mono" style="font-size:12px;line-height:1.7">' + (Object.keys(openPaths).sort().map(function (p) { return '<a href="#page' + esc(p) + '">' + esc(p) + "</a>"; }).join("<br>") || "Nothing.") + "</div></div>" +
      '<div class="card pad"><h3>Activity</h3><div class="log">' + (S.log.length ? S.log.slice().reverse().map(function (l) { return "<div>" + esc(l) + "</div>"; }).join("") : '<span class="muted">Nothing yet. Approve a fix to start.</span>') + "</div></div></aside></div>";
    if (focus) { var el = document.getElementById("fx-" + focus); if (el) { el.scrollIntoView({block: "start"}); el.style.outline = "2.5px solid var(--ink)"; } }
  }
  function approve(id, quiet) {
    var f = FX[id], s = S.st[id], p = me();
    if (f.ticket) return quiet || toast("A ticket is assigned, not approved.");
    if (f.approvals.indexOf(p.role) < 0) return quiet || toast(p.title + " can't approve this; it needs the " + f.approvals.map(function (r) { return ROLE[r]; }).join(" and ") + ".");
    if (s.approved[p.role]) return;
    s.approved[p.role] = S.as;
    S.log.push(p.name + " approved " + id);
    if (!quiet) toast(ready(f) ? "Approved. Ready to ship." : "Approved. Still needs the " + f.approvals.filter(function (r) { return !s.approved[r]; }).map(function (r) { return ROLE[r]; }).join(" and ") + ".");
  }
  function ship(id, quiet) {
    var f = FX[id], s = S.st[id], p = me();
    if (p.role === "client") return quiet || toast("The client can view but not ship.");
    if (s.shipped) return quiet || toast("Already shipped; nothing sent twice.");
    if (!ready(f)) return quiet || toast("Not approved yet: needs the " + f.approvals.filter(function (r) { return !s.approved[r]; }).map(function (r) { return ROLE[r]; }).join(" and ") + ".");
    s.shipped = true;
    f.payloads.forEach(function (c) { S.log.push(c.method + " " + c.endpoint + "  ← " + id); });
    S.log.push(p.name + " shipped " + id);
    if (!quiet) toast("Shipped " + id + ". Resolves " + f.resolves.length + " finding" + (f.resolves.length === 1 ? "" : "s") + ".");
  }

  /* ---------- files, rules, evals ---------- */
  function vFiles() {
    var rf = FX["F-robots"], lf = FX["F-llms"], sm = FX["F-sitemap"];
    var robotsNow = S.st["F-robots"].shipped ? rf.after : D.robots.text;
    $("#view").innerHTML = "<h1>Files</h1><p class=\"lede\">The files crawlers read before any page. Each change here ships only with both keys.</p>" +
      '<div class="grid2"><div class="card pad"><h3>robots.txt · ' + (S.st["F-robots"].shipped ? '<span class="ok">fixed</span>' : '<span class="fail">blocks AI search</span>') + '</h3><pre class="code">' + esc(robotsNow) + "</pre>" +
      '<table class="bots" style="margin-top:10px"><tbody>' + D.bots.map(function (b) { var ok = S.st["F-robots"].shipped || D.robots.bots[b]; return '<tr><td class="mono">' + b + "</td><td>" + (ok ? '<span class="yes">may crawl</span>' : '<span class="no">blocked</span>') + "</td></tr>"; }).join("") + "</tbody></table>" +
      '<p style="font-size:12.5px;margin:10px 0 0">' + esc(rf.note) + '</p></div><div class="card pad"><h3>llms.txt · ' + (S.st["F-llms"].shipped ? '<span class="ok">published</span>' : "generated, not published") + "</h3>" +
      '<pre class="code" style="max-height:420px">' + esc(D.after.llms_txt) + '</pre><p style="font-size:12.5px;margin:10px 0 0">' + esc(lf.note) + "</p></div></div>" +
      '<div class="card pad" style="margin-top:14px"><h3>sitemap.xml</h3><table class="t"><thead><tr><th>URL</th><th>Crawled as</th><th></th></tr></thead><tbody>' + D.sitemap.map(function (p) {
        var pg = D.pages[p], bad = pg && ((pg.chain && pg.chain.length) || pg.status !== 200 || (pg.robots || "").indexOf("noindex") >= 0);
        var what = !pg ? "not reached" : pg.chain && pg.chain.length ? "redirects to " + pg.final : (pg.robots || "").indexOf("noindex") >= 0 ? "noindex" : "HTTP " + pg.status;
        var fixed = bad && ((pg.chain && pg.chain.length && S.st["F-sitemap"].shipped) || ((pg.robots || "").indexOf("noindex") >= 0 && S.st["F-noindex"].shipped));
        return '<tr><td class="mono"><a href="#page' + esc(p) + '">' + esc(p) + "</a></td><td>" + esc(what) + "</td><td>" + (bad ? (fixed ? '<span class="ok">fixed</span>' : '<span class="fail">shouldn\'t be listed</span>') : "") + "</td></tr>";
      }).join("") + "</tbody></table></div>";
  }
  function vRules() {
    var by = {high: [], medium: [], low: []};
    Object.keys(D.rules).forEach(function (k) { by[D.rules[k].severity].push(k); });
    $("#view").innerHTML = "<h1>Rules</h1><p class=\"lede\">What the audit checks, decided by code from the crawl. The model never decides a finding.</p>" +
      '<div class="grid2"><div class="card pad"><h3>How the health score works</h3><p style="margin:0;font-size:13.5px">Each root cause costs 8 (high), 4 (medium) or 1 (low), plus a quarter of that for each extra page it hits. Health = 100 × 60 ÷ (60 + total cost). The page and Python compute it with the same formula, checked by a test.</p></div>' +
      '<div class="card pad"><h3>How an AI answer is judged</h3><p style="margin:0;font-size:13.5px"><b>Cited, correct</b>: links a page of the site, states no fact that contradicts it and doesn\'t cite a stale or redirecting page. <b>Wrong</b>: cites a stale page or states a wrong price or certification. <b>Named</b>: mentions the brand without a link. Causes come from the crawler blocks, the findings on the page the question should land on, and missing pages.</p></div></div>' +
      ["high", "medium", "low"].map(function (s) { return '<div class="card pad" style="margin-top:14px"><h3>' + s + '</h3><table class="t"><tbody>' + by[s].map(function (k) { return '<tr><td class="mono" style="width:190px">' + k + "</td><td><b>" + esc(D.rules[k].title) + "</b><br><span class=\"muted\">" + esc(D.rules[k].why) + "</span></td></tr>"; }).join("") + "</tbody></table></div>"; }).join("");
  }
  function vEvals() {
    var E = D.evals, found = E.recall.filter(function (r) { return r.found; }).length;
    var row = function (ok, a, b) { return "<tr><td>" + a + "</td><td>" + (b || "") + '</td><td class="' + (ok ? "ok" : "fail") + '">' + (ok ? "pass" : "fail") + "</td></tr>"; };
    $("#view").innerHTML = "<h1>Evals</h1><p class=\"lede\">Faults were planted in the synthetic site on purpose. The audit must find every one, flag nothing on the clean control pages, catch the wrong facts in AI answers and the bad drafts, and the workflow guardrails must hold. CI runs these on every push. Overall: <b class=\"" + (E.ok ? "ok" : "fail") + "\">" + (E.ok ? "pass" : "fail") + "</b></p>" +
      '<div class="grid2"><div class="card pad"><h3>Planted faults found · ' + found + " of " + E.recall.length + '</h3><table class="t"><tbody>' + E.recall.map(function (r) { return row(r.found, '<span class="mono">' + esc(r.rule) + "</span>", '<a class="mono" href="#page' + esc(r.path) + '">' + esc(r.path) + "</a>"); }).join("") + "</tbody></table></div>" +
      '<div><div class="card pad"><h3>Clean control pages</h3><table class="t"><tbody>' + E.control.map(function (c) { return row(!c.findings.length, '<span class="mono">' + esc(c.path) + "</span>", c.findings.length ? esc(c.findings.join(", ")) : "no findings"); }).join("") +
      row(!E.false_positives.length, "Findings outside the planted list", E.false_positives.length ? esc(JSON.stringify(E.false_positives)) : "none") + "</tbody></table></div>" +
      '<div class="card pad" style="margin-top:14px"><h3>AI answer checks</h3><table class="t"><tbody>' + E.answers.map(function (a) { return row(a.ok, esc(a.case)); }).join("") + "</tbody></table></div>" +
      '<div class="card pad" style="margin-top:14px"><h3>Draft checks</h3><table class="t"><tbody>' + E.drafts.map(function (a) { return row(a.ok, esc(a.case)); }).join("") + "</tbody></table></div>" +
      '<div class="card pad" style="margin-top:14px"><h3>Workflow guardrails</h3><table class="t"><tbody>' + E.guards.map(function (g) { return row(g.held, esc(g.guard)); }).join("") + "</tbody></table></div></div></div>";
  }

  /* ---------- the service: a month of monitoring (sightline/service.py demo_run) ---------- */
  function vMonitor() {
    var V = D.svc, U = V.users, weeks = Object.keys(V.share), last = weeks[weeks.length - 1], first = weeks[0];
    var tot = function (w) { return ENG.reduce(function (a, e) { return a + (V.share[w][e] || 0); }, 0); };
    var n = D.questions.length, all = n * ENG.length, crawls = V.crawls, lastC = crawls[crawls.length - 1], al = V.alerts[0];
    var who = function (u) { return U[u] ? U[u].name : (u || "scheduler"); };
    var qText = function (id) { return D.questions.filter(function (q) { return q.id === id; })[0].text; };
    var h = "<h1>Monitoring</h1><p class=\"lede\">The month after the audit, as the service ran it. Fixes shipped on 3 December after their approvals; a crawl every Monday checks they still hold and catches anything that breaks; the buyer questions go to every assistant again each week, and code reads the answers.</p>";
    h += '<div class="kpis">' + [
      [Math.round(100 * tot(first) / all) + "% → " + Math.round(100 * tot(last) / all) + "%", "answers citing a correct page, " + first + " to " + last],
      [crawls[0].health + " → " + lastC.health, "site health, baseline to last crawl"],
      [V.shipped.filter(function (s) { return s.status === "holding"; }).length + " of " + V.shipped.length, "shipped fixes still holding"],
      [al ? "3 h 30 min" : "none", "drift alert, raised to closed"],
      [Object.keys(V.tickets).length, "tickets left for people"]
    ].map(function (k) { return '<div class="card kpi"><b>' + esc(k[0]) + "</b><span>" + esc(k[1]) + "</span></div>"; }).join("") + "</div>";
    // share table: engine x week
    h += '<div class="grid2 wide"><div class="card pad"><h3>Answers citing a correct page, by assistant and week</h3><table class="t share"><thead><tr><th></th>' + weeks.map(function (w) { return '<th class="c">' + esc(w) + "</th>"; }).join("") + "</tr></thead><tbody>" +
      ENG.map(function (e) {
        return "<tr><td><b>" + esc(D.engines[e].name) + "</b></td>" + weeks.map(function (w, i) {
          var v = V.share[w][e], up = i > 0 && v > V.share[weeks[i - 1]][e];
          return '<td class="c"><span class="cell" style="--f:' + (v / n).toFixed(2) + '">' + v + "/" + n + "</span>" + (up ? '<em class="up">+' + (v - V.share[weeks[i - 1]][e]) + "</em>" : "") + "</td>";
        }).join("") + "</tr>";
      }).join("") + '<tr class="sum"><td>All assistants</td>' + weeks.map(function (w) { return '<td class="c"><b>' + Math.round(100 * tot(w) / all) + "%</b></td>"; }).join("") + "</tr></tbody></table>" +
      '<p class="small muted" style="margin:10px 0 0">Fixes shipped on Thu 3 Dec. Nothing moved on 7 Dec: assistants had not re-read the site. ChatGPT, Perplexity and Claude picked the changes up within a week, Google AI Overviews within two. The comparison page and the expenses page are still tickets, so those two questions stay lost.</p></div>';
    // health by crawl
    h += '<div class="card pad"><h3>Every crawl</h3><table class="t"><tbody>' + crawls.map(function (c) {
      var bad = c.new.length > 0;
      return '<tr><td class="mono nw">' + c.id + '</td><td class="nw">' + esc(c.at) + '<div class="small muted">' + esc(c.reason) + (c.by ? ", " + esc(who(c.by)) : "") + '</div></td><td style="width:42%"><div class="hbar"><i style="width:' + c.health + "%;background:var(--" + (c.health >= 80 ? "cite" : c.health >= 60 ? "ment" : "high") + ')"></i></div></td><td class="mono r"><b>' + c.health + '</b></td><td class="small nw">' +
        (bad ? '<span class="fail">' + c.new.filter(function (f) { return f.severity === "high"; }).map(function (f) { return esc(f.rule) + " " + esc(f.path); }).join(", ") + "</span>" : c.gone.length ? '<span class="ok">' + c.gone.length + " cleared</span>" : '<span class="muted">no change</span>') + "</td></tr>";
    }).join("") + "</tbody></table></div></div>";
    // drift alert story
    if (al) {
      var ver = V.versions.filter(function (v) { return v.why.indexOf("plugin") >= 0; })[0];
      h += '<div class="card pad alert" style="margin-top:16px"><h3>Drift caught before assistants saw it</h3><div class="steps">' + [
        [ver.at, "A plugin update changed the site", esc(al.change) + ". Nobody on the team touched the page."],
        [al.raised_at, "The Monday crawl raised the alert", '<span class="sev high">high</span> <span class="mono">' + esc(al.finding.rule) + " " + esc(al.finding.path) + "</span>: " + esc(al.finding.evidence) + ". Sent to " + esc(V.settings.alert_channel === "#tallyworks-seo" ? "#seo-alerts" : V.settings.alert_channel) + " with the answers at risk: " + al.at_risk.map(function (x) { var p = x.split(":"); return esc(D.engines[p[1]].name) + " on “" + esc(qText(p[0])) + "”"; }).join(" and ") + "."],
        [al.resolved_at, "Owen restored it; a re-crawl closed the alert", "Crawl " + esc(al.resolved_by_crawl) + " no longer saw the noindex. The alert closed itself; nobody had to remember to check."],
        ["21 Dec", "The answers never dropped", "Claude re-read /security a week later and still cites it. Without the alert, the page would have been out of the answers from about 17 Dec."]
      ].map(function (s, i) { return '<div class="step"><span class="dot' + (i === 1 ? " red" : i === 3 ? " green" : "") + '"></span><div class="mono small muted">' + esc(s[0]) + "</div><b>" + s[1] + '</b><div class="small">' + s[2] + "</div></div>"; }).join("") + "</div></div>";
    }
    // shipped + answers that came back
    var back = [];
    V.polls.forEach(function (p) { p.changed.forEach(function (c) { if (c.to === "cited") back.push({w: p.week, e: p.engine, q: c.q, from: c.from}); }); });
    h += '<div class="grid2 wide" style="margin-top:16px"><div class="card pad"><h3>Shipped and verified</h3><table class="t"><thead><tr><th>Fix</th><th>Shipped</th><th class="r">WordPress calls</th><th>Verified</th></tr></thead><tbody>' + V.shipped.map(function (s) {
      return '<tr><td><a class="mono" href="#fixes/' + s.id + '">' + s.id + '</a><div class="small muted">' + esc(s.title) + '</div></td><td class="nw small">' + esc(s.at.replace("Thu 3 Dec ", "")) + "<div class=\"muted\">" + esc(who(s.by)) + '</div></td><td class="r mono">' + s.calls + '</td><td class="small nw"><span class="ok">' + esc(s.status) + '</span><div class="muted">' + esc(s.verified_by) + ", " + esc(s.resolves.length) + " finding" + (s.resolves.length === 1 ? "" : "s") + " gone</div></td></tr>";
    }).join("") + "</tbody></table></div>" +
      '<div class="card pad"><h3>Answers that came back</h3><table class="t"><tbody>' + back.map(function (b) {
        return '<tr><td class="mono nw small">' + esc(b.w) + "</td><td><b>" + esc(D.engines[b.e].name) + "</b><div class=\"small\">“" + esc(qText(b.q)) + '”</div></td><td class="small nw"><span class="muted">' + esc(STATUS[b.from] || b.from) + '</span> → <span class="ok">cited</span></td></tr>';
      }).join("") + '</tbody></table><h3 style="margin-top:14px">Tickets still open</h3>' + Object.keys(V.tickets).map(function (t) { return '<div class="small"><a class="mono" href="#fixes/' + t + '">' + t + "</a> assigned to " + esc(D.people[V.tickets[t]] ? D.people[V.tickets[t]].name : V.tickets[t] === "writer" ? "the content writer" : V.tickets[t]) + "</div>"; }).join("") + "</div></div>";
    $("#view").innerHTML = h;
  }

  function vAdmin() {
    var V = D.svc, R = V.roles, U = V.users;
    var refusals = V.audit.filter(function (e) { return e.action === "refused"; }).length;
    var h = "<h1>Admin</h1><p class=\"lede\">Every crawl, answer poll, WordPress change and alert is a background job with an idempotency key. Failures retry with backoff; a job that can never succeed waits in the error queue for an admin. Every action, and every refusal, is in a hash-chained audit log.</p>";
    h += '<div class="kpis">' + [[V.counts.done || 0, "jobs done"], [V.notable.length, "recovered after a failure"], [refusals, "refused by role"], [V.integrations.length, "integrations, all mocked here"], [V.verify.ok ? "intact" : "broken", "audit chain"]].map(function (k, i) {
      return '<div class="card kpi"><b' + (i === 4 ? ' class="' + (V.verify.ok ? "ok" : "fail") + '"' : "") + ">" + esc(k[0]) + "</b><span>" + esc(k[1]) + "</span></div>";
    }).join("") + "</div>";
    h += '<div class="grid2"><div class="card pad"><h3>Jobs</h3><table class="t"><thead><tr><th>Kind</th><th class="r">Done</th><th class="r">Retried</th></tr></thead><tbody>' + V.kinds.map(function (k) {
      return '<tr><td class="mono">' + esc(k.kind) + '</td><td class="r">' + k.done + '</td><td class="r">' + (k.retried || "·") + "</td></tr>";
    }).join("") + '</tbody></table><h3 style="margin-top:16px">Failures</h3>' + V.notable.map(function (j) {
      return '<div class="jr"><span class="mono">#' + j.id + " " + esc(j.kind) + " " + esc(j.what) + '</span> <span class="pill">done on attempt ' + j.attempts + '</span><div class="small muted">' + esc(j.at) + ": " + esc(j.error) + ". Retried after 5 minutes" + (j.kind === "fix.ship" ? " with the same idempotency keys, so no WordPress call was made twice." : ".") + "</div></div>";
    }).join("") + '<h3 style="margin-top:16px">Settings</h3><table class="t"><tbody>' + Object.keys(V.settings).map(function (k) { return '<tr><td class="mono">' + k + '</td><td class="mono">' + esc(V.settings[k]) + "</td></tr>"; }).join("") + "</tbody></table></div>";
    h += '<div><div class="card pad"><h3>Who may do what</h3><table class="t mx"><thead><tr><th>Permission</th>' + R.roles.map(function (r) { return '<th class="c">' + esc(r) + "</th>"; }).join("") + "</tr></thead><tbody>" + Object.keys(R.actions).map(function (p) {
      return '<tr><td class="mono">' + esc(p) + "</td>" + R.actions[p].map(function (x) { return '<td class="c">' + (x ? '<span class="ok">●</span>' : '<span class="muted">·</span>') + "</td>"; }).join("") + "</tr>";
    }).join("") + '</tbody></table><p class="small muted" style="margin:8px 0 0">On top of the roles, each fix names the approvals it needs: the SEO lead on every change, the web lead as well on anything that can de-index the site.</p></div>';
    h += '<div class="card pad" style="margin-top:16px"><h3>Integrations</h3><table class="t"><tbody>' + V.integrations.map(function (a) {
      return "<tr><td><b>" + esc(a.name) + '</b></td><td><span class="pill">' + a.mode + '</span></td><td class="r mono">' + a.calls + '</td><td class="small muted mono">' + esc(a.env.join(" ")) + "</td></tr>";
    }).join("") + "</tbody></table></div></div></div>";
    h += '<div class="card pad" style="margin-top:16px"><h3>Audit log, newest first</h3><div class="audit">' + V.audit.slice(0, 16).map(function (e) {
      var d = e.detail || {}, extra = d.why || d.error || d.reason || (d.to !== undefined ? (typeof d.to === "string" ? d.to : JSON.stringify(d.to)) : "") || (d.job ? "job " + d.job : "") || (d.calls ? d.calls + " WordPress calls" : "") || (d.crawl ? "by " + d.crawl : "");
      return '<div class="arow"><span class="mono muted">' + esc(e.at) + '</span><span class="act' + (e.action === "refused" ? " fail" : "") + '">' + esc(e.action) + "</span><span>" + esc(U[e.actor] ? U[e.actor].name : e.actor) + (e.target ? ' <span class="muted">' + esc(e.target) + "</span>" : "") + (extra ? '<div class="small muted">' + esc(String(extra).slice(0, 110)) + "</div>" : "") + '</span><span class="mono muted">' + esc(e.hash) + "</span></div>";
    }).join("") + "</div></div>";
    h += '<div class="card pad" style="margin-top:16px"><h3>Structured logs</h3><pre class="mono logs">' + V.logs.slice(-14).map(function (l) { return esc(JSON.stringify(l)); }).join("\n") + "</pre></div>";
    $("#view").innerHTML = h;
  }

  /* ---------- router ---------- */
  function route() {
    var h = decodeURIComponent(location.hash.slice(1)) || "answers", focus = null;
    if (h.indexOf("page/") === 0) { S.view = "site"; S.page = h.slice(4); }
    else if (h.indexOf("answers/") === 0) { S.view = "answers"; S.sel = h.slice(8).replace("/", "|"); }
    else if (h.indexOf("fixes/") === 0) { S.view = "fixes"; focus = h.slice(6); S.filter = "all"; }
    else S.view = h;
    document.querySelectorAll("#rail a").forEach(function (a) { a.classList.toggle("on", a.dataset.v === S.view); });
    top();
    ({answers: vAnswers, site: vSite, causes: vCauses, fixes: function () { vFixes(focus); }, files: vFiles, rules: vRules, evals: vEvals, monitor: vMonitor, admin: vAdmin}[S.view] || vAnswers)();
    if (!focus) window.scrollTo(0, 0);
  }
  function rerender() { var y = window.scrollY; route(); window.scrollTo(0, y); }

  document.addEventListener("click", function (e) {
    var t = e.target.closest("[data-cell],[data-as],[data-approve],[data-ship],[data-reject],[data-filter],[data-sev],[data-bulk]");
    if (!t) return;
    var d = t.dataset;
    if (d.cell) { S.sel = d.cell; history.replaceState(null, "", "#answers/" + d.cell.replace("|", "/")); return rerender(); }
    if (d.as) { S.as = d.as; toast("Viewing as " + D.people[d.as].name + ", " + D.people[d.as].title); return rerender(); }
    if (d.approve) { approve(d.approve); return rerender(); }
    if (d.ship) { ship(d.ship); return rerender(); }
    if (d.reject) {
      var reason = (document.querySelector('[data-reason="' + d.reject + '"]').value || "").trim();
      if (reason.split(/\s+/).length < 3) return toast("Say why in a few words, so the team knows.");
      S.st[d.reject].rejected = {by: S.as, reason: reason};
      S.log.push(me().name + " rejected " + d.reject + ": " + reason);
      return rerender();
    }
    if (d.filter) { S.filter = d.filter; return rerender(); }
    if (d.sev) { S.sev = d.sev; return rerender(); }
    if (d.bulk === "approve") { var n = 0; D.fixes.forEach(function (f) { var before = S.st[f.id].approved[me().role]; approve(f.id, true); if (!before && S.st[f.id].approved[me().role]) n++; }); toast(n ? "Approved " + n + " as " + me().title + "." : "Nothing left for you to approve."); return rerender(); }
    if (d.bulk === "ship") { var m = 0; D.fixes.forEach(function (f) { if (ready(f)) { ship(f.id, true); m++; } }); toast(m ? "Shipped " + m + " fixes." : "Nothing is ready: each fix needs its approvals first."); return rerender(); }
  });
  document.addEventListener("change", function (e) {
    var a = e.target.dataset && e.target.dataset.assign;
    if (a && e.target.value) { S.st[a].assignee = e.target.value; S.log.push(me().name + " assigned " + a + " to " + e.target.value); toast("Assigned to " + e.target.value + "."); rerender(); }
  });
  document.addEventListener("keydown", function (e) {
    if (S.view !== "answers" || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    var p = S.sel.split("|"), qi = D.questions.findIndex(function (q) { return q.id === p[0]; }), ei = ENG.indexOf(p[1]);
    var mv = {ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1]}[e.key];
    if (!mv) return;
    e.preventDefault();
    qi = Math.max(0, Math.min(D.questions.length - 1, qi + mv[0])); ei = Math.max(0, Math.min(ENG.length - 1, ei + mv[1]));
    S.sel = D.questions[qi].id + "|" + ENG[ei];
    history.replaceState(null, "", "#answers/" + S.sel.replace("|", "/"));
    rerender();
  });

  // ?as=owen opens the demo as another person; ?ship=all pre-ships every approved fix (used for screenshots)
  var qs = new URLSearchParams(location.search);
  if (qs.get("ship") === "all" || qs.get("ship") === "half") {
    var only = qs.get("ship") === "half" ? ["F-robots", "F-noindex", "F-retire-pricing-2023", "F-canonical-blog-late-payment-reminders", "F-schema-faq", "F-tag-template"] : null;
    ["maya", "owen"].forEach(function (who) { S.as = who; D.fixes.forEach(function (f) { if (!only || only.indexOf(f.id) >= 0) approve(f.id, true); }); });
    D.fixes.forEach(function (f) { if (ready(f)) ship(f.id, true); });
  }
  if (qs.get("approve") === "some") { S.as = "maya"; ["F-robots", "F-schema-faq", "F-tag-template", "F-noindex"].forEach(function (id) { approve(id, true); }); }
  S.as = D.people[qs.get("as")] ? qs.get("as") : "maya";
  window.addEventListener("hashchange", route);
  route();
})();
