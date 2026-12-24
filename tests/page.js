// Runs the page's workspace (web/state.js) outside a browser: node tests/page.js <case>
const fs = require("fs"), vm = require("vm"), path = require("path"), assert = require("assert");
const root = path.join(__dirname, ".."), html = fs.readFileSync(path.join(root, "site", "index.html"), "utf8");
const data = html.match(/<script>window\.SIGHT = ([\s\S]*?);<\/script>/)[1], disk = {};
const localStorage = {getItem: k => (k in disk ? disk[k] : null), setItem: (k, v) => { disk[k] = String(v); }};
function open() { // one browser tab
  const c = vm.createContext({localStorage, console});
  vm.runInContext("var window = this; window.SIGHT = " + data + ";", c);
  for (const f of ["score.js", "engine.js", "state.js"]) vm.runInContext(fs.readFileSync(path.join(root, "web", f), "utf8"), c);
  return c.WORK;
}
const fix = "F-title-invoice-template", CASES = {
  undo() { // undo takes back the work, not the person or the hours chosen since
    const W = open();
    W.change(() => W.approve(fix));
    W.set(S => { S.as = "owen"; });
    W.set(S => { S.hours = 20; });
    assert(W.back());
    assert.deepStrictEqual(Object.keys(W.S().fix[fix].approved_by), []);
    assert.strictEqual(W.S().as, "owen");
    assert.strictEqual(W.S().hours, 20);
    assert(!W.back());
  },
  week() { // the weeks being compared survive a reload
    open().set(S => { S.since = "2026-11-16"; });
    assert.strictEqual(open().S().since, "2026-11-16");
  },
  tabs() { // two tabs: the second does not write over what the first did
    const a = open(), b = open();
    a.change(() => a.approve(fix));
    b.sync();
    b.change(() => b.approve("F-hreflang"));
    const S = open().S();
    assert(S.fix[fix].approved_by.seo && S.fix["F-hreflang"].approved_by.seo);
    a.sync();
    assert(!a.back(), "undo in the first tab would take back the second tab's work");
  },
  links() { // a mistyped or hostile address is an unknown address
    const W = open();
    for (const k of ["constructor", "toString", "__proto__", "hasOwnProperty"]) { assert(!W.FX[k], k); assert(!W.D.people[k], k); }
    assert.strictEqual(W.decode("%"), "%");
    assert.strictEqual(W.decode("https%3A%2F%2Fa.example"), "https://a.example");
  },
  marks() { // what ships in September 2027 is not drawn in September 2026
    const W = open();
    while (W.last().iso < "2027-09-06") W.next();
    W.approve(fix); W.ship(fix);
    assert.strictEqual(W.isoOf(W.S().fix[fix].ts).slice(0, 7), "2027-09");
    assert(W.D.fixes.every(f => !W.S().fix[f.id].shipped || W.S().fix[f.id].ts), "every shipped fix has its time");
  }
};
CASES[process.argv[2]]();
process.stdout.write(JSON.stringify({ok: process.argv[2]}));
