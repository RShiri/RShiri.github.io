// node --test scout-finder/tests/ask.test.js      (no dependencies)
const test = require("node:test"), assert = require("node:assert");
const A = require("../ask.js");

const PEOPLE = [
  { id: "1", name: "Pedri", group: "DM", age: 23, value_eur: 120e6 },
  { id: "2", name: "Bukayo Saka", group: "W", age: 24, value_eur: 110e6 },
  { id: "3", name: "Virgil van Dijk", group: "CB", age: 34, value_eur: 10e6 },
];
const findPlayer = (s) => PEOPLE.find((p) => p.name.toLowerCase() === s || p.name.toLowerCase().endsWith(" " + s)) || null;
const parse = (s) => A.parse(s, { findPlayer });
const pick = (q, keys) => Object.fromEntries(keys.map((k) => [k, q[k]]));
const words = (q) => q.unknown.map((u) => u.text);

test("the question from the brief is read in full, and the side is reported", () => {
  const q = parse("left winger under 23 in Portugal or the Netherlands under 10m who dribbles and creates chances, 1500+ minutes");
  assert.deepEqual(pick(q, ["groups", "traits", "leagues", "countries", "ageMin", "ageMax", "valueMax", "minutesMin"]),
    { groups: ["W"], traits: ["dribbling", "creating"], leagues: ["POR1", "NED1"], countries: [], ageMin: null, ageMax: 22, valueMax: 10e6, minutesMin: 1500 });
  assert.deepEqual(words(q), ["left"]);
  assert.match(q.unknown[0].why, /both sides/);
});

test("numbers: age, price and minutes do not get mixed up", () => {
  const n = (s) => { const q = parse(s); return [q.ageMin, q.ageMax, q.valueMin, q.valueMax, q.minutesMin, q.minutesMax]; };
  const _ = null;
  assert.deepEqual(n("striker under 23"), [_, 22, _, _, _, _]);
  assert.deepEqual(n("u21 striker"), [_, 20, _, _, _, _]);
  assert.deepEqual(n("striker aged 24 or younger"), [_, 24, _, _, _, _]);
  assert.deepEqual(n("striker aged 22"), [22, 22, _, _, _, _]);
  assert.deepEqual(n("striker 20-24 years old"), [20, 24, _, _, _, _]);
  assert.deepEqual(n("striker between 20 and 24"), [20, 24, _, _, _, _]);
  assert.deepEqual(n("striker, 28+"), [28, _, _, _, _, _]);
  assert.deepEqual(n("striker over 30"), [31, _, _, _, _, _]);
  assert.deepEqual(n("striker under 10m"), [_, _, _, 10e6, _, _]);
  assert.deepEqual(n("striker between 5 and 20m"), [_, _, 5e6, 20e6, _, _]);
  assert.deepEqual(n("striker €500k to €2m"), [_, _, 5e5, 2e6, _, _]);
  assert.deepEqual(n("striker over €5m"), [_, _, 5e6, _, _, _]);
  assert.deepEqual(n("striker budget of 15 million"), [_, _, _, 15e6, _, _]);
  assert.deepEqual(n("striker < 23, < 10m, >= 1,800 minutes"), [_, 22, _, 10e6, 1800, _]);
  assert.deepEqual(n("striker at least 2000 minutes"), [_, _, _, _, 2000, _]);
  assert.deepEqual(n("striker under 20 for 1.5m with 900 minutes"), [_, 19, _, 1.5e6, 900, _]);
});

test("every position word lands in the right group", () => {
  const cases = { "left-back": "FB", "wing-backs": "FB", "centre back": "CB", "center half": "CB", CB: "CB", keeper: "GK", "goalkeeper": "GK", "number 9": "FW", "centre-forward": "FW",
    "no. 10": "AM", "attacking midfielder": "AM", "holding midfielder": "DM", "number 6": "DM", "box-to-box midfielder": "CM", "wide forward": "W", wingers: "W" };
  for (const [say, g] of Object.entries(cases)) assert.deepEqual(parse("a " + say + " in Spain").groups, [g], say);
  assert.deepEqual(parse("defensive midfielder who wins the ball back").groups, ["DM"]);
  assert.deepEqual(parse("keeper who stops shots").traits, ["shotstopping"]);
  assert.deepEqual(parse("centre-back who doesn't lose duels").traits, ["duels"]);
  assert.deepEqual(parse("midfielder").groups, ["AM", "CM", "DM"]);
});

test("a league, a nationality and an exclusion are three different things", () => {
  assert.deepEqual(pick(parse("winger in Brazil"), ["leagues", "countries"]), { leagues: ["BRA1"], countries: [] });
  assert.deepEqual(pick(parse("Brazilian winger"), ["leagues", "countries"]), { leagues: [], countries: ["brazil"] });
  const from = parse("winger from Brazil");
  assert.deepEqual(from.countries, ["brazil"]); assert.match(from.notes[0], /nationality/);
  assert.deepEqual(parse("Brazilian winger in the Portuguese league").leagues, ["POR1"]);
  assert.deepEqual(parse("winger in England").leagues, ["ENG1", "ENG2"]);
  assert.deepEqual(parse("winger outside the big five").leagues, ["POR1", "NED1", "BEL1", "ENG2", "BRA1", "ARG1", "ISR1"]);
  assert.ok(!parse("winger not in England").leagues.includes("ENG2"));
  assert.deepEqual(words(parse("winger in Turkey")), ["in turkey"]);
});

