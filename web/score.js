// The two scores the page recalculates as fixes are approved. tests/test_parity.py runs this file
// under Node against sightline/checks.py so both give the same numbers.
var SEV_WEIGHT = {high: 8, medium: 4, low: 1};
function causeWeight(sev, n) { return SEV_WEIGHT[sev] * (4 + n - 1) / 4; }
function healthScore(findings) {
  var groups = {}, penalty = 0;
  findings.forEach(function (f) { var k = f.rule + "|" + f.template; (groups[k] = groups[k] || {sev: f.severity, n: 0}).n++; });
  Object.keys(groups).forEach(function (k) { penalty += causeWeight(groups[k].sev, groups[k].n); });
  return Math.floor(100 * 60 / (60 + penalty) + 0.5);
}
if (typeof module !== "undefined") module.exports = {healthScore: healthScore, causeWeight: causeWeight};
