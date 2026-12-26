// The browser's copy of the model must give what Python froze, for every move it can make.
const test = require("node:test"), assert = require("node:assert"), fs = require("fs"), path = require("path");
const { forecast } = require("../forecast.js");
const at = f => path.join(__dirname, "..", f);
const d = JSON.parse(fs.readFileSync(at("out/page/anyone.json"), "utf8"));

function csv(file) {
  const [head, ...rows] = fs.readFileSync(file, "utf8").trim().split("\n").map(l => (l.match(/("([^"]|"")*"|[^,]*)(,|$)/g) || []).map(c => c.replace(/,$/, "").replace(/^"|"$/g, "")));
  return rows.map(r => Object.fromEntries(head.map((h, i) => [h, r[i]])));
}

test("same forecasts as the frozen file", () => {
  const who = new Map(d.players.map(p => ["fotmob:" + p[0], p])), name = new Map();
  const frozen = csv(at("data/forecasts_2026.csv"));
  let n = 0, worst = 0;
  for (const f of frozen) {
    const p = who.get(f.player_id);
    if (!p || Math.abs(p[6] - +f.n90_a) > 0.02 || f.league_a !== p[5]) continue;
    const clubs = d.clubs.map((c, i) => [c, i]).filter(([c, i]) => c[1] === f.league_b && c[0] === f.team_b);
    if (clubs.length !== 1) continue;
    forecast(d, p, clubs[0][1], 25).forEach(r => {
      const want = +f[r.metric + "_forecast"], miss = Math.abs(r.forecast - want) / Math.max(want, 0.5);
      worst = Math.max(worst, miss);
      assert.ok(miss < 0.004, `${f.name} ${r.metric}: ${r.forecast} and ${want}`);
      assert.ok(r.low <= r.forecast && r.forecast <= r.high);
    });
    n++;
  }
  assert.ok(n > 1500, `only ${n} compared`);
  console.log(n, "moves and stays compared; largest difference", worst.toFixed(5));
});

test("a club with no last season counts as an average one", () => {
  const p = d.players[0], blank = JSON.parse(JSON.stringify(d));
  const c = blank.clubs.findIndex((x, i) => x[1] && i !== p[4]);
  blank.clubs[c][3] = {};
  forecast(blank, p, c, 25).forEach(r => { assert.equal(r.now, 1); assert.ok(Number.isFinite(r.forecast)); });
});