test("like a player", () => {
  const q = parse("like Pedri, but younger, under €30m");
  assert.equal(q.like.id, "1"); assert.equal(q.ageMax, 22); assert.deepEqual(q.groups, ["DM"]);
  assert.equal(parse("a cheaper Bukayo Saka in Belgium").valueMax, 110e6 - 1e5);
  assert.equal(parse("similar to Virgil van Dijk but younger than 25").like.id, "3");
  const no = parse("someone like Zizou Zidane in Spain");
  assert.equal(no.like, null); assert.deepEqual(words(no), ["zizou zidane"]); assert.deepEqual(no.leagues, ["ESP1"]);
  assert.match(parse("winger like Pedri").notes.join(), /own/);
});

test("what the data cannot answer is said, never guessed", () => {
  const q = parse("fast left-footed full back 6ft tall who can cross, out of contract, clinical");
  assert.deepEqual(q.traits, ["crossing"]); assert.equal(q.ageMax, null);
  assert.equal(q.unknown.length, 5); assert.ok(q.unknown.every((u) => u.why));
  assert.deepEqual(words(parse("winger flurbing")), ["flurbing"]);
  // A negative must never be read as the positive.
  const neg = parse("midfielder who passes well and doesn't dribble");
  assert.deepEqual(neg.traits, ["passing"]); assert.deepEqual(words(neg), ["doesn't dribble"]);
  assert.deepEqual(parse("midfielder who doesn't lose the ball").traits, ["retention"]);
  assert.match(parse("striker who presses").notes[0], /pressures are not in the data/);
});

test("vague words become visible numbers", () => {
  const q = parse("cheap young winger, first choice");
  assert.deepEqual([q.valueMax, q.ageMax, q.minutesMin], [5e6, 23, 1800]); assert.equal(q.notes.length, 3);
});

test("a query written back as words reads the same", () => {
  const strip = (q) => JSON.stringify({ ...q, notes: 0, unknown: 0 });
  for (const s of ["left winger under 23 in Portugal or the Netherlands under 10m who dribbles and creates chances, 1500+ minutes",
    "ball-playing centre-back, 24 or younger, outside the big five, under €15m", "like Pedri, under 24, under €30m",
    "target man in the Championship who wins headers and gets into the box", "Argentine or Ivorian midfielder, 20 to 24, €1.75m to €8m, presses, keeps the ball, long balls",
    "keeper in Israel, shot-stopping, sweeper, claims crosses, under 3000 minutes"]) {
    const q = parse(s), again = parse(A.toText(q));
    assert.equal(strip(again), strip(q), A.toText(q)); assert.equal(again.unknown.length, 0, A.toText(q));
  }
  // Every trait's own wording is understood as that trait alone.
  for (const k of Object.keys(A.TRAITS)) assert.deepEqual(parse("player who " + A.TRAITS[k].say).traits, [A.TRAITS[k].as || k], k);
});

test("nonsense and hostile input do not throw", () => {
  for (const s of ["", "   ", null, undefined, "<script>alert(1)</script>", "((((", "like", "like ", "under", "€€€", "a".repeat(5000), "in in in or or", "\u0000\u0001", "100% 9 9 9 +++"]) {
    const q = parse(s); assert.ok(Array.isArray(q.unknown)); A.toText(q);
  }
});

const metricsOf = (g) => ({ W: ["dribbles", "key_passes", "xa"], CB: ["passes"] })[g];
const P = (id, o) => ({ id, group: "W", league: "ENG1", age: 20, value_eur: 1e6, minutes: 2000, seasons: 2, score: 50, pct: { dribbles: 50, key_passes: 50, xa: 50 }, ...o });
test("ranking: mean of the traits, limits, and honest gaps", () => {
  const q = parse("winger who dribbles and creates chances, under 23, under 10m");
  const res = A.rank(q, [
    P("a", { pct: { dribbles: 90, key_passes: 40, xa: 60 } }),          // 90 and 50 -> 70
    P("b", { pct: { dribbles: 70, key_passes: 90, xa: null }, league: "ISR1", minutes: 1000, seasons: 1 }),   // 70 and 90 -> 80
    P("old", { age: 23 }), P("noAge", { age: null }), P("dear", { value_eur: 11e6 }), P("noPrice", { value_eur: null }), P("cb", { group: "CB", pct: { passes: 99 } }),
    P("gap", { pct: { dribbles: null, key_passes: 99, xa: 99 } }),
  ], { metricsOf });
  assert.deepEqual(res.rows.map((r) => [r.p.id, r.score]), [["b", 80], ["a", 70]]);
  assert.equal(res.left, 1);
  assert.deepEqual(res.rows[1].thin, []);
  assert.equal(res.rows[0].thin.length, 3);
  const cb = P("cb", { group: "CB", pct: { passes: 80 }, score: 33 });
  const none = A.rank(parse("centre-back who dribbles and passes"), [cb], { metricsOf });
  assert.equal(none.rows[0].score, 80); assert.deepEqual(none.ignored, ["dribbling"]);
  assert.equal(A.rank(parse("centre-back who dribbles"), [cb], { metricsOf }).rows[0].score, 33);
  // Two positions, one of them not measured on the trait: it is left out, not ranked on less.
  const mixed = A.rank(parse("winger or centre-back who dribbles"), [cb, P("w", {})], { metricsOf });
  assert.deepEqual(mixed.rows.map((r) => r.p.id), ["w"]); assert.deepEqual(mixed.leftGroups, ["CB"]);
});
test("ranking by likeness leaves the player himself out", () => {
  const q = parse("like Bukayo Saka"), close = { x: 90, y: 40 };
  const res = A.rank(q, [P("2", {}), P("x", {}), P("y", {})], { metricsOf, closeness: (p) => close[p.id] });
  assert.deepEqual(res.rows.map((r) => r.p.id), ["x", "y"]);
});
