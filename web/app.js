// The page: routes, views and actions. What happens to the data is in state.js and engine.js.
(function () {
  "use strict";
  var W = WORK, D = W.D, G = W.G, CELLS = W.CELLS, ENG = D.panel.engines, view = document.getElementById("view"), rail = document.getElementById("rail");
  var Q = {}, REG = Object.create(null), UI = {ahead: "plan", real: false, sev: "all", kind: "all", eng: null, span: "all", find: "", list: "open"};
  D.questions.forEach(function (q) { Q[q.id] = q; });
  D.registry.forEach(function (f) { REG[f.id] = f; });
  var ROLE = {seo: "SEO lead", web: "Web lead", client: "Client", admin: "Admin"};
  var MAY = {ship: ["seo", "web"], assign: ["seo"], experiment: ["seo", "web"], fact: ["seo", "client"], correction: ["seo"], settings: ["admin"], ops: ["admin", "seo", "web"]};
  var REPO = "https://github.com/sibrahimpa1/ai-search-visibility-audit";
  var COLOR = {chatgpt: "var(--c1)", perplexity: "var(--c2)", google_aio: "var(--c3)", claude: "var(--c4)"};
  var ICONS = { // lucide.dev, ISC licence: web/fonts/lucide-LICENSE.txt
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><path d="M16 3.128a4 4 0 0 1 0 7.744"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><circle cx="9" cy="7" r="4"/>',
    "layout-dashboard": '<rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/>',
    "message-square-quote": '<path d="M14 14a2 2 0 0 0 2-2V8h-2"/><path d="M22 17a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 21.286V5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2z"/><path d="M8 14a2 2 0 0 0 2-2V8H8"/>',
    "wrench": '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.106-3.105c.32-.322.863-.22.983.218a6 6 0 0 1-8.259 7.057l-7.91 7.91a1 1 0 0 1-2.999-3l7.91-7.91a6 6 0 0 1 7.057-8.259c.438.12.54.662.219.984z"/>',
    "flask-conical": '<path d="M14 2v6a2 2 0 0 0 .245.96l5.51 10.08A2 2 0 0 1 18 22H6a2 2 0 0 1-1.755-2.96l5.51-10.08A2 2 0 0 0 10 8V2"/><path d="M6.453 15h11.094"/><path d="M8.5 2h7"/>',
    "globe": '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
    "settings": '<path d="M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915"/><circle cx="12" cy="12" r="3"/>',
    "search": '<path d="m21 21-4.34-4.34"/><circle cx="11" cy="11" r="8"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "x": '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
    "arrow-left": '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/>',
    "arrow-up-right": '<path d="M7 7h10v10"/><path d="M7 17 17 7"/>',
    "arrow-down-right": '<path d="m7 7 10 10"/><path d="M17 7v10H7"/>',
    "play": '<path d="M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z"/>',
    "undo-2": '<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5 5.5 5.5 0 0 1-5.5 5.5H11"/>',
    "download": '<path d="M12 15V3"/><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/>',
    "file-text": '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z"/><path d="M14 2v5a1 1 0 0 0 1 1h5"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
    "link-2": '<path d="M9 17H7A5 5 0 0 1 7 7h2"/><path d="M15 7h2a5 5 0 1 1 0 10h-2"/><line x1="8" x2="16" y1="12" y2="12"/>',
    "shield-check": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>',
    "bot": '<path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/>',
    "triangle-alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "circle-check": '<circle cx="12" cy="12" r="10"/><path d="m16 9-5.5 5.5L8 12"/>',
    "circle-x": '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "rocket": '<path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5"/><path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09"/><path d="M9 12a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.4 22.4 0 0 1-4 2z"/><path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 .05 5 .05"/>',
    "book-check": '<path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H19a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1H6.5a1 1 0 0 1 0-5H20"/><path d="m9 9.5 2 2 4-4"/>',
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "plus": '<path d="M5 12h14"/><path d="M12 5v14"/>',
    "list-checks": '<path d="M13 5h8"/><path d="M13 12h8"/><path d="M13 19h8"/><path d="m3 17 2 2 4-4"/><path d="m3 7 2 2 4-4"/>',
    "quote": '<path d="M16 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z"/><path d="M5 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z"/>',
    "trending-up": '<path d="M16 7h6v6"/><path d="m22 7-8.5 8.5-5-5L2 17"/>',
    "hourglass": '<path d="M5 22h14"/><path d="M5 2h14"/><path d="M17 22v-4.172a2 2 0 0 0-.586-1.414L12 12l-4.414 4.414A2 2 0 0 0 7 17.828V22"/><path d="M7 2v4.172a2 2 0 0 0 .586 1.414L12 12l4.414-4.414A2 2 0 0 0 17 6.172V2"/>',
    "lock": '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    "heart-pulse": '<path d="M2 9.5a5.5 5.5 0 0 1 9.591-3.676.56.56 0 0 0 .818 0A5.49 5.49 0 0 1 22 9.5c0 2.29-1.5 4-3 5.5l-5.492 5.313a2 2 0 0 1-3 .019L5 15c-1.5-1.5-3-3.2-3-5.5"/><path d="M3.22 13H9.5l.5-1 2 4.5 2-7 1.5 3.5h5.27"/>',
    "network": '<rect x="16" y="16" width="6" height="6" rx="1"/><rect x="2" y="16" width="6" height="6" rx="1"/><rect x="9" y="2" width="6" height="6" rx="1"/><path d="M5 16v-3a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v3"/><path d="M12 12V8"/>',
    "refresh-cw": '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
    "chevron-down": '<path d="m6 9 6 6 6-6"/>',
    "minus": '<path d="M5 12h14"/>',
    "send": '<path d="M10.03 15.76a3 3 0 0 0-1.8-1.8l-5.71-2.08a1 1 0 0 1 .1-1.8l17-7a1 1 0 0 1 1.3 1.3l-7 17a1 1 0 0 1-1.86-.04z"/><path d="M20.7 3.3 9.34 14.66"/>',
    "code": '<path d="m16 18 6-6-6-6"/><path d="m8 6-6 6 6 6"/>',
    "image": '<rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>',
    "circle-dashed": '<path d="M10.1 2.182a10 10 0 0 1 3.8 0"/><path d="M13.9 21.818a10 10 0 0 1-3.8 0"/><path d="M17.609 3.721a10 10 0 0 1 2.69 2.7"/><path d="M2.182 13.9a10 10 0 0 1 0-3.8"/><path d="M20.279 17.609a10 10 0 0 1-2.7 2.69"/><path d="M21.818 10.1a10 10 0 0 1 0 3.8"/><path d="M3.721 6.391a10 10 0 0 1 2.7-2.69"/><path d="M6.391 20.279a10 10 0 0 1-2.69-2.7"/>',
    "calendar-days": '<path d="M8 2v3"/><path d="M16 2v3"/><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M8 13h.01"/><path d="M12 13h.01"/><path d="M16 13h.01"/><path d="M8 17h.01"/><path d="M12 17h.01"/><path d="M16 17h.01"/>',
    "scan-eye": '<path d="M3 7V5a2 2 0 0 1 2-2h2"/><path d="M17 3h2a2 2 0 0 1 2 2v2"/><path d="M21 17v2a2 2 0 0 1-2 2h-2"/><path d="M7 21H5a2 2 0 0 1-2-2v-2"/><circle cx="12" cy="12" r="1"/><path d="M18.944 12.33a1 1 0 0 0 0-.66 7.5 7.5 0 0 0-13.888 0 1 1 0 0 0 0 .66 7.5 7.5 0 0 0 13.888 0"/>',
    "ticket": '<path d="M2 9a3 3 0 0 1 0 6v2a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-2a3 3 0 0 1 0-6V7a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2Z"/><path d="M13 5v2"/><path d="M13 17v2"/><path d="M13 11v2"/>',
    "tag": '<path d="M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z"/><circle cx="7.5" cy="7.5" r=".5" fill="currentColor"/>',
    "folder-tree": '<path d="M20 10a1 1 0 0 0 1-1V6a1 1 0 0 0-1-1h-2.5a1 1 0 0 1-.8-.4l-.9-1.2A1 1 0 0 0 15 3h-2a1 1 0 0 0-1 1v5a1 1 0 0 0 1 1Z"/><path d="M20 21a1 1 0 0 0 1-1v-3a1 1 0 0 0-1-1h-2.9a1 1 0 0 1-.88-.55l-.42-.85a1 1 0 0 0-.92-.6H13a1 1 0 0 0-1 1v5a1 1 0 0 0 1 1Z"/><path d="M3 5a2 2 0 0 0 2 2h3"/><path d="M3 3v13a2 2 0 0 0 2 2h3"/>',
    "history": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>',
    "activity": '<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/>',
    "bell": '<path d="M10.268 21a2 2 0 0 0 3.464 0"/><path d="M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326"/>'
  };

  /* ---------- small helpers ---------- */
  function esc(s) { return String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]; }); }
  function ic(n) { return '<svg class="i" viewBox="0 0 24 24" aria-hidden="true">' + ICONS[n] + "</svg>"; }
  function tile(n, cls) { return '<span class="tile ' + (cls || "") + '">' + ic(n) + "</span>"; }
  function may(what) { return MAY[what].indexOf(W.me().role) >= 0; }
  function who(id) { return id ? (D.people[id] || {name: id}).name : "Scheduler"; }
  function first(id) { return who(id).split(" ")[0]; }
  function initials(name) { return name.split(" ").map(function (x) { return x[0]; }).join("").slice(0, 2); }
  function pc(x) { return Math.floor(100 * x + 0.5); }
  function pts(x) { var n = pc(Math.abs(x)); return (n === 0 ? "" : x > 0 ? "+" : "−") + n; }
  function num(x) { return Math.round(x).toLocaleString("en-US"); }
  function hrs(h) { return h + " h"; }
  function plural(n, one, many) { return n + " " + (n === 1 ? one : many || one + "s"); }
  function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }
  function eng(e) { return D.engines[e].name; }
  function short(e) { return {chatgpt: "ChatGPT", google_aio: "Google AI"}[e] || eng(e); }
  function nameOf(c) { return Q[G.q[c]].short + ", " + eng(G.e[c]); }
  function link(c) { return "#answers/" + c.replace("|", "/"); }
  function pageLink(p) { return D.pages[p] ? '<a class="path" href="#page' + esc(p) + '">' + esc(p) + "</a>" : '<span class="path">' + esc(p) + "</span>"; }
  function bare(u) { return u.replace(/^https?:\/\//, ""); }
  function soft(u) { return esc(u).replace(/([\/.])(?=.)/g, "$1<wbr>"); } // long addresses break at a slash or a dot
  function ours(u) { return u.indexOf(D.origin) === 0; }
  function show(f, v) { var t = REG[f].type; return t === "money" ? "$" + v + " a month" : t === "days" ? v + " days" : String(v); }
  function uniq(l) { return l.filter(function (x, i) { return l.indexOf(x) === i; }); }
  function list(items) { return items.length < 2 ? items.join("") : items.slice(0, -1).join(", ") + " and " + items[items.length - 1]; }
  function btn(label, act, o) { // o: {main, sm, off, icon, after, cls}
    o = o || {};
    return '<button type="button" class="btn' + (o.main ? " primary" : "") + (o.sm ? " sm" : "") + (o.cls ? " " + o.cls : "") + '" data-do="' + esc(act) + '"' + (o.off ? ' aria-disabled="true" title="' + esc(o.off) + '"' : "") + ">" + (o.icon ? ic(o.icon) : "") + esc(label) + (o.after ? ic(o.after) : "") + "</button>";
  }
  function badge(text, kind, icon) { return '<span class="badge ' + (kind || "") + '">' + (icon ? ic(icon) : "") + esc(text) + "</span>"; }
  function delta(x, tail) { var n = pc(Math.abs(x)); return badge(n === 0 ? "No change" : pts(x) + (tail || ""), n === 0 ? "" : x > 0 ? "good" : "bad", n === 0 ? "" : x > 0 ? "arrow-up-right" : "arrow-down-right"); }
  function chip(text, icon) { return '<h2 class="chip"><span class="ico">' + ic(icon) + "</span>" + esc(text) + "</h2>"; }
  function card(title, icon, body, o) { // o: {end, flush, cls, n}
    o = o || {};
    return '<section class="card ' + (o.flush ? "flush " : "") + (o.cls || "") + '"><div class="card-head">' + chip(title, icon) + (o.n === undefined ? "" : '<span class="muted small num">' + o.n + "</span>") + (o.end ? '<div class="end row">' + o.end + "</div>" : "") + "</div>" + body + "</section>";
  }
  function tabs(list, on, label) {
    return '<nav class="seg" aria-label="' + label + '">' + list.map(function (t) { return '<a href="#' + t[0] + '"' + (t[0] === on ? ' aria-current="page"' : "") + ">" + t[1] + "</a>"; }).join("") + "</nav>";
  }
  function seg(list, on, act, label) {
    return '<div class="seg" role="group" aria-label="' + label + '">' + list.map(function (t) { return '<button type="button" data-f="' + act + t[0] + '" data-do="' + act + ":" + t[0] + '" aria-pressed="' + (t[0] === on) + '">' + t[1] + "</button>"; }).join("") + "</div>";
  }
  function head(title, sub, end) { document.title = title + " · Sightline"; return '<div class="head"><div class="grow"><h1>' + title + "</h1>" + (sub ? "<p>" + sub + "</p>" : "") + "</div>" + (end || "") + "</div>"; }
  function closer(to) { return '<button type="button" class="btn sm icon closer" aria-label="Close" data-do="go:' + to + '">' + ic("x") + "</button>"; }
  function panel(label, to, top, body) { return '<aside class="card panel" aria-label="' + label + '" tabindex="-1"><div class="top">' + top.replace("%CLOSE%", closer(to)) + "</div>" + body + "</aside>"; }
  function titled(t) { return '<div class="row" style="flex-wrap:nowrap;align-items:flex-start"><h2 style="flex:1">' + t + "</h2>%CLOSE%</div>"; }
  function empty(text, icon, more) { return '<div class="empty">' + tile(icon || "circle-check", "accent") + "<p>" + text + "</p>" + (more || "") + "</div>"; }
  function meter(good, bad, rest) { return '<span class="meter" aria-hidden="true"><i style="width:' + 100 * good + '%"></i>' + (bad ? '<i class="w" style="width:' + 100 * bad + '%"></i>' : "") + (rest ? '<i class="n" style="width:' + 100 * rest + '%"></i>' : "") + "</span>"; }

  function toast(text, undo) {
    var t = document.getElementById("toast");
    t.innerHTML = "<span>" + esc(text) + "</span>" + (undo ? '<button type="button" data-do="undo">Undo</button>' : "");
    t.classList.add("show");
    clearTimeout(toast.t);
    toast.t = setTimeout(function () { t.classList.remove("show"); }, undo ? 9000 : 5000);
  }
  function act(text, fn) { W.change(fn); render(); toast(text, true); }

  /* ---------- sidebar ---------- */
  var NAV = [["overview", "Overview", "layout-dashboard"], ["answers", "Answers", "message-square-quote"], ["fixes", "Fixes", "wrench"], ["experiments", "Experiments", "flask-conical"], ["site", "Site", "globe"], ["settings", "Settings", "settings"]];
  function person() {
    var S = W.S(), p = W.me();
    return '<label class="who"><span class="avatar" aria-hidden="true">' + initials(p.name) + "</span><div><b>" + esc(p.name) + '</b><span class="small muted">' + ROLE[p.role] + "</span></div>" + ic("chevron-down") + '<select data-on="as" aria-label="Signed in as">' + Object.keys(D.people).map(function (k) {
      return '<option value="' + k + '"' + (S.as === k ? " selected" : "") + ">" + esc(D.people[k].name + ", " + ROLE[D.people[k].role]) + "</option>";
    }).join("") + "</select></label>";
  }
  function drawRail(on) {
    var S = W.S(), logo = '<a class="logo" href="#overview"><span class="mark">' + ic("scan-eye") + "</span><span>Sightline%S%</span></a>", n = D.fixes.filter(function (f) { return canApprove(f) || (may("ship") && stateOf(f).k === "ready"); }).length, run = "Run " + W.label(W.nextIso());
    rail.innerHTML = '<div class="mtop">' + logo.replace("%S%", "") + btn(run, "next", {sm: 1, icon: "play"}) + '<a class="btn sm icon" style="width:36px" href="#settings" aria-label="Settings">' + ic("settings") + "</a>" + person() + "</div>" +
      '<div class="side">' + logo.replace("%S%", "<small>AI search visibility</small>") + '<nav class="nav" aria-label="Main">' + NAV.map(function (x) {
        return '<a href="#' + x[0] + '"' + (x[0] === on ? ' aria-current="page"' : "") + (x[0] === "settings" ? ' class="only-d"' : "") + '><span class="ico">' + ic(x[2]) + "</span>" + x[1] + (x[0] === "fixes" && n ? '<span class="count" title="Waiting for you">' + n + "</span>" : "") + "</a>";
      }).join("") + "</nav>" +
      '<div class="side-foot"><div class="week"><div class="row" style="flex-wrap:nowrap">' + tile("calendar-days", "accent") + '<div><span class="small muted">Now</span><b>' + W.label(W.isoOf(S.now), true) + "</b></div></div>" + btn(run, "next", {sm: 1, icon: "play", cls: "wide"}) + "</div>" + person() +
      '<div class="meta"><a href="' + REPO + '">Demo data</a><button type="button" class="link" data-do="reset">Reset</button></div></div></div>';
  }

  /* ---------- weeks ---------- */
  function range() {
    var S = W.S(), all = W.weeks(), b = S.until ? W.index(S.until) : all.length - 1, a = W.index(S.since);
    if (b < 1) b = all.length - 1;
    if (a < 0 || a >= b) a = b - 1;
    return {a: a, b: b, from: all[a], to: all[b]};
  }
  function noon(ts) { return Math.floor(ts / 86400) * 86400 + 43200; }
  function events() {
    var S = W.S(), out = [], by = {};
    D.fixes.forEach(function (f) { var s = S.fix[f.id]; if (s.shipped && s.ts) (by[noon(s.ts)] = by[noon(s.ts)] || []).push(f.id); });
    Object.keys(by).forEach(function (d) { out.push({ts: +d, kind: "ship", text: plural(by[d].length, "fix", "fixes") + " shipped " + W.label(W.isoOf(+d))}); });
    D.alerts.forEach(function (a) { out.push({ts: noon(a.ts), kind: "alert", text: D.rules[a.rule].title + " on " + a.path + ", closed the same day"}); });
    S.exps.forEach(function (x) { out.push({ts: noon(x.started), kind: "exp", text: x.id + " started"}); });
    return out;
  }
  var GLYPH = {ship: "rocket", alert: "triangle-alert", exp: "flask-conical"};
  function overall(w, engine) { var k = 0, n = 0; CELLS.forEach(function (c) { if (!engine || G.e[c] === engine) { k += w.cells[c][0]; n += w.cells[c][1]; } }); return k / n; }
  function picker(r) {
    var ev = events(), all = W.weeks(), tall = Math.max.apply(null, all.map(function (w) { return overall(w); }).concat(0.01));
    return '<section class="card" style="padding:12px"><div class="weeks" role="group" aria-label="Weeks to compare">' + all.map(function (w, i) {
      var start = Date.parse(w.iso + "T00:00:00Z") / 1000, mine = ev.filter(function (e) { return e.ts >= start && e.ts < start + 7 * 86400; });
      var cls = i === r.a ? "from" : i === r.b ? "to" : i > r.a && i < r.b ? "in" : "", v = overall(w);
      return '<button type="button" class="' + cls + '" data-f="w' + w.iso + '" data-do="week:' + w.iso + '" aria-pressed="' + (i === r.a || i === r.b) + '" title="' + esc([W.label(w.iso) + ": " + pc(v) + "% correct"].concat(mine.map(function (e) { return e.text; })).join("\n")) + '"><span class="ev">' + uniq(mine.map(function (e) { return e.kind; })).map(function (k) { return '<span class="' + (k === "alert" ? "al" : "") + '">' + ic(GLYPH[k]) + "</span>"; }).join("") + '</span><span class="col" style="height:' + Math.max(4, Math.round(48 * v / tall)) + 'px"></span>' + W.label(w.iso) + "</button>";
    }).join("") + "</div></section>";
  }

  /* ---------- charts ---------- */
  var CH = [];
  function chart(o) { CH.push(o); return '<div class="ch" data-ch="' + (CH.length - 1) + '" style="height:' + o.h + 'px" role="img" aria-label="' + esc(o.label) + '"></div>'; }
  function curve(p) { // a smooth line through every point that never overshoots them
    if (p.length < 3) return "M" + p.map(function (q) { return q[0].toFixed(1) + " " + q[1].toFixed(1); }).join("L");
    var n = p.length, d = [], m = [], i, s = "M" + p[0][0].toFixed(1) + " " + p[0][1].toFixed(1);
    for (i = 0; i < n - 1; i++) d.push((p[i + 1][1] - p[i][1]) / (p[i + 1][0] - p[i][0]));
    for (i = 0; i < n; i++) m.push(i === 0 ? d[0] : i === n - 1 ? d[n - 2] : d[i - 1] * d[i] <= 0 ? 0 : 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]));
    for (i = 0; i < n - 1; i++) { var h = (p[i + 1][0] - p[i][0]) / 3; s += "C" + [p[i][0] + h, p[i][1] + h * m[i], p[i + 1][0] - h, p[i + 1][1] - h * m[i + 1], p[i + 1][0], p[i + 1][1]].map(function (v) { return v.toFixed(1); }).join(" "); }
    return s;
  }
  // o: {h, weeks, max, lines: [{name, color, values, dash, area, dim}], band: [[low, high]], marks: [{ts, text, icon}], on: [iso], unit}
  function paintOne(el, o, id) {
    var w = Math.max(240, el.clientWidth), h = o.h, L = 38, R = 10, T = 10, B = 26, n = o.weeks.length, t0 = o.weeks[0].ts, t1 = o.weeks[n - 1].ts, top = o.max || 1, u = o.unit === undefined ? "%" : o.unit;
    function x(ts) { return L + (w - L - R) * (n < 2 ? 0.5 : (ts - t0) / (t1 - t0)); }
    function y(v) { return T + (h - T - B) * (1 - v / top); }
    var s = '<svg width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + " " + h + '" aria-hidden="true"><defs>' + o.lines.map(function (l, i) { return l.area ? '<linearGradient id="g' + id + "-" + i + '" x1="0" x2="0" y1="0" y2="1"><stop stop-color="' + l.color + '" stop-opacity=".3"/><stop offset="1" stop-color="' + l.color + '" stop-opacity="0"/></linearGradient>' : ""; }).join("") + "</defs>";
    [0, 0.25, 0.5, 0.75, 1].forEach(function (k) { if (h < 160 && k % 0.5) return; var v = k * top; s += '<line class="gl" x1="' + L + '" x2="' + (w - R) + '" y1="' + y(v) + '" y2="' + y(v) + '"/><text x="' + (L - 9) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + Math.round(100 * v) + u + "</text>"; });
    if (o.from) {
      var fx = x(o.weeks[o.from].ts);
      s += '<rect class="future" x="' + fx + '" y="' + T + '" width="' + (w - R - fx) + '" height="' + (h - T - B) + '"/><text x="' + (fx + 9) + '" y="' + (T + 16) + '">Forecast</text>';
    }
    (o.bands || (o.band ? [{values: o.band, color: o.bandColor}] : [])).forEach(function (bd) {
      var b = bd.values.map(function (v, i) { return v && [x(o.weeks[i].ts), v]; }).filter(Boolean);
      s += '<path d="' + curve(b.map(function (p) { return [p[0], y(p[1][1])]; })) + "L" + curve(b.slice().reverse().map(function (p) { return [p[0], y(p[1][0])]; })).slice(1) + 'Z" fill="' + (bd.color || "var(--a2)") + '" opacity="' + (bd.faint ? ".09" : ".2") + '"/>';
    });
    (o.marks || []).forEach(function (m) {
      if (m.ts < t0 || m.ts > t1 + 86400) return;
      var mx = Math.min(x(m.ts), w - R);
      s += '<line class="ml" x1="' + mx + '" x2="' + mx + '" y1="' + (T + 8) + '" y2="' + (h - B) + '"/><g transform="translate(' + (mx - 7) + " " + (T - 9) + ') scale(.58)" style="color:' + (m.icon === "triangle-alert" ? "var(--bad)" : "var(--muted)") + '" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">' + ICONS[m.icon || "rocket"] + "</g>";
    });
    o.lines.forEach(function (l, i) {
      var pt = l.values.map(function (v, j) { return v === null || v === undefined ? null : [x(o.weeks[j].ts), y(v), j]; }).filter(Boolean);
      if (!pt.length) return;
      var d = curve(pt);
      if (l.area) s += '<path d="' + d + "L" + pt[pt.length - 1][0].toFixed(1) + " " + (h - B) + "L" + pt[0][0].toFixed(1) + " " + (h - B) + 'Z" fill="url(#g' + id + "-" + i + ')"/>';
      s += '<path d="' + d + '" fill="none" stroke="' + l.color + '" stroke-width="' + (l.dim ? 1.75 : 2.75) + '" stroke-linecap="round"' + (l.dim ? ' opacity=".3"' : "") + (l.dash ? ' stroke-dasharray="2 6"' : "") + "/>";
      pt.forEach(function (p) { if (n === 1 || (o.on || []).indexOf(o.weeks[p[2]].iso) >= 0 || (!l.dash && !l.dim && p === pt[pt.length - 1])) s += '<circle cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="4.5" fill="#fff" stroke="' + l.color + '" stroke-width="2.75"/>'; });
    });
    for (var i = n - 1, free = Infinity; i >= 0; i--) { // labels from the newest back, as many as fit
      var tx = i === n - 1 ? w - 20 : x(o.weeks[i].ts);
      if (free - tx >= 54) { s += '<text x="' + tx + '" y="' + (h - 6) + '" text-anchor="middle">' + W.label(o.weeks[i].iso) + "</text>"; free = tx; }
    }
    el.innerHTML = s + '<g class="hover"></g></svg><div class="tip"></div>';
    el.onpointermove = function (e) {
      var px = e.clientX - el.getBoundingClientRect().left, best = 0;
      o.weeks.forEach(function (k, i) { if (Math.abs(x(k.ts) - px) < Math.abs(x(o.weeks[best].ts) - px)) best = i; });
      var tip = el.lastChild, cx = x(o.weeks[best].ts), near = (o.marks || []).filter(function (m) { return m.ts > o.weeks[best].ts - 7 * 86400 && m.ts <= o.weeks[best].ts; });
      tip.innerHTML = "<b>" + W.label(o.weeks[best].iso) + "</b>" + o.lines.map(function (l) { var v = l.values[best]; return v === null || v === undefined || l.after === best ? "" : '<span><i class="dot" style="--c:' + l.color + '"></i>' + esc(l.name) + "<em>" + pc(v) + u + "</em></span>"; }).join("") +
        (o.band && o.band[best] ? "<span>Likely range<em>" + pc(o.band[best][0]) + " to " + pc(o.band[best][1]) + u + "</em></span>" : "") + near.map(function (m) { return "<span>" + esc(m.text) + "</span>"; }).join("");
      tip.classList.add("on");
      var tw = tip.offsetWidth;
      tip.style.left = Math.max(0, Math.min(w - tw, cx > w / 2 ? cx - tw - 14 : cx + 14)) + "px";
      tip.style.top = Math.max(0, Math.min(h - tip.offsetHeight, 24)) + "px";
      el.querySelector(".hover").innerHTML = '<line class="cur" x1="' + cx + '" x2="' + cx + '" y1="' + T + '" y2="' + (h - B) + '"/>' + o.lines.map(function (l) { var v = l.values[best]; return v === null || v === undefined ? "" : '<circle cx="' + cx + '" cy="' + y(v) + '" r="4" fill="' + l.color + '" stroke="#fff" stroke-width="1.5"/>'; }).join("");
    };
    el.onpointerleave = function () { el.lastChild.classList.remove("on"); el.querySelector(".hover").innerHTML = ""; };
  }
  function paint() { Array.prototype.forEach.call(view.querySelectorAll("[data-ch]"), function (el) { var i = +el.getAttribute("data-ch"); paintOne(el, CH[i], i); }); }
  function ceiling(vals) { var m = Math.max.apply(null, vals.concat(0.1)); return m > 0.76 ? 1 : m > 0.56 ? 0.8 : m > 0.36 ? 0.6 : 0.4; }
  function ring(v, sub) {
    var c = 2 * Math.PI * 54;
    return '<div class="ring"><svg width="128" height="128" viewBox="0 0 128 128" aria-hidden="true"><defs><linearGradient id="ringg" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#84cc16"/><stop offset="1" stop-color="#3f6212"/></linearGradient></defs><circle cx="64" cy="64" r="54" fill="none" stroke="rgb(24 40 10/.08)" stroke-width="12"/><circle cx="64" cy="64" r="54" fill="none" stroke="url(#ringg)" stroke-width="12" stroke-linecap="round" stroke-dasharray="' + c * v / 100 + " " + c + '" transform="rotate(-90 64 64)"/></svg><div><b class="num">' + v + '</b><span class="small muted">' + sub + "</span></div></div>";
  }

  /* ---------- overview ---------- */
  function todo() {
    var S = W.S(), out = [], mine = D.fixes.filter(canApprove), ready = D.fixes.filter(function (f) { return stateOf(f).k === "ready"; });
    function add(icon, kind, title, sub, label, act) { out.push('<div>' + tile(icon, kind) + '<div class="grow"><b>' + esc(title) + '</b><span class="sub">' + esc(sub) + "</span></div>" + btn(label, act, {sm: 1}) + "</div>"); }
    Object.keys(S.proposed).forEach(function (k) { if (may("fact") && S.proposed[k].by !== S.as) add("book-check", "warn", "Confirm: " + REG[k].label + ", " + show(k, S.proposed[k].value), "Proposed by " + first(S.proposed[k].by), "Review", "go:facts/" + k); });
    if (mine.length) add("circle-check", "accent", "Approve " + plural(mine.length, "fix", "fixes"), mine.slice(0, 2).map(function (f) { return f.title; }).join("; "), "Review", "go:fixes/" + mine[0].id);
    if (may("ship") && ready.length) add("rocket", "good", "Ship " + plural(ready.length, "approved fix", "approved fixes"), ready.slice(0, 2).map(function (f) { return f.title; }).join("; "), "Open", "go:fixes/" + ready[0].id);
    if (may("correction")) {
      var off = W.cited(W.last()).filter(function (s) { return !ours(s.url) && !S.corr[s.url] && W.wrongAt(s.url).length; });
      if (off.length) add("triangle-alert", "bad", "Correct " + plural(off.reduce(function (n, s) { return n + W.wrongAt(s.url).length; }, 0), "wrong fact") + " on " + list(off.slice(0, 2).map(function (s) { return D.sources[s.url][0]; })), "Cited in " + off.reduce(function (n, s) { return n + s.runs; }, 0) + " answers this week", "Open", "go:sources/" + encodeURIComponent(off[0].url));
    }
    if (may("assign")) {
      var free = D.fixes.filter(function (f) { return f.ticket && !S.fix[f.id].assignee && stateOf(f).k === "tickets"; });
      if (free.length) add("ticket", "", "Assign " + plural(free.length, "ticket"), free.map(function (f) { return f.title; }).join("; "), "Assign", "go:fixes/" + free[0].id);
    }
    return out;
  }
  function vOverview() {
    var S = W.S(), all = W.weeks(), n = {"5": 5, "8": 8}[UI.span] || all.length, weeks = all.slice(-n), to = weeks[weeks.length - 1], from = weeks[0], b = all.length - 1, a = all.length - weeks.length;
    var m = G.movement(all, W.site(), a, b), moved = CELLS.filter(function (c) { return m.cells[c].real; }).sort(function (x, y) { return Math.abs(m.cells[y].delta) - Math.abs(m.cells[x].delta); });
    var rates = to.cells, month = G.correctAMonth(rates, S.asks, S.mix), was = G.correctAMonth(from.cells, S.asks, S.mix), wrong = 0, runs = 0;
    CELLS.forEach(function (c) { var d = W.read(c, to); wrong += d.wrong; runs += d.n; });
    var lines = ENG.map(function (e) { var on = UI.eng === e; return {name: eng(e), color: COLOR[e], values: weeks.map(function (w) { return overall(w, e); }), area: on, dim: UI.eng && !on}; });
    if (UI.eng) lines.push(lines.splice(ENG.indexOf(UI.eng), 1)[0]);
    var fixes = [].concat.apply([], W.plan(S.hours).steps.map(function (s) { return s.fixes; })), plan = fixes.length && UI.ahead === "plan", F = W.forecast(plan ? fixes : []), gap = weeks.map(function () { return null; }), end = F.weeks[3], Z = end.all, rec = F.record;
    function on(e) { return !UI.eng || UI.eng === e; }
    var bands = ENG.filter(on).map(function (e) { return {color: COLOR[e], faint: !UI.eng, values: gap.slice(0, -1).concat([[overall(to, e), overall(to, e)]], F.weeks.map(function (w) { return [w.engines[e].low, w.engines[e].high]; }))}; });
    ENG.forEach(function (e) { lines.push({name: eng(e), color: COLOR[e], dash: 1, dim: !on(e), after: weeks.length - 1, values: gap.slice(0, -1).concat([overall(to, e)], F.weeks.map(function (w) { return w.engines[e].p; }))}); });
    var view1 = UI.eng ? end.engines[UI.eng] : Z, tops = [].concat.apply([], lines.map(function (l) { return l.values; })).concat([].concat.apply([], F.weeks.map(function (w) { return ENG.map(function (e) { return on(e) ? w.engines[e].high : 0; }); })));
    var marks = [];
    events().forEach(function (e) { var last = marks[marks.length - 1]; if (e.kind === "exp") return; if (last && last.ts === e.ts) last.text += ", " + e.text; else marks.push({ts: e.ts, text: e.text, icon: GLYPH[e.kind]}); });
    var share = '<section class="card share" aria-label="Correct answers by assistant"><div class="plot"><div class="bar-row" style="margin-bottom:14px"><div><div class="muted">Answers that cite the site with the right facts</div><div class="row" style="margin-top:2px"><span class="big">' + pc(overall(to, UI.eng)) + "%</span>" + delta(overall(to, UI.eng) - overall(from, UI.eng), " points") + '</div></div><div class="next"><div class="muted">By ' + W.label(end.iso) + '</div><div class="row" style="margin-top:2px"><span class="big">' + pc(view1.p) + '%</span><span class="muted">' + pc(view1.low) + " to " + pc(view1.high) + '%</span></div></div>' +
      (fixes.length ? '<div class="end">' + seg([["plan", "With the plan"], ["none", "No changes"]], plan ? "plan" : "none", "ahead", "Forecast") + "</div>" : "") + "</div>" +
      chart({h: 292, weeks: weeks.concat(F.weeks), from: weeks.length - 1, bands: bands, band: UI.eng ? bands[0].values.map(function (v, i) { return i < weeks.length ? null : v; }) : null, lines: lines, max: ceiling(tops), marks: marks, label: "Share of correct answers by week: " + ENG.map(function (e) { return eng(e) + " " + pc(overall(to, e)) + "%"; }).join(", ") + ". Forecast for " + W.label(end.iso) + ": " + pc(Z.low) + " to " + pc(Z.high) + "%"}) +
      (rec.made ? '<div class="row graded">' + badge(rec.landed + " of " + rec.made + " past forecasts landed", rec.landed >= 0.85 * rec.made ? "good" : "warn", "target") + (rec.last ? '<span class="muted small">' + W.label(to.iso) + ": forecast " + pc(rec.last.low) + " to " + pc(rec.last.high) + "%, came in at " + pc(rec.last.real) + "%</span>" : "") + "</div>" : "") + '</div><div class="tiles">' + ENG.map(function (e) {
        return '<button type="button" class="stat" style="--c:' + COLOR[e] + '" data-f="e' + e + '" data-do="engine:' + e + '" aria-pressed="' + (UI.eng === e) + '"><span class="label"><i class="dot"></i>' + eng(e) + '</span><span class="val">' + pc(overall(to, e)) + "%" + delta(overall(to, e) - overall(from, e)) + "</span></button>";
      }).join("") + "</div></section>";
    var tasks = todo(), p = W.plan(S.hours), ids = planned(p), won = [].concat.apply([], p.steps.map(function (s) { return s.cells; }));
    var hero = '<section class="card hero"><div class="row">' + badge("Best next " + plural(S.hours, "hour")) + '</div><p class="big">' + (p.gain >= 0.5 ? "+" + num(p.gain) + " <small>correct answers a month</small>" : "All won <small>nothing left to win in this time</small>") + '</p><ul class="plain" style="margin:16px 0 20px">' + ids.slice(0, 3).map(function (i) { return "<li>" + ic(W.FX[i].ticket ? "ticket" : "wrench") + '<span class="grow">' + esc(W.FX[i].title) + "</span></li>"; }).join("") + '</ul><div class="row" style="margin-top:auto">' + btn("Open the plan", "go:fixes", {after: "arrow-right"}) + (won.length ? '<span class="small muted">' + plural(won.length, "answer") + " won back</span>" : "") + "</div></section>";
    var now = W.findings(), health = healthScore(now), sevs = ["high", "medium", "low"].map(function (s) { return [s, now.filter(function (f) { return f.severity === s; }).length]; });
    var src = W.cited(to).slice(0, 5), most = src.length ? src[0].runs : 1;
    return head("Overview", esc(D.brand) + ", week of " + W.label(to.iso), seg([["5", "5 weeks"], ["8", "8 weeks"], ["all", "All"]], UI.span, "span", "Period")) + share +
      '<div class="grid g-hero">' + card("Needs you", "list-checks", tasks.length ? '<div class="list">' + tasks.slice(0, 5).join("") + "</div>" : empty("Nothing needs you."), {flush: 1, n: tasks.length || undefined}) + hero + "</div>" +
      '<div class="grid g3">' + [["Correct answers a month", num(month), delta0(month - was)], ["Wrong or outdated", pc(wrong / runs) + "%", badge(wrong + " of " + runs, wrong ? "bad" : "good")], ["Fixes shipped", String(D.fixes.filter(function (f) { return S.fix[f.id].shipped; }).length), badge("of " + D.fixes.length)]].map(function (k) { return '<section class="card"><div class="muted">' + k[0] + '</div><div class="row" style="justify-content:space-between;margin-top:4px"><span class="big">' + k[1] + "</span>" + k[2] + "</div></section>"; }).join("") + "</div>" +
      '<div class="grid g3" style="align-items:stretch">' + card("Really changed", "trending-up", moved.length ? '<ul class="plain">' + moved.slice(0, 5).map(function (c) { return '<li><i class="dot" style="--c:' + COLOR[G.e[c]] + ';margin-top:6px"></i><div class="grow"><a href="' + link(c) + '">' + esc(Q[G.q[c]].short) + '</a><div class="sub">' + eng(G.e[c]) + "</div></div>" + delta(m.cells[c].delta) + "</li>"; }).join("") + "</ul>" : empty("Only noise in these weeks.", "activity"), {n: moved.length || undefined, end: '<a class="small" href="#answers">All answers</a>'}) +
      card("Site health", "heart-pulse", '<div class="row" style="gap:22px;flex-wrap:nowrap">' + ring(health, "of 100") + '<ul class="plain" style="flex:1">' + sevs.map(function (s) { return '<li style="align-items:center"><span class="grow">' + cap(s[0]) + "</span>" + badge(String(s[1]), s[1] ? {high: "bad", medium: "warn", low: ""}[s[0]] : "good") + "</li>"; }).join("") + "</ul></div>" + '<p class="muted small" style="margin-top:14px">' + D.health + " at the first audit</p>", {end: '<a class="small" href="#issues">Issues</a>'}) +
      card("Most cited", "link-2", '<ul class="plain">' + src.map(function (s) { return '<li><div class="grow"><a class="path" href="#sources/' + encodeURIComponent(s.url) + '">' + esc(ours(s.url) ? s.url.slice(D.origin.length) || "/" : bare(s.url)) + '</a><div style="margin-top:6px">' + meter(ours(s.url) ? s.runs / most : 0, 0, ours(s.url) ? 0 : s.runs / most) + '</div></div><span class="num">' + s.runs + "</span></li>"; }).join("") + '</ul><div class="legend" style="margin-top:14px"><span><i style="--c:var(--a2)"></i>Our site</span><span><i style="--c:#b9c2ae"></i>Others</span></div>', {end: '<a class="small" href="#sources">Sources</a>'}) + "</div>";
  }
  function delta0(x) { return Math.abs(x) < 0.5 ? badge("No change") : badge((x > 0 ? "+" : "−") + num(Math.abs(x)), x > 0 ? "good" : "bad", x > 0 ? "arrow-up-right" : "arrow-down-right"); }

  /* ---------- answers ---------- */
  var ANSWER_TABS = [["answers", "Questions"], ["sources", "Sources"], ["facts", "Facts"]];
  function vAnswers(arg) {
    var r = range(), m = G.movement(W.weeks(), W.site(), r.a, r.b), sel = CELLS.indexOf(arg.replace("/", "|")) >= 0 ? arg.replace("/", "|") : null, on = sel || "q2|google_aio";
    var real = CELLS.filter(function (c) { return m.cells[c].real; }).length, now = overall(r.to), was = overall(r.from);
    var rows = D.questions.map(function (q) {
      return '<tr><th scope="row">' + esc(q.text) + "<span>" + num(W.S().asks[q.id]) + " a month</span></th>" + ENG.map(function (e) {
        var c = q.id + "|" + e, d = W.read(c, r.to), mv = m.cells[c], cited = d.cited / d.n, wrong = d.wrong / d.n;
        var say = d.wrong ? d.wrong + " of " + d.n + " wrong" : cited < 0.5 ? (d.mentioned >= d.absent ? "Named, no link" : "Not mentioned") : "";
        return '<td><button type="button" class="cell' + (mv.real ? " isreal" : "") + (wrong > cited ? " wrong" : cited ? "" : " none") + '" style="--p:' + pc(cited) + "%;--w:" + pc(wrong) + '%" data-f="' + c + '" data-do="cell:' + c + '" aria-pressed="' + (c === on) + '" aria-label="' + esc(q.text + " " + eng(e) + ": correct in " + pc(cited) + " percent, " + pts(mv.delta) + " points, " + (mv.real ? "a real change" : "within the noise") + (say ? ", " + say : "")) + '">' +
          "<em>" + eng(e) + '</em><span class="top"><b>' + pc(cited) + "%</b>" + (mv.real ? badge(pts(mv.delta), mv.delta > 0 ? "good" : "bad") : '<span class="d">' + pts(mv.delta) + "</span>") + "</span>" + meter(cited, wrong) + (say ? "<small>" + say + "</small>" : "") + "</button></td>";
      }).join("") + "</tr>";
    }).join("");
    return head("Answers", pc(now) + "% correct, " + (pc(now) === pc(was) ? "unchanged since " : (now > was ? "up" : "down") + " from " + pc(was) + "% on ") + W.label(r.from.iso), tabs(ANSWER_TABS, "answers", "Answers")) + picker(r) +
      '<div class="split' + (sel ? " show" : "") + '">' + card("Questions", "message-square-quote", '<div class="matrix-wrap"><table class="matrix' + (UI.real ? " dim" : "") + '"><colgroup><col class="q"><col span="4"></colgroup><thead><tr><th scope="col"><span class="skip">Question</span></th>' + ENG.map(function (e) {
        var band = pc(1.96 * Math.sqrt(2 * 0.25 * m.phi[e] / r.to.cells[CELLS[0]][1]));
        return '<th scope="col" title="How far an even answer moves between two weeks in which nothing changed, 95% of the time"><b>' + eng(e) + "</b>noise ±" + band + "</th>";
      }).join("") + "</tr></thead><tbody>" + rows + '</tbody></table><div class="legend" style="padding:10px 6px 4px"><span><i class="box" style="--c:#84cc16"></i>Cites the site, facts right</span><span><i class="box" style="--c:#e5496c"></i>Wrong or outdated</span><span>' + badge("+40", "good", "arrow-up-right") + "Real change</span><span>+15 is within the noise</span></div></div>",
        {flush: 1, n: plural(real, "real change"), end: '<label class="switch"><input type="checkbox" role="switch" data-on="real" data-f="real"' + (UI.real ? " checked" : "") + ">Real only</label>" + btn("CSV", "csv", {sm: 1, icon: "download"})}) + evidence(on, r, m) + "</div>";
  }
  function quote(a) {
    var t = esc(a.entry.text).replace(new RegExp("\\b" + D.brand + "\\b", "g"), "<mark>$&</mark>");
    a.wrong.forEach(function (w) {
      var type = REG[w.fact].type, rx = new RegExp((type === "money" ? "\\$" : "\\b") + String(w.said).replace(/[^\w ]/g, "\\$&") + "\\b(?!\\d)", "g");
      t = t.replace(rx, function (x) { return '<mark class="x">' + x + "</mark>"; });
    });
    return t;
  }
  var VERDICT = {cited: ["Correct", "good", "check"], wrong: ["Wrong", "bad", "x"], mentioned: ["Named, no link", "warn", "minus"], absent: ["Not mentioned", "", "minus"]};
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
      return "<li>" + tile(here ? "circle-x" : "hourglass", here ? "bad" : "warn") + '<div class="grow"><b>' + esc(x.title) + '</b><div class="sub">' + pageLink(x.path) + (here ? "" : ". " + eng(e) + " re-reads by " + W.label(W.isoOf(due)) + ".") + "</div></div>" +
        (fx ? '<a class="btn sm" href="#fixes/' + fx.id + '">' + (here ? (fx.ticket ? (s.assignee ? "With " + esc(s.assignee.split(" ")[0]) : "Ticket") : "Fix") : "Fixed") + "</a>" : "") + "</li>";
    }).join("");
    var marks = D.fixes.filter(function (f) { return S.fix[f.id].shipped && G.relevant(c, f.clears).length; }).map(function (f) { return {ts: noon(S.fix[f.id].ts), text: "Shipped: " + f.title}; });
    return panel("Evidence", "answers", titled(esc(q.text)) + '<div class="row">' + '<span class="badge accent"><i class="dot" style="--c:' + COLOR[e] + '"></i>' + eng(e) + "</span>" + badge(W.label(r.to.iso)) + badge("Asked " + d.n + " times") + '</div><div class="row" style="gap:12px"><span class="big">' + pc(d.cited / d.n) + "%</span>" + (mv.real ? delta(mv.delta, " points") : "") + '<span class="muted small">likely ' + pc(ci[0]) + "% to " + pc(ci[1]) + "%</span></div><p>" + moved + "</p>" +
      chart({h: 150, weeks: all, on: [r.from.iso, r.to.iso], marks: marks, bandColor: COLOR[e], label: "Share of correct answers by week, now " + pc(d.cited / d.n) + "%", band: all.map(function (w) { return ENGINE.interval(w.cells[c][0], w.cells[c][1], phi); }), lines: [{name: "Correct", values: all.map(function (w) { return w.cells[c][0] / w.cells[c][1]; }), color: COLOR[e]}]}),
      (why ? '<section><h3>Why it is lost</h3><ul class="plain">' + why + "</ul></section>" : "") +
      "<section><h3>What it said</h3>" + d.answers.map(function (a) {
        var v = VERDICT[a.status];
        return '<div class="said"><div class="row">' + badge(v[0], v[1], v[2]) + '<span class="muted small end num">' + a.n + " of " + d.n + "</span></div><p>" + quote(a) + "</p>" + a.entry.citations.map(function (u) { return '<div class="src">' + ic("link-2") + (ours(u) ? pageLink(u.slice(D.origin.length) || "/") : '<a class="path" href="#sources/' + encodeURIComponent(u) + '">' + esc(bare(u)) + "</a>") + "</div>"; }).join("") +
          (a.wrong.length ? '<p class="small">Should be ' + list(a.wrong.map(function (w) { return '<a href="#facts/' + w.fact + '">' + esc(show(w.fact, w.site)) + "</a>"; })) + "</p>" : "") + "</div>";
      }).join("") + "</section>");
  }

  /* ---------- sources ---------- */
  function kindOf(u) { return ours(u) ? "Our site" : (D.sources[u] || [])[1] === "competitor" ? "Competitor" : "Independent"; }
  function kindBadge(u) { var k = kindOf(u); return badge(k, k === "Our site" ? "accent" : k === "Competitor" ? "warn" : ""); }
  function vSources(arg) {
    var all = W.cited(W.last()), sel = arg ? W.decode(arg) : null, S = W.S();
    var on = all.filter(function (s) { return s.url === sel; })[0] || all.filter(function (s) { return !ours(s.url); })[0], total = CELLS.length * W.read(CELLS[0], W.last()).n, most = all.length ? all[0].runs : 1;
    var shown = all.filter(function (s) { return UI.kind === "all" || (UI.kind === "ours") === ours(s.url); });
    var body = shown.map(function (s) {
      var bad = !ours(s.url) && W.wrongAt(s.url).length, cor = S.corr[s.url];
      return '<tr class="' + (s === on ? "on" : "") + '"><td><button type="button" class="rowbtn" data-f="' + esc(s.url) + '" data-do="go:sources/' + encodeURIComponent(s.url) + '">' + soft(ours(s.url) ? s.url.slice(D.origin.length) || "/" : bare(s.url)) + '</button><span class="sub">' + esc(uniq(Object.keys(s.by).map(function (c) { return Q[G.q[c]].short; })).join(", ")) + '</span></td><td class="hide-s">' + kindBadge(s.url) + '</td><td style="width:22%"><div class="row" style="flex-wrap:nowrap"><span style="flex:1">' + meter(ours(s.url) ? s.runs / most : 0, 0, ours(s.url) ? 0 : s.runs / most) + '</span><span class="num" style="min-width:24px;text-align:right">' + s.runs + "</span></div></td><td>" +
        (cor ? (cor.status === "sent" ? badge("Correction sent", "warn", "send") : badge("Corrected", "good", "check")) : bad ? badge(plural(bad, "wrong fact"), "bad") : "") + "</td></tr>";
    }).join("");
    return head("Answers", "Pages cited in " + num(total) + " answers this week", tabs(ANSWER_TABS, "sources", "Answers")) +
      '<div class="split' + (sel ? " show" : "") + '">' + card("Sources", "link-2", '<div class="scroll"><table class="t srcs"><thead><tr><th>Page</th><th class="hide-s">Kind</th><th>Answers</th><th></th></tr></thead><tbody>' + body + "</tbody></table></div>", {flush: 1, n: shown.length, end: seg([["all", "All"], ["theirs", "Other sites"], ["ours", "Our site"]], UI.kind, "kind", "Show")}) + (on ? source(on) : "") + "</div>";
  }
  function source(s) {
    var S = W.S(), qs = uniq(Object.keys(s.by).map(function (c) { return G.q[c]; })), h = "";
    var top = titled('<span class="path">' + esc(bare(s.url)) + "</span>") + '<div class="row">' + kindBadge(s.url) + badge(plural(s.runs, "answer")) + "</div>";
    if (ours(s.url)) return panel("Source", "sources", top, '<section><h3>Cited by</h3><ul class="plain">' + Object.keys(s.by).map(function (c) { return '<li><i class="dot" style="--c:' + COLOR[G.e[c]] + ';margin-top:6px"></i><a class="grow" href="' + link(c) + '">' + esc(nameOf(c)) + '</a><span class="num">' + s.by[c] + "</span></li>"; }).join("") + '</ul><a class="btn sm" style="justify-self:start" href="#page' + esc(s.url.slice(D.origin.length) || "/") + '">Open the page' + ic("arrow-right") + "</a></section>");
    var wrong = W.wrongAt(s.url), cor = S.corr[s.url];
    if (wrong.length || cor) {
      h += "<section><h3>Wrong facts</h3>" + (wrong.length ? '<ul class="plain">' + wrong.map(function (x) { return '<li><div class="grow">' + esc(REG[x.fact].label) + '<div class="row" style="margin-top:4px"><mark class="x">' + esc(show(x.fact, x.value)) + "</mark>" + ic("arrow-right") + '<a href="#facts/' + x.fact + '">' + esc(show(x.fact, S.facts[x.fact])) + "</a></div></div></li>"; }).join("") + "</ul>" : "<div>" + badge("Corrected " + (cor.seen || ""), "good", "check") + "</div>");
      if (wrong.length) h += cor && cor.status === "sent" ? "<div>" + badge("Correction sent " + cor.at + " by " + first(cor.by), "warn", "send") + "</div>" : "<details><summary>Correction request</summary><pre>" + esc(letter(s.url, wrong)) + "</pre></details><div>" + btn("Send correction", "correct:" + s.url, {main: 1, icon: "send", off: may("correction") ? "" : "Only the SEO lead sends corrections"}) + "</div>";
      h += "</section>";
    }
    qs.forEach(function (q) {
      var g = D.gaps[q], theirs = g && g.theirs[s.url];
      if (!theirs) return;
      function yn(v) { return '<span class="badge ' + (v ? "good" : "") + '">' + ic(v ? "check" : "minus") + (v ? "Yes" : "No") + "</span>"; }
      h += "<section><h3>" + esc(Q[q].text) + '</h3><table class="tight"><thead><tr><th style="padding-left:0"></th><th>This page</th><th style="white-space:normal">' + (g.page ? pageLink(g.page) : "Ours") + "</th></tr></thead><tbody>" + D.features.map(function (f) {
        return '<tr><td style="padding-left:0">' + esc(f[1]) + "</td><td>" + yn(theirs[f[0]]) + "</td><td>" + (g.ours ? yn(g.ours[f[0]]) : badge("No page")) + "</td></tr>";
      }).join("") + "</tbody></table>" + (function () {
        var f = D.fixes.filter(function (x) { return x.ticket && !S.fix[x.id].shipped && CELLS.some(function (c) { return G.q[c] === q && x.clears.some(function (k) { return D.panel.bases[c].indexOf(k) >= 0; }); }); })[0];
        return f ? '<a href="#fixes/' + f.id + '">' + esc(f.title) + "</a>" : "";
      })() + "</section>";
    });
    return panel("Source", "sources", top, h);
  }
  function letter(url, wrong) {
    var S = W.S(), one = wrong.length === 1;
    return "Subject: Correction for " + bare(url) + "\n\nHello,\n\nYour page about " + D.brand + " has " + (one ? "a detail that is" : "details that are") + " out of date:\n\n" + wrong.map(function (x) {
      return "- It says " + show(x.fact, x.value) + " for " + REG[x.fact].label + ". The current value is " + show(x.fact, S.facts[x.fact]) + ": " + D.origin + REG[x.fact].page;
    }).join("\n") + "\n\nCould you update it? We can confirm anything you need.\n\n" + D.brand + "\nhttps://" + D.domain + "\n";
  }

  /* ---------- facts ---------- */
  var FACT_ICON = {money: "tag", days: "clock", year: "calendar-days"};
  function vFacts(arg) {
    var S = W.S(), on = REG[arg] ? arg : "soc2", off = 0;
    var cards = D.registry.map(function (f) {
      var st = W.statements(f.id), said = W.said(f.id), n = said.right + said.wrongRuns, bad = 0;
      function where(label, own) { var l = st.filter(function (s) { return !!s.ours === own; }), b = l.filter(function (s) { return s.value !== S.facts[f.id]; }).length; bad += b; return "<div>" + label + '<b class="' + (b ? "bad" : "") + '">' + (!l.length ? "None" : b ? b + " of " + l.length + " wrong" : l.length + " right") + "</b></div>"; }
      var h = '<div class="three">' + where("On the site", true) + where("Elsewhere", false) + '<div>In answers<b class="' + (said.wrongRuns ? "bad" : "") + '">' + (!n ? "Never said" : said.wrongRuns ? said.wrongRuns + " of " + n + " wrong" : n + " right") + "</b></div></div>";
      bad += said.wrongRuns; if (bad) off++;
      return '<button type="button" class="card fact" data-f="' + f.id + '" data-do="go:facts/' + f.id + '" aria-pressed="' + (f.id === on) + '"><div class="row" style="flex-wrap:nowrap;align-items:flex-start">' + tile(FACT_ICON[f.type] || (f.id === "soc2" ? "shield-check" : "globe"), bad ? "bad" : "good") + '<div style="flex:1"><span class="muted">' + esc(f.label) + '</span><div class="big">' + esc(show(f.id, S.facts[f.id])) + "</div></div>" + (S.proposed[f.id] ? badge(show(f.id, S.proposed[f.id].value) + " proposed", "warn") : "") + "</div>" + h + "</button>";
    }).join("");
    return head("Answers", off ? plural(off, "fact is", "facts are") + " stated wrong somewhere" : "Every statement matches", tabs(ANSWER_TABS, "facts", "Answers")) + '<div class="split' + (REG[arg] ? " show" : "") + '"><div class="facts">' + cards + "</div>" + fact(on) + "</div>";
  }
  function fact(id) {
    var S = W.S(), f = REG[id], v = S.facts[id], p = S.proposed[id], said = W.said(id), st = W.statements(id), can = may("fact"), form;
    var no = can ? "" : "Only the SEO lead and the client change facts";
    if (p) {
      form = '<div class="well"><p>' + esc(first(p.by)) + " proposes <b>" + esc(show(id, p.value)) + '</b></p><div class="row" style="margin-top:12px">' + btn("Confirm", "confirm:" + id, {main: 1, sm: 1, icon: "check", off: no || (p.by === S.as ? "A second person confirms a new value" : "")}) + btn("Withdraw", "withdraw:" + id, {sm: 1, off: no}) + "</div>" + (p.by === S.as ? '<p class="small muted" style="margin-top:10px">Someone else confirms it.</p>' : "") + "</div>";
    } else {
      var input = f.type === "choice" ? '<select class="field" id="newval" aria-label="New value">' + f.choices.map(function (c) { return "<option" + (c === v ? " selected" : "") + ">" + esc(c) + "</option>"; }).join("") + "</select>" : '<input class="field" id="newval" type="number" aria-label="New value" value="' + esc(v) + '" style="width:120px">';
      form = '<form class="row" data-form="propose:' + id + '">' + input + '<button class="btn" type="submit"' + (no ? ' aria-disabled="true" title="' + no + '"' : "") + ">Propose</button></form>";
    }
    return panel("Fact", "facts", titled(esc(f.label)) + '<p class="big">' + esc(show(id, v)) + "</p>" + form,
      (said.wrong.length ? '<section><h3>Wrong in answers</h3><ul class="plain">' + said.wrong.map(function (x) {
        return "<li>" + badge(x.runs + "×", "bad") + '<div class="grow"><mark class="x">' + esc(show(id, x.value)) + '</mark><div class="sub">' + uniq(x.cells).map(function (c) { return '<a href="' + link(c) + '">' + esc(nameOf(c)) + "</a>"; }).join("; ") +
          (x.from.length ? "<br>from " + x.from.map(function (u) { return u[0] === "/" ? pageLink(u) : '<a class="path" href="#sources/' + encodeURIComponent(u) + '">' + esc(bare(u)) + "</a>"; }).join(", ") : "") + "</div></div></li>";
      }).join("") + "</ul></section>" : "") +
      "<section><h3>Stated on</h3>" + (st.length ? '<ul class="plain">' + st.slice().sort(function (a, b) { return (a.value === v) - (b.value === v); }).map(function (s) {
        return "<li>" + tile(s.value === v ? "check" : "x", s.value === v ? "good" : "bad") + '<div class="grow">' + (s.ours ? pageLink(s.where) : '<a class="path" href="#sources/' + encodeURIComponent(s.where) + '">' + esc(bare(s.where)) + "</a>") + '<div class="sub">' + esc(show(id, s.value)) + ", " + esc(s.part) + "</div></div></li>";
      }).join("") + "</ul>" : '<p class="muted">Nowhere.</p>') + "</section>");
  }

  /* ---------- site ---------- */
  var SITE_TABS = [["site", "Pages"], ["issues", "Issues"], ["files", "Files"], ["crawls", "Crawls"]], SEV = {high: "bad", medium: "warn", low: ""};
  function siteHead(on) { return head("Site", esc(D.domain) + ", read " + crawledAt(), tabs(SITE_TABS, on, "Site")); }
  function sev(s) { return badge(cap(s), SEV[s]); }
  function crawledAt() { return D.crawls[0].at.split(" ").slice(0, 3).join(" "); }
  function table(headers, rows, cls) { return '<div class="scroll"><table class="t ' + (cls || "") + '">' + (headers ? "<thead><tr>" + headers.map(function (h) { return h[0] === "#" ? '<th class="r">' + h.slice(1) + "</th>" : "<th>" + h + "</th>"; }).join("") + "</tr></thead>" : "") + "<tbody>" + rows + "</tbody></table></div>"; }
  function vSite(arg) {
    var path = D.pages[arg] ? arg : "/pricing", now = W.findings(), by = {}, groups = {};
    now.forEach(function (f) { by[f.path] = (by[f.path] || 0) + 1; });
    Object.keys(D.pages).sort().forEach(function (p) { var g = "/" + (p.split("/")[1] || ""), k = Object.keys(D.pages).filter(function (x) { return x.indexOf(g + "/") === 0; }).length ? g : "Other"; (groups[p === "/" ? "Other" : k] = groups[p === "/" ? "Other" : k] || []).push(p); });
    var tree = Object.keys(groups).sort(function (a, b) { return (a === "Other") - (b === "Other") || (a < b ? -1 : 1); }).map(function (g) {
      return "<h3>" + (g === "Other" ? "Top level" : esc(g)) + "</h3>" + groups[g].map(function (p) { return '<a href="#page' + esc(p) + '" data-f="' + esc(p) + '"' + (p === path ? ' aria-current="page"' : "") + "><span>" + esc(p) + "</span>" + (by[p] ? '<span class="badge bad" title="' + plural(by[p], "issue") + '">' + by[p] + "</span>" : "") + "</a>"; }).join("");
    }).join("");
    return siteHead("site") + '<div class="grid g-nav paged ' + (D.pages[arg] ? "one" : "all") + '"><nav class="card tree pages" aria-label="Pages">' + tree + '</nav><div class="stack">' + page(path, now.filter(function (f) { return f.path === path; })) + "</div></div>";
  }
  function issueRow(f) {
    var fx = fixesFor(f.rule + ":" + f.path)[0];
    return '<div><div class="grow"><b>' + esc(D.rules[f.rule].title) + '</b><span class="sub">' + esc(f.evidence) + "</span></div>" + sev(f.severity) + (fx ? '<a class="btn sm" href="#fixes/' + fx.id + '">' + (fx.ticket ? "Ticket" : "Fix") + "</a>" : "") + "</div>";
  }
  function page(path, found) {
    var p = D.pages[path], S = W.S(), since = D.fixes.filter(function (f) { var s = S.fix[f.id]; return s.shipped && !D.state[f.id].shipped && (f.target === path || f.clears.some(function (k) { return k.slice(k.indexOf(":") + 1) === path; })); });
    var h = '<a class="btn sm back" href="#site">' + ic("arrow-left") + 'All pages</a><section class="card"><div class="bar-row">' + tile("file-text", "accent") + '<h2 class="path" style="font-size:18px">' + esc(path) + '</h2><div class="end row">' + (p.status === 200 ? badge("HTTP 200", "good") : badge("HTTP " + p.status, "bad")) + badge(found.length ? plural(found.length, "issue") : "No issues", found.length ? "bad" : "good") + "</div></div>" +
      (since.length ? '<p class="muted" style="margin-top:12px">Shipped since: ' + since.map(function (f) { return '<a href="#fixes/' + f.id + '">' + esc(f.title) + "</a>"; }).join(", ") + "</p>" : "") + (p.chain && p.chain.length ? '<p style="margin-top:12px">Redirects: ' + p.chain.concat([p.final]).map(function (x) { return pageLink(x); }).join(" → ") + "</p>" : "") + "</section>";
    if (found.length) h += card("Issues", "triangle-alert", '<div class="list">' + found.map(issueRow).join("") + "</div>", {flush: 1, n: found.length});
    if (p.status !== 200) return h + card("Linked from", "link-2", '<ul class="plain">' + (p.inlinks || []).map(function (x) { return "<li>" + pageLink(x) + "</li>"; }).join("") + "</ul>");
    var t = p.title || "(no title)", d = p.desc || p.lead || "", noidx = (p.robots || "").indexOf("noindex") >= 0, canon = p.canonical && p.canonical !== D.origin + path;
    h += card("Search result", "search", '<div class="serp"><div class="small muted">' + esc(D.domain + (path === "/" ? "" : path.replace(/\/$/, "").replace(/\//g, " › "))) + '</div><div class="t1">' + esc(t.length > 60 ? t.slice(0, 59) + "…" : t) + "</div><div>" + esc(d.length > 158 ? d.slice(0, 157) + "…" : d) + "</div></div>", {end: p.desc ? "" : badge("No description", "warn")}) +
      card("Who can read it", "bot", table(["Crawler", "Allowed", "Indexable", "#Words"], D.bots.map(function (b) {
        var ok = D.robots.bots[b];
        return "<tr><td>" + esc(b) + "</td><td>" + (ok ? badge("Yes", "good", "check") : badge("No", "bad", "x")) + "</td><td>" + (!ok ? "" : noidx ? badge("Noindex", "bad") : canon ? badge("Canonical elsewhere", "bad") : badge("Yes", "good", "check")) + '</td><td class="r">' + (ok ? num(p.words) : "") + "</td></tr>";
      }).join(""), "tight"), {flush: 1}) +
      '<div class="grid g2">' + card("Head", "code", '<dl class="kv"><dt>Title</dt><dd>' + esc(p.title || "None") + "</dd><dt>Description</dt><dd>" + esc(p.desc || "None") + "</dd><dt>Robots</dt><dd>" + esc(p.robots || "None") + "</dd><dt>Canonical</dt><dd>" + esc(p.canonical || "None") + "</dd><dt>H1</dt><dd>" + ((p.h1 || []).map(esc).join("<br>") || "None") +
        "</dd><dt>hreflang</dt><dd>" + ((p.hreflang || []).map(function (x) { return esc(x[0] + " " + x[1].replace(D.origin, "")); }).join("<br>") || "None") + "</dd><dt>Weight</dt><dd>" + (p.page_bytes >= 1e5 ? (p.page_bytes / 1e6).toFixed(2) + " MB" : Math.max(1, Math.round((p.page_bytes || 0) / 1e3)) + " KB") + "</dd></dl>") +
      card("Structured data", "network", (p.jsonld || []).map(function (j) { return (j.problems.length ? '<p class="fail" style="margin-bottom:8px">' + esc(j.problems.join("; ")) + "</p>" : "") + "<pre>" + esc(pretty(j.raw)) + "</pre>"; }).join("") || '<p class="muted">None.</p>') + "</div>" +
      ((p.imgs || []).length ? card("Images", "image", table(["File", "#MB", "Loading", "Size", "Alt"], p.imgs.map(function (i) {
        return '<tr><td class="path">' + esc(i.src) + '</td><td class="r">' + (i.bytes / 1e6).toFixed(2) + "</td><td>" + cap(esc(i.loading || "eager")) + '</td><td class="nw">' + (i.width ? i.width + " × " + i.height : badge("Missing", "bad")) + "</td><td>" + (i.alt ? esc(i.alt) : badge("Missing", "bad")) + "</td></tr>";
      }).join("")), {flush: 1}) : "");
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
    function rows(gs, fixed) {
      return '<div class="list">' + gs.map(function (g) {
        return '<div class="iss">' + tile(fixed ? "check" : "triangle-alert", fixed ? "good" : SEV[g.severity]) + '<div class="grow"><b title="' + esc(D.rules[g.rule].why) + '">' + esc(D.rules[g.rule].title) + "</b>" + g.items.map(function (f) { return '<span class="sub">' + pageLink(f.path) + " " + esc(f.evidence) + "</span>"; }).join("") + "</div>" + (fixed ? "" : sev(g.severity)) + fixLinks(g.items) + "</div>";
      }).join("") + "</div>";
    }
    function fixLinks(items) { var ids = {}; items.forEach(function (f) { fixesFor(f.rule + ":" + f.path).forEach(function (x) { ids[x.id] = x; }); }); return Object.keys(ids).map(function (k) { return '<a class="btn sm" href="#fixes/' + k + '">' + (W.S().fix[k].shipped ? "Shipped" : ids[k].ticket ? "Ticket" : "Fix") + "</a>"; }).join(""); }
    var gs = group(now), shown = gs.filter(function (g) { return UI.sev === "all" || g.severity === UI.sev; }), health = healthScore(now), hist = healthWeeks();
    return siteHead("issues") + '<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))"><section class="card row" style="gap:26px;flex-wrap:nowrap">' + ring(health, "of 100") + '<div><div class="muted">Site health</div><div class="row" style="margin-top:8px">' + badge((health >= D.health ? "+" : "−") + Math.abs(health - D.health) + " since the first audit", health > D.health ? "good" : "") + '</div></div></section><section class="card" style="padding-bottom:12px"><div class="muted" style="margin-bottom:6px">Health by crawl</div>' + chart({h: 112, weeks: hist, unit: "", lines: [{name: "Health", values: hist.map(function (x) { return x.v; }), color: "var(--c1)", area: 1}], label: "Site health by crawl, now " + health}) + "</section></div>" +
      card("Open issues", "triangle-alert", shown.length ? rows(shown) : empty("Nothing open."), {flush: 1, n: now.length, end: seg([["all", "All"], ["high", "High"], ["medium", "Medium"], ["low", "Low"]], UI.sev, "sev", "Severity")}) +
      (done.length ? card("Fixed", "circle-check", rows(group(done), 1), {flush: 1, n: done.length}) : "");
  }
  function healthWeeks() {
    var seen = {}, out = [];
    W.site().slice(1).forEach(function (s) { var iso = W.isoOf(s.ts), x = {iso: iso, ts: s.ts, v: healthScore(W.findings(s.keys)) / 100}; if (seen[iso] === undefined) { seen[iso] = out.length; out.push(x); } else out[seen[iso]] = x; });
    return out;
  }
  function vFiles() {
    var open = W.open();
    return siteHead("files") + '<div class="grid g2">' + card("robots.txt", "bot", "<pre>" + esc(D.robots.text) + '</pre><ul class="plain" style="margin-top:16px">' + D.bots.map(function (b) { return '<li style="align-items:center"><span class="grow">' + esc(b) + "</span>" + (D.robots.bots[b] ? badge("May read the site", "good", "check") : badge("Blocked", "bad", "x")) + "</li>"; }).join("") + "</ul>") +
      card("llms.txt", "file-text", "<pre>" + esc(D.llms_txt) + "</pre>", {end: W.S().fix["F-llms"].shipped ? badge("Published", "good", "check") : badge("Not published", "warn")}) + "</div>" +
      card("sitemap.xml", "folder-tree", table(["Page", "Read as"], D.sitemap.map(function (p) {
        var g = D.pages[p], bad = open.indexOf("sitemap_entry:" + p) >= 0 || (g && (g.robots || "").indexOf("noindex") >= 0), what = !g ? "Not reached" : g.chain && g.chain.length ? "Redirects to " + g.final : (g.robots || "").indexOf("noindex") >= 0 ? "Noindex" : g.status === 200 ? "OK" : "HTTP " + g.status;
        return "<tr><td>" + pageLink(p) + "</td><td>" + badge(what, bad ? "bad" : "good") + "</td></tr>";
      }).join(""), "tight"), {flush: 1, n: D.sitemap.length});
  }
  function vCrawls() {
    var S = W.S(), all = S.crawls.slice().reverse().concat(D.crawls), names = {baseline: "First audit", weekly: "Weekly", verify: "After shipping", confirm: "Requested", manual: "Requested"};
    function what(keys, bad) { return keys.map(function (k) { var x = causeText(k); return '<span class="sub"><i class="dot" style="--c:var(--' + (bad ? "bad" : "good") + ');width:7px;height:7px;margin-right:7px"></i>' + esc(x.title) + " " + pageLink(x.path) + "</span>"; }).join(""); }
    return siteHead("crawls") + (D.alerts.length ? card("Alerts", "bell", '<div class="list">' + D.alerts.map(function (a) {
      return "<div>" + tile("triangle-alert", a.resolved ? "good" : "bad") + '<div class="grow"><b>' + esc(a.change) + '</b><span class="sub">Raised ' + esc(a.raised) + ", " + plural(a.at_risk, "answer") + " at risk</span></div>" + (a.resolved ? badge("Closed " + a.resolved.split(" ").pop(), "good", "check") : badge("Open", "bad")) + "</div>";
    }).join("") + "</div>", {flush: 1}) : "") + card("Crawls", "history", '<div class="list">' + all.map(function (c) {
      return '<div style="align-items:flex-start"><div style="width:44px;flex:none;text-align:center"><b class="num" style="font-size:20px;letter-spacing:-.02em">' + c.health + '</b><div class="small muted">health</div></div><div class="grow"><b>' + esc(c.at) + "</b>" + what(c["new"], 1) + (c.gone.length > 3 ? "<details><summary>" + c.gone.length + " cleared</summary>" + what(c.gone) + "</details>" : what(c.gone)) + '</div><div class="row">' + (c["new"].length ? badge(c["new"].length + " new", "bad") : "") + (c.gone.length ? badge(c.gone.length + " cleared", "good") : "") + '<span class="badge hide-s">' + esc(names[c.reason] || c.reason) + "</span></div></div>";
    }).join("") + "</div>", {flush: 1, n: all.length});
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
    var go = ready.length && may("ship") ? btn("Ship " + ready.length, "shipmany:" + ready.join(","), {main: 1, icon: "rocket"}) : mine.length ? btn("Approve " + mine.length, "approvemany:" + mine.join(","), {main: 1, icon: "check"}) : "";
    function seg(fixes, h, gain, cls) { return '<button type="button" class="' + cls + '" style="flex:' + h + ' 1 150px" data-do="go:fixes/' + fixes[0] + '" title="' + esc(fixes.map(function (i) { return W.FX[i].title; }).join("\n")) + '"><b>' + esc(fixes.map(function (i) { return W.FX[i].title; }).join(" + ")) + "</b><span>" + (gain ? "+" + num(gain) + " answers, " : "Site health, ") + hrs(h) + "</span></button>"; }
    return {go: go, sum: '<div class="big">' + (p.gain >= 0.5 ? "+" + num(p.gain) + ' <small class="muted">correct answers a month</small>' : '<span style="font-size:20px">No fix in this time wins answers</span>') + '</div><p class="muted">' + num(p.now) + " a month now" + (p.stuck.length ? "; " + plural(p.stuck.length, "answer") + " wait for an experiment" : "") + "</p>",
      track: p.steps.map(function (s) { return seg(s.fixes, s.hours, s.gain, "win"); }).join("") + p.rest.map(function (i) { return seg([i], W.FX[i].hours, 0, "rest"); }).join("") + (left > 0 ? '<div class="left" style="flex:' + left + ' 1 84px">' + hrs(left) + " free</div>" : "")};
  }
  var GROUPS = [["ready", "Ready to ship", "rocket"], ["wait", "Waiting", "hourglass"], ["tickets", "Tickets", "ticket"], ["rejected", "Rejected", "circle-x"], ["shipped", "Shipped", "circle-check"]];
  var FSTATE = {ready: "good", wait: "warn", tickets: "", rejected: "bad", shipped: "good"};
  function vFixes(arg) {
    var S = W.S(), by = {}, all = W.plan(400), o = planOut();
    D.fixes.forEach(function (f) { var k = stateOf(f).k; (by[k] = by[k] || []).push(f); });
    var on = W.FX[arg] || W.FX[planned(W.plan(S.hours))[0]] || (by.ready || by.wait || by.tickets || by.shipped)[0], mineN = D.fixes.filter(canApprove).length, done = (by.shipped || []).length;
    function row(f) {
      var st = stateOf(f), g = all.part[f.id];
      return '<button type="button" class="item" aria-pressed="' + (f === on) + '" data-f="' + f.id + '" data-do="go:fixes/' + f.id + '"><span class="grow"><b>' + esc(f.title) + '</b><span class="sub path">' + esc(f.target) + "</span></span>" + (g ? '<span class="badge accent" title="Correct answers a month this fix helps win back">+' + num(g) + "</span>" : "") + (st.k === "shipped" ? "" : '<span class="muted small num hide-s">' + hrs(f.hours) + "</span>") + badge(st.text, FSTATE[st.k]) + "</button>";
    }
    var groups = GROUPS.filter(function (g) { return by[g[0]] && (UI.list === "done") === (g[0] === "shipped"); });
    return head("Fixes", mineN ? mineN + (mineN > 1 ? " need" : " needs") + " your approval" : plural(D.fixes.length - done, "fix", "fixes") + " open", seg([["open", "Open"], ["done", "Shipped " + done]], UI.list, "list", "Show")) +
      '<section class="card plan" aria-label="Plan"><div><div class="lab"><label for="hours" class="muted">Hours you have</label><b id="hoursnow" class="num">' + S.hours + '</b></div><input type="range" id="hours" min="1" max="40" step="1" value="' + S.hours + '" style="--v:' + (S.hours - 1) / 0.39 + '%"></div><div id="plansum">' + o.sum + '</div><div id="plango">' + o.go + '</div><div class="track" id="plantrack">' + o.track + "</div></section>" +
      '<div class="split' + (W.FX[arg] ? " show" : "") + '"><div class="stack">' + (groups.map(function (g) {
        var l = by[g[0]].slice().sort(function (a, b) { return (all.part[b.id] || 0) - (all.part[a.id] || 0); });
        return card(g[1], g[2], '<div class="list">' + l.map(row).join("") + "</div>", {flush: 1, n: l.length});
      }).join("") || '<section class="card">' + empty("Every fix has shipped.") + "</section>") + "</div>" + fixPanel(on, all) + "</div>";
  }
  function fixPanel(f, all) {
    var S = W.S(), s = S.fix[f.id], st = stateOf(f), a = "", role = W.me().role;
    if (st.k === "rejected") a = "<p>" + esc(first(s.rejected.by)) + ": " + esc(s.rejected.reason) + "</p><div>" + btn("Reopen", "reopen:" + f.id, {icon: "undo-2", off: may("ship") ? "" : "Only the leads reopen fixes"}) + "</div>";
    else if (st.k === "shipped") a = '<p class="muted">' + esc(st.text) + (s.by && !f.ticket ? " by " + esc(first(s.by)) : "") + (s.verified ? ". Verified by crawl " + esc(s.verified) : "") + ".</p>";
    else if (f.ticket) a = '<label class="row">Assign to <select class="field" data-on="assign:' + f.id + '" data-f="assign"' + (may("assign") ? "" : " disabled") + ">" + ["", "Owen Park", "Rhea Malik"].map(function (n) { return '<option value="' + n + '"' + (s.assignee === n || (n && s.assignee && s.assignee.indexOf(n) === 0) ? " selected" : "") + ">" + (n || "Nobody") + "</option>"; }).join("") + "</select></label>";
    else {
      var why = st.lock ? st.lock + " is still measuring answers this would change" : !W.ready(f) ? st.text : may("ship") ? "" : "Only the leads ship";
      a = '<div class="row">' + (canApprove(f) ? btn("Approve", "approve:" + f.id, {main: 1, icon: "check"}) : "") + btn("Ship", "ship:" + f.id, {off: why, main: !canApprove(f), icon: "rocket"}) + btn("Test it", "go:experiments/new/" + f.id, {icon: "flask-conical"}) + "</div>" +
        '<ul class="plain">' + f.approvals.map(function (r) { var by = s.approved_by[r]; return '<li style="align-items:center"><span class="avatar" aria-hidden="true">' + (by ? initials(who(by)) : ic("circle-dashed")) + '</span><span class="grow">' + ROLE[r] + "</span>" + (by ? badge("Approved by " + first(by), "good", "check") : badge("Waiting", "warn")) + "</li>"; }).join("") + "</ul>" + (st.lock ? '<p class="small muted">' + esc(why) + ".</p>" : "") +
        (role === "seo" || role === "web" ? '<details><summary>Reject</summary><form class="row" style="margin-top:8px;flex-wrap:nowrap" data-form="reject:' + f.id + '"><input class="field" style="flex:1;min-width:0" type="text" id="reason" aria-label="Reason" placeholder="Reason" maxlength="200"><button class="btn" type="submit">Reject</button></form></details>' : "");
    }
    var wins = CELLS.filter(function (c) { return f.clears.some(function (k) { return D.panel.bases[c].indexOf(k) >= 0; }); }), extra = [];
    all.steps.forEach(function (x) { if (x.fixes.indexOf(f.id) >= 0) extra = x.fixes.filter(function (i) { return i !== f.id; }); });
    var dr = f.draft && f.draft.text ? f.draft : null;
    return panel("Fix", "fixes", titled(esc(f.title)) + '<div class="row">' + badge(st.text, FSTATE[st.k]) + badge(hrs(f.hours), "", "clock") + (all.part[f.id] ? badge("+" + num(all.part[f.id]) + " a month", "accent") : "") + "</div><p>" + pageLink(f.target) + "</p>" + a,
      "<section><h3>Now</h3><pre class=\"was\">" + esc(f.before || "Nothing") + "</pre><h3>" + (f.ticket ? "Done when" : "After") + "</h3><pre class=\"now\">" + esc(f.after || "Nothing") + "</pre>" + (f.note ? '<p class="small muted">' + esc(f.note) + "</p>" : "") + "</section>" +
      (dr && dr.problems.length ? "<section><h3>" + (f.ticket ? "Brief, with lines to check" : "Model draft held back") + "</h3><p>" + esc(dr.text) + '</p><ul class="plain small fail">' + dr.problems.map(function (p) { return "<li>" + ic("triangle-alert") + esc(p) + "</li>"; }).join("") + "</ul></section>" : "") +
      (wins.length ? "<section><h3>Answers it reaches</h3>" + map(wins, null, {}) + (extra.length ? '<p class="small">Pays off with ' + extra.map(function (i) { return '<a href="#fixes/' + i + '">' + esc(W.FX[i].title) + "</a>"; }).join(", ") + ".</p>" : "") + "</section>" : "") +
      (f.resolves.length ? '<section><h3>Clears</h3><ul class="plain">' + f.resolves.map(function (k) { return "<li>" + tile("check", "good") + '<div class="grow">' + esc(D.rules[k[0]].title) + '<div class="sub">' + pageLink(k[1]) + "</div></div></li>"; }).join("") + "</ul></section>" : "") +
      (f.payloads.length ? "<section><details><summary>" + plural(f.payloads.length, "request") + "</summary><pre>" + esc(f.payloads.map(function (c) { return c.method + " " + c.endpoint + "\n" + JSON.stringify(c.body, null, 1); }).join("\n\n")) + "</pre></details></section>" : ""));
  }

  /* ---------- experiments ---------- */
  function map(treated, control, out) {
    return '<table class="map"><thead><tr><th></th>' + ENG.map(function (e) { return '<th scope="col">' + short(e) + "</th>"; }).join("") + "</tr></thead><tbody>" + D.questions.map(function (q) {
      return '<tr><th scope="row">' + esc(q.short) + "</th>" + ENG.map(function (e) {
        var c = q.id + "|" + e, k = treated.indexOf(c) >= 0 ? "tr" : control && control.indexOf(c) >= 0 ? "co" : out[c] ? "ex" : "", t = {tr: "Measured", co: "Compared with", ex: "Left out: " + out[c]}[k] || "";
        return '<td class="' + k + '"' + (t ? ' title="' + esc(t) + '"' : "") + '><span class="skip">' + t + "</span></td>";
      }).join("") + "</tr>";
    }).join("") + "</tbody></table>";
  }
  var SWATCH = '<div class="legend" style="margin-top:12px"><span><i class="box" style="--c:#65a30d"></i>Measured</span><span><i class="box" style="--c:#c3dcae"></i>Compared with</span><span><i class="box ex"></i>Left out</span></div>';
  function outOf(xs) { var o = {}; xs.forEach(function (x) { o[x.cell] = x.why; }); return o; }
  function reasons(xs) {
    var by = {};
    xs.forEach(function (x) { (by[x.why] = by[x.why] || []).push(x.cell); });
    return Object.keys(by).length ? '<details style="margin-top:12px"><summary>' + plural(xs.length, "answer") + ' left out</summary><ul class="plain" style="margin-top:8px">' + Object.keys(by).map(function (w) { return '<li><div class="grow">' + esc(cap(w)) + '<div class="sub">' + esc(by[w].map(nameOf).join("; ")) + "</div></div></li>"; }).join("") + "</ul></details>" : "";
  }
  var SAY = {worked: ["Worked", "good", "check"], hurt: ["Hurt", "bad", "x"], "no effect": ["No effect found", "", "minus"], running: ["Running", "accent", "hourglass"], stopped: ["Stopped", "warn", "x"], invalid: ["Cannot be read", "warn", "triangle-alert"]};
  function titles(x) { return esc(x.fixes.map(function (i) { return W.FX[i].title; }).join(" + ")); }
  function verdict(r) { var s = SAY[r.verdict]; return badge(s[0], s[1], s[2]); }
  function vExperiments(arg) {
    var S = W.S(), xs = S.exps.slice().reverse(), isNew = arg.indexOf("new") === 0, on = xs.filter(function (x) { return x.id === arg; })[0] || xs[0];
    var nav = xs.map(function (x) {
      var r = W.analyse(x), over = r.effect !== null && r.verdict !== "running" && r.verdict !== "stopped";
      return '<a class="card" href="#experiments/' + x.id + '" data-f="' + x.id + '"' + (!isNew && x === on ? ' aria-current="page"' : "") + '><div class="row">' + verdict(r) + '<span class="muted small end">' + (over ? pts(r.effect) + " points" : r.verdict === "running" ? "until " + W.label(W.isoOf(x.decide)) : "") + "</span></div><b>" + titles(x) + "</b></a>";
    }).join("");
    return head("Experiments", plural(W.running().length, "experiment") + " running", isNew ? "" : btn("New experiment", "go:experiments/new", {main: 1, icon: "plus"})) + '<div class="grid g-nav"><nav class="exp" aria-label="Experiments">' + nav + '</nav><div class="stack">' + (isNew ? newExperiment(arg.split("/")[1]) : experiment(on)) + "</div></div>";
  }
  function gauge(r) { // the effect and its range on a scale from -100 to +100 points
    function x(v) { return 50 + 50 * v; }
    var col = r.verdict === "worked" ? "var(--mid)" : r.verdict === "hurt" ? "var(--bad)" : "#8b957f";
    return '<svg class="gauge" height="66" role="img" aria-label="Effect ' + pts(r.effect) + " points, between " + pts(r.low) + " and " + pts(r.high) + '"><rect x="0" y="18" width="100%" height="14" rx="7" fill="rgb(24 40 10/.07)"/><rect x="' + x(r.low) + '%" y="18" width="' + (x(r.high) - x(r.low)) + '%" height="14" rx="7" fill="' + col + '" opacity=".35"/><line x1="50%" x2="50%" y1="10" y2="40" stroke="var(--muted)" stroke-width="1.5"/><circle cx="' + x(r.effect) + '%" cy="25" r="9" fill="' + col + '" stroke="#fff" stroke-width="3"/>' +
      '<g font-size="12" fill="var(--muted)"><text x="0" y="60">−100</text><text x="50%" y="60" text-anchor="middle">No effect</text><text x="100%" y="60" text-anchor="end">+100</text></g></svg>';
  }
  function experiment(x) {
    var r = W.analyse(x), all = W.weeks().filter(function (w) { return w.ts <= (x.ended || x.decide + 86400); }), S = W.S();
    var tr = r.cells.filter(function (c) { return c.treated; }).map(function (c) { return c.cell; }), co = r.cells.filter(function (c) { return !c.treated; }).map(function (c) { return c.cell; });
    function avg(cs) { return all.map(function (w) { return cs.length ? cs.reduce(function (s, c) { return s + w.cells[c][0] / w.cells[c][1]; }, 0) / cs.length : null; }); }
    var over = r.verdict !== "running" && r.verdict !== "stopped" && r.verdict !== "invalid", h = '<section class="card stack" style="gap:16px"><div class="row" style="justify-content:space-between;align-items:flex-start"><div><h2 style="font-size:20px">' + titles(x) + '</h2><p class="muted">' + x.id + ", started " + x.at + " by " + esc(first(x.by)) + ", " + (x.ended ? "stopped " + W.label(W.isoOf(x.ended)) : (S.now >= x.decide ? "decided " : "decides ") + W.label(W.isoOf(x.decide))) + "</p></div>" + verdict(r) + "</div>";
    if (over) h += '<div class="grid g2" style="align-items:center"><div><div class="big" style="font-size:40px">' + (pts(r.effect) || 0) + ' <small class="muted">points</small></div><p class="muted">Between ' + (pts(r.low) || 0) + " and " + (pts(r.high) || 0) + ". By chance: " + (r.p < 0.001 ? "less than 1 in 1,000" : pc(r.p) + " in 100") + ".</p></div>" + gauge(r) + "</div>";
    else if (r.verdict === "running") h += '<div class="well row" style="justify-content:space-between">' + (r.effect === null ? "No assistant has read the change twice yet." : "Waiting for two readings from " + (list(r.waiting.map(eng)) || "every assistant") + ".") + btn("Stop", "stop:" + x.id, {sm: 1, off: may("experiment") ? "" : "Only the leads stop experiments"}) + "</div>";
    var marks = [{ts: x.started, text: "Shipped " + x.at}];
    return h + "</section>" + card("Correct answers", "activity", chart({h: 260, weeks: all, marks: marks, label: "Correct answers by week, measured and compared", lines: [{name: "Compared", values: avg(co), color: "#7f8b74", dash: 1}, {name: "Measured", values: avg(tr), color: "var(--mid)", area: 1}]}), {end: '<div class="legend"><span><i style="--c:var(--mid)"></i>' + plural(tr.length, "measured answer") + '</span><span><i class="dash" style="--c:#7f8b74"></i>' + co.length + " to compare with</span></div>"}) +
      card("Answers", "message-square-quote", map(tr, co, outOf(r.excluded)) + SWATCH + reasons(r.excluded));
  }
  function newExperiment(id) {
    var S = W.S(), can = W.openFixes().filter(function (f) { return !f.ticket; });
    if (!can.length) return '<section class="card">' + empty("Every fix has shipped. There is nothing left to test.") + "</section>";
    var gain = W.plan(400).part, f = W.FX[id] && can.indexOf(W.FX[id]) >= 0 ? W.FX[id] : can.slice().sort(function (a, b) { return (gain[b.id] || 0) - (gain[a.id] || 0); })[0], d = W.design([f.id]), st = stateOf(f);
    var decide = W.S().now + (d.decide_days - 7) * 86400, off = d.problem || (!may("experiment") ? "Only the leads start experiments" : st.lock ? "It would disturb " + st.lock : st.k !== "ready" ? st.text : "");
    var noon = Math.floor(decide / 86400) * 86400 + 43200;
    while (noon < decide || new Date(noon * 1000).getUTCDay() !== 1) noon += 86400;
    return '<section class="card stack newexp"><h2 style="font-size:20px">New experiment</h2><div class="row"><select class="field" data-on="expfix" data-f="expfix" aria-label="Fix to test">' + can.map(function (x) { return '<option value="' + x.id + '"' + (x === f ? " selected" : "") + ">" + esc(x.title) + "</option>"; }).join("") + "</select>" + btn("Ship and measure", "start:" + f.id, {off: off, main: 1, icon: "rocket"}) + "</div>" +
      (off ? '<div class="well row">' + ic("lock") + "<span>" + esc(off) + (/[.]$/.test(off) ? "" : ".") + (st.k === "wait" && !d.problem ? ' <a href="#fixes/' + f.id + '">Open the fix</a>' : "") + "</span></div>" : "") +
      (d.problem ? "" : '<div class="grid g2">' + [["Decides", W.label(W.isoOf(noon), true)], ["Smallest effect it can find", pc(d.detectable) + " points"]].map(function (x) { return '<div class="well"><div class="muted">' + x[0] + '</div><div class="big" style="font-size:22px;margin-top:4px">' + x[1] + "</div></div>"; }).join("") + "</div>") + "</section>" +
      card("Answers", "message-square-quote", map(d.treated, d.control, outOf(d.excluded)) + SWATCH + reasons(d.excluded));
  }

  /* ---------- settings ---------- */
  var SET_TABS = [["settings", "Sampling"], ["jobs", "Jobs"], ["access", "Access"], ["audit", "Audit log"], ["rules", "Rules"], ["evals", "Checks"]];
  function denied(what) { return '<section class="card">' + empty(esc(first(W.S().as)) + " can't open " + what + ". Iris Novak gives access.", "lock") + "</section>"; }
  function vSettings(which) {
    var S = W.S(), O = D.ops, h = head("Settings", "", tabs(SET_TABS, which, "Settings")), ed = may("settings");
    if (which === "settings") {
      return h + '<form data-form="settings" class="stack"><div class="grid g2">' + card("Schedule", "calendar-days", '<ul class="plain">' + [["globe", "Site crawl", "Monday " + ("0" + O.settings.crawl_hour).slice(-2) + ":00"], ["message-square-quote", "Questions asked", "Monday " + O.settings.poll_hour + ":00"], ["rocket", "Check after shipping", O.settings.verify_after_min + " minutes"], ["bell", "Alerts", esc(O.settings.alert_channel)]].map(function (x) { return '<li style="align-items:center">' + tile(x[0], "accent") + '<span class="grow">' + x[1] + "</span><b>" + x[2] + "</b></li>"; }).join("") + "</ul>") +
        card("Sampling", "refresh-cw", '<label class="stack" style="gap:8px"><span class="muted">Times each question is asked</span><input class="field" type="number" id="runs" min="5" max="50" value="' + S.runs + '" style="width:120px"' + (ed ? "" : " disabled") + "></label>" + (ed ? "" : '<p class="muted" style="margin-top:14px">Only the admin changes these.</p>')) + "</div>" +
        card("Questions", "message-square-quote", table(["Question", "#Asked a month"], D.questions.map(function (q) { return "<tr><td>" + esc(q.text) + '</td><td class="r"><input class="field" type="number" min="0" max="1000000" data-ask="' + q.id + '" aria-label="' + esc(q.text) + ', asked a month" style="width:112px;text-align:right" value="' + S.asks[q.id] + '"' + (ed ? "" : " disabled") + "></td></tr>"; }).join("")), {flush: 1, end: ed ? '<button class="btn primary sm" type="submit">Save</button>' : ""}) + "</form>";
    }
    if (which === "jobs") {
      if (!may("ops")) return h + denied("jobs");
      var kinds = {"crawl.run": ["Crawl", "globe"], "answers.poll": ["Ask", "message-square-quote"], "fix.ship": ["Ship", "rocket"], notify: ["Notify", "bell"]}, bad = O.jobs.filter(function (j) { return j.error; }), rest = O.jobs.filter(function (j) { return !j.error; });
      var rows = function (js) { return '<div class="list">' + js.map(function (j) { var k = kinds[j.kind] || [esc(j.kind), "activity"]; return "<div>" + tile(k[1], j.error ? "warn" : "") + '<div class="grow"><b>' + k[0] + " " + esc(D.engines[j.what] ? eng(j.what) : j.what) + '</b><span class="sub">' + esc(j.at) + (j.error ? ". " + esc(j.error) : "") + "</span></div>" + (j.attempts > 1 ? badge(j.attempts + " attempts", "warn") : "") + (j.status === "done" ? badge("Done", "good", "check") : badge(j.status, "bad")) + "</div>"; }).join("") + "</div>"; };
      return h + (bad.length ? card("Failed, then recovered", "refresh-cw", rows(bad), {flush: 1, n: bad.length}) : "") + card("Last 20", "history", rows(rest.slice(0, 20)), {flush: 1});
    }
    if (which === "access") {
      var names = {"crawl.run": "Run a crawl", "fix.approve": "Approve a fix", "fix.ship": "Ship a fix", "ticket.assign": "Assign a ticket", "errors.manage": "Retry failed jobs", "settings.edit": "Change settings", read: "Read results", "ops.read": "Read jobs and the audit log", "experiment.run": "Run an experiment", "fact.change": "Change a fact", "correction.send": "Send a correction"};
      return h + '<div class="grid g2">' + card("Roles", "users", table([""].concat(O.roles.roles.map(esc)), Object.keys(O.roles.actions).map(function (a) { return "<tr><td>" + (names[a] || esc(a)) + "</td>" + O.roles.actions[a].map(function (v) { return "<td>" + (v ? '<span class="badge good">' + ic("check") + '<span class="skip">Yes</span></span>' : '<span class="muted">No</span>') + "</td>"; }).join("") + "</tr>"; }).join(""), "tight"), {flush: 1}) +
        card("Connections", "network", '<div class="list">' + O.integrations.map(function (i) { return '<div><div class="grow"><b>' + esc(i.name) + '</b><span class="sub path">' + esc(i.env.join(", ")) + '</span></div><span class="muted small num">' + num(i.calls) + " calls</span>" + badge(i.mode === "mock" ? "Simulated" : i.mode, i.mode === "mock" ? "warn" : "good") + "</div>"; }).join("") + "</div>", {flush: 1}) + "</div>";
    }
    if (which === "audit") {
      if (!may("ops")) return h + denied("the audit log");
      return h + card("Audit log", "shield-check", table(["When", "Who", "What", "On", "Hash"], S.log.concat(O.audit).slice(0, 120).map(function (a) {
        return '<tr><td class="nw">' + esc(a.at) + "</td><td>" + esc(D.people[a.actor] ? first(a.actor) : a.actor === "scheduler" || a.actor === "system" ? "System" : a.actor) + "</td><td><b>" + esc(cap(a.action.replace(/[._]/g, " "))) + "</b>" + (a.detail ? '<span class="sub">' + esc(a.detail) + "</span>" : "") + '</td><td class="path" style="min-width:190px">' + esc(a.target) + '</td><td class="muted">' + esc(a.hash || "This session") + "</td></tr>";
      }).join("")), {flush: 1, end: O.verify.ok ? badge("Chain intact", "good", "check") : badge("Chain broken", "bad", "x")});
    }
    if (which === "rules") return h + ["high", "medium", "low"].map(function (s) { var ks = Object.keys(D.rules).filter(function (k) { return D.rules[k].severity === s; }); return card(cap(s), "triangle-alert", '<div class="list">' + ks.map(function (k) { return '<div><div class="grow"><b>' + esc(D.rules[k].title) + '</b><span class="sub">' + esc(D.rules[k].why) + "</span></div>" + sev(s) + "</div>"; }).join("") + "</div>", {flush: 1, n: ks.length}); }).join("");
    var E = D.evals;
    function tbl(title, icon, rows) { var ok = rows.filter(function (r) { return r[1]; }).length; return card(title, icon, '<div class="list">' + rows.map(function (r) { return '<div style="min-height:52px"><span class="grow">' + r[0] + "</span>" + (r[1] ? badge("Pass", "good", "check") : badge("Fail", "bad", "x")) + "</div>"; }).join("") + "</div>", {flush: 1, end: badge(ok + " of " + rows.length, ok === rows.length ? "good" : "bad")}); }
    return h + '<div class="grid g2"><div class="stack">' + tbl("Measuring", "activity", E.signal.map(function (x) { return [esc(x.case), x.ok]; })) + tbl("Reading answers", "quote", E.answers.map(function (x) { return [esc(x.case), x.ok]; })) + tbl("Bad drafts", "file-text", E.drafts.map(function (x) { return [esc(x.case), x.ok]; })) + tbl("Guards", "shield-check", E.guards.map(function (x) { return [esc(x.guard), x.held]; })) + '</div><div class="stack">' +
      tbl("Planted faults", "target", E.recall.map(function (x) { return [esc(D.rules[x.rule].title) + '<span class="sub">' + pageLink(x.path) + "</span>", x.found]; })) + tbl("Clean pages", "circle-check", E.control.map(function (x) { return [pageLink(x.path), !x.findings.length]; })) + "</div></div>";
  }

  /* ---------- routing ---------- */
  var OLD = {causes: "issues", monitor: "crawls", admin: "jobs"};
  function route() {
    var h = location.hash.slice(1) || "overview", i = h.indexOf("/"), v = i < 0 ? h : h.slice(0, i), arg = i < 0 ? "" : h.slice(i + 1);
    if (OLD.hasOwnProperty(v)) { v = OLD[v]; history.replaceState(null, "", "#" + v); }
    if (v === "page") return {nav: "site", html: function () { return vSite("/" + arg); }};
    var R = {overview: ["overview", vOverview], answers: ["answers", vAnswers], sources: ["answers", vSources], facts: ["answers", vFacts], site: ["site", vSite], issues: ["site", vIssues], files: ["site", vFiles], crawls: ["site", vCrawls], fixes: ["fixes", vFixes], experiments: ["experiments", vExperiments]};
    if (R.hasOwnProperty(v)) return {nav: R[v][0], html: function () { return R[v][1](arg); }};
    if (SET_TABS.some(function (t) { return t[0] === v; })) return {nav: "settings", html: function () { return vSettings(v); }};
    return {nav: "", html: function () { return head("Not found") + '<section class="card">' + empty("No such page.", "search", '<a class="btn" href="#overview">Overview</a>') + "</section>"; }};
  }
  function render() {
    var a = document.activeElement, inPanel = a && a.closest && !!a.closest(".panel"), f = a && a.getAttribute && a.getAttribute("data-f"), inRail = rail.contains(a) ? a.getAttribute("data-do") || a.getAttribute("data-on") : null, r = route(), ru = view.querySelector(".weeks"), x = ru ? ru.scrollLeft : 1e6, tk = view.querySelector(".panel"), py = tk ? tk.scrollTop : 0;
    CH = [];
    try { view.innerHTML = r.html(); } catch (e) { console.error(e); CH = []; view.innerHTML = head("Something went wrong") + '<section class="card">' + empty("The saved demo state could not be read.", "triangle-alert", btn("Reset the demo", "reset", {main: 1})) + "</section>"; }
    drawRail(r.nav);
    paint();
    ru = view.querySelector(".weeks");
    if (ru) ru.scrollLeft = x;
    Array.prototype.forEach.call(view.querySelectorAll(".seg"), function (g) { var on = g.querySelector("[aria-current],[aria-pressed=true]"); if (on && g.scrollWidth > g.clientWidth) g.scrollLeft = on.offsetLeft - g.offsetLeft - (g.clientWidth - on.offsetWidth) / 2; });
    tk = view.querySelector(".panel");
    if (tk && render.at === location.hash) tk.scrollTop = py;
    render.at = location.hash;
    var back = f ? Array.prototype.filter.call(view.querySelectorAll("[data-f]"), function (n) { return n.getAttribute("data-f") === f; })[0] : inRail ? Array.prototype.filter.call(rail.querySelectorAll('[data-do="' + inRail + '"],[data-on="' + inRail + '"]'), function (n) { return n.offsetParent; })[0] : null;
    if (back) back.focus({preventScroll: true});
    else if (a && a !== document.body && !document.contains(a)) (tk && tk.offsetParent && inPanel ? tk : view).focus({preventScroll: true}); // the button that was pressed is gone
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
    else if (top === "#page" && narrow()) window.scrollTo(0, 0);
  });
  window.addEventListener("storage", function (e) { if (e.key === W.KEY || e.key === null) { W.sync(); render(); } });
  window.addEventListener("resize", function () { clearTimeout(render.t); render.t = setTimeout(function () { paint(); }, 120); });

  /* ---------- actions ---------- */
  function csv() {
    var w = range().to;
    function cell(v) { v = String(v); if (/^\s*[=+\-@]/.test(v) || /^[\t\r\n]/.test(v)) v = "'" + v; return '"' + v.replace(/"/g, '""') + '"'; }
    var rows = [["question", "assistant", "runs", "cited", "wrong", "named", "not mentioned", "most frequent answer", "sources"]];
    CELLS.forEach(function (c) { var d = W.read(c, w), a = d.answers[0]; rows.push([Q[G.q[c]].text, eng(G.e[c]), d.n, d.cited, d.wrong, d.mentioned, d.absent, a.entry.text, a.entry.citations.join(" ")]); });
    var link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob(["\ufeff" + rows.map(function (r) { return r.map(cell).join(","); }).join("\r\n") + "\r\n"], {type: "text/csv"}));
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
    ahead: function (v) { UI.ahead = v; render(); },
    span: function (v) { UI.span = v; render(); },
    engine: function (e) { UI.eng = UI.eng === e ? null : e; render(); },
    list: function (v) { UI.list = v; render(); },
    sev: function (v) { UI.sev = v; render(); },
    kind: function (v) { UI.kind = v; render(); },
    week: function (iso) {
      var r = range(), i = W.index(iso), S = W.S();
      W.set(function () {
        if (i === r.b || i === r.a) { if (i === r.b && i > 1) { S.until = W.weeks()[i - 1].iso; if (r.a >= i - 1) S.since = W.weeks()[i - 2].iso; } }
        else if (i < r.b) S.since = iso; else S.until = iso;
      });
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
    as: function (v) { W.set(function (S) { S.as = v; }); render(); },
    real: function (v, el) { UI.real = el.checked; render(); },
    expfix: function (v) { go("experiments/new/" + v); },
    assign: function (v, el, id) { act(v ? "Assigned to " + v + "." : "Unassigned.", function () { W.S().fix[id].assignee = v || null; W.note(v ? "assigned" : "unassigned", id, v); }); }
  };
  document.addEventListener("change", function (e) {
    var on = e.target.getAttribute("data-on");
    if (on) { on = on.split(":"); ON[on[0]](e.target.value, e.target, on[1]); }
  });
  document.addEventListener("input", function (e) {
    if (e.target.id !== "hours") return;
    W.set(function (S) { S.hours = +e.target.value; });
    var o = planOut();
    document.getElementById("hoursnow").textContent = e.target.value;
    e.target.style.setProperty("--v", (e.target.value - 1) / 0.39 + "%");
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
  shown = (location.hash || "#overview").split("/")[0];
  render();
})();
