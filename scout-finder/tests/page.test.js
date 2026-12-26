// The real pages on the real data files, in jsdom (see dom.js for what this can and cannot check).
//   JSDOM=/path/to/node_modules/jsdom node --test scout-finder/tests/page.test.js
const test = require("node:test"), assert = require("node:assert"), fs = require("fs"), path = require("path");
const { openPage, ROOT } = require("./dom.js");
const DATA = path.join(ROOT, "scout-finder", "data"), read = (f) => JSON.parse(fs.readFileSync(path.join(DATA, f), "utf8"));
const SF = "scout-finder/data/";
const full = (p) => p.until(() => p.$("#card h2") && p.$$("#similar tbody tr").length === 10 && p.$("#finder tbody tr") && p.$("#value tbody tr") && p.$("#fitList tbody tr") && p.$("#h2h .h2h-row"), "a full page");

for (const [name, query, width] of [["C", "?style=c", 1280], ["A", "?style=a", 768], ["D", "?style=d", 375], ["C in Hebrew", "?style=c&lang=he", 1280]]) {
  test("design " + name + ": the whole page fills with no errors", async () => {
    const p = openPage("index.html", { query, width }); await full(p);
    assert.equal(p.w.document.documentElement.getAttribute("data-site-style"), query[7]);
    assert.equal(p.$("#card h2").textContent, "Lamine Yamal");
    assert.ok(p.$$("#card .bar").length >= 9 && p.$$("#scatter circle").length > 50 && p.$$("#note p").length >= 3);
    assert.ok(!/undefined|NaN|\[object/.test(p.$("main").textContent), "a raw value reached the page");
    // The guided demo walks through every step.
    p.click(p.$("#tourBtn"));
    for (let i = 1; i < 5; i++) { await p.until(() => p.$("#tour .step").textContent.includes(i + "/5")); p.click(p.$("#tour .go")); }
    await p.until(() => p.$("#tour .step").textContent.includes("5/5")); p.click(p.$("#tour [data-tour=end]")); assert.equal(p.$("#tour"), null);
    assert.deepEqual(p.errors, []); p.close();
  });
}

test("search works on the index alone, and only the needed position files load", async () => {
  const p = openPage("index.html"); await p.until(() => p.$("#stats b"), "stats");
  assert.deepEqual(p.fetched.filter((f) => /page/.test(f)), [SF + "page/2025-26/index.json", SF + "page/2025-26/W.json"]);
  p.type(p.$("#q"), "van dijk"); assert.match(p.$("#hits li").textContent, /Virgil van Dijk/);
  assert.equal(p.$("#q").getAttribute("aria-activedescendant"), p.$("#hits li").id);
  p.key(p.$("#q"), "Enter");
  await p.until(() => p.$("#card h2") && p.$("#card h2").textContent === "Virgil van Dijk"); await full(p);
  assert.ok(p.fetched.includes(SF + "page/2025-26/CB.json")); assert.ok(!p.fetched.some((f) => /universe_/.test(f)));
  assert.deepEqual(p.errors, []); p.close();
});

test("a link opens two players, a season without Israel says eleven leagues, a young season warns", async () => {
  const p = openPage("index.html", { query: "#fotmob%3A1083323~fotmob%3A654096@2024-25" });
  await p.until(() => p.$("#card h2") && p.$("#h2h .side.b"));
  assert.match(p.w.location.hash, /@2024-25$/); assert.ok(p.$("#seasonNote").hidden);
  assert.match(p.$("#similar").closest("section").textContent, /any of the eleven leagues/); assert.ok(!/twelve|\b12 leagues/.test(p.$("#card").textContent));
  p.type(p.$("#season"), "2026-27", "change");
  await p.until(() => !p.$("#seasonNote").hidden && /2026-27/.test(p.$("#note").textContent));
  assert.match(p.$("#seasonNote").textContent, /still being played/); assert.deepEqual(p.errors, []); p.close();
});

test("same numbers on the page = the pipeline's own similar lists", async () => {
  const u = read("universe_2025-26.json"), sample = u.players.filter((_, i) => i % 131 === 0);
  const p = openPage("index.html", { storage: { "sf-sim": "same" } }); await full(p);
  let same = 0, total = 0;
  for (const x of sample) {
    p.w.location.hash = "#" + encodeURIComponent(x.id);
    await p.until(() => decodeURIComponent(p.w.location.hash).startsWith("#" + x.id) && p.$("#card h2").textContent === x.name && p.$("#similar tbody tr"));
    await new Promise((r) => setTimeout(r, 20));
    const shown = p.$$("#similar tbody tr").slice(0, 8).map((tr) => tr.dataset.id);
    total += 8; same += x.similar.filter((s) => shown.includes(s.id)).length;
  }
  assert.ok(same / total >= 0.95, `agreement ${(100 * same / total).toFixed(1)}%`); assert.deepEqual(p.errors, []); p.close();
});

test("learned look-alikes on the page = the Python model, and the switch works", async () => {
  const want = JSON.parse(fs.readFileSync(path.join(__dirname, "fixtures", "learned_top8.json"), "utf8"));
  const p = openPage("index.html"); await full(p); let same = 0, total = 0;
  for (const [id, x] of Object.entries(want.players)) {
    p.w.location.hash = "#" + encodeURIComponent(id);
    await p.until(() => p.$("#card h2").textContent === x.name && p.$("#similar tbody tr")); await new Promise((r) => setTimeout(r, 20));
    const shown = p.$$("#similar tbody tr").slice(0, 8).map((tr) => tr.dataset.id);
    total += 8; same += x.top.filter((s) => shown.includes(s)).length;
  }
  assert.ok(same / total >= 0.95, `agreement ${(100 * same / total).toFixed(1)}%`);
  const test_ = read("embedding_eval.json").test.all, line = p.$("#simCheck").textContent;
  assert.ok(line.includes(Math.round(100 * test_.methods.learned.hit8) + "%") && line.includes(Math.round(100 * test_.methods.current.hit8) + "%"), line);
  const before = p.$("#similar").textContent; p.click(p.$("[data-sim=same]"));
  assert.notEqual(p.$("#similar").textContent, before); assert.equal(p.$("[data-sim=same]").getAttribute("aria-pressed"), "true"); assert.equal(p.$("[data-sim=learned]").getAttribute("aria-pressed"), "false");
  const cmp = p.$$("#similar [data-cmp]")[2]; p.click(cmp);
  assert.ok(p.w.location.hash.includes("~" + encodeURIComponent(cmp.dataset.cmp))); assert.deepEqual(p.errors, []); p.close();
});

test("ask: examples, chips, address and thin evidence", async () => {
  const p = openPage("index.html"); await full(p);
  const run = async (t) => { p.$("#askRows").innerHTML = ""; p.type(p.$("#askQ"), t); p.$("#askForm").dispatchEvent(new p.w.Event("submit", { bubbles: true, cancelable: true })); await p.until(() => p.$("#askSum").textContent && !/Loading/.test(p.$("#askSum").textContent)); };
  for (const b of p.$$("#askEx button")) {
    p.$("#askRows").innerHTML = ""; p.click(b); await p.until(() => p.$("#askRows li"), b.textContent);
    assert.ok(p.$$("#askRows .why").every((x) => /\d/.test(x.textContent)), "every row has a reason in numbers");
    assert.equal(new URL(p.w.location.href).searchParams.get("ask"), b.textContent);
  }
  assert.equal(p.$$("#askEx button").length, 4);
  await run("left winger under 23 in Portugal or the Netherlands under 10m who dribbles and creates chances, 1500+ minutes");
  const u = read("universe_2025-26.json").players, byName = (n) => u.find((x) => x.name === n && x.group === "W");
  for (const li of p.$$("#askRows li")) {
    const x = byName(li.querySelector(".nm").textContent);
    assert.ok(x.age <= 22 && x.value_eur <= 10e6 && x.minutes >= 1500 && ["POR1", "NED1"].includes(x.league), x.name);
    assert.equal(/Thin evidence/.test(li.textContent), x.minutes < 1350 || /one season/.test(li.textContent));
  }
  assert.match(p.$("#askMiss").textContent, /left.*both sides together/);
  // Take the price limit off: more players, and the box and the address follow.
  const n = parseInt(p.$("#askSum").textContent, 10); p.click(p.$('[data-rm="valueMax"]'));
  assert.ok(parseInt(p.$("#askSum").textContent, 10) > n); assert.ok(!/€/.test(p.$("#askQ").value)); assert.equal(new URL(p.w.location.href).searchParams.get("ask"), p.$("#askQ").value);
  p.type(p.$('[data-num="ageMax"]'), "19", "change"); assert.match(p.$("#askQ").value, /19 or younger/);
  p.type(p.$("#askAdd"), "traits:crossing", "change"); assert.match(p.$("#askChips").textContent, /Crossing/);
  await run("goalkeeper in Israel, 28 or younger, 3500+ minutes"); assert.match(p.$("#askSum").textContent, /No player fits.*without the minutes limit, \d/);
  await run("flurb"); assert.match(p.$("#askSum").textContent, /Nothing in that/);
  await run("Israeli striker in Israel with goal threat"); assert.match(p.$("#askSum").textContent, /left out: \d+ players? with no data/);
  await run('<img src=x onerror=alert(1)> winger'); assert.equal(p.$("#askMiss img"), null);
  p.click(p.$("#askClear")); assert.ok(p.$("#askOut").hidden); assert.equal(new URL(p.w.location.href).searchParams.get("ask"), null);
  assert.deepEqual(p.errors, []); p.close();
});

test("ask: a shared link runs by itself, and a name shared by two players keeps his club", async () => {
  const p = openPage("index.html", { query: "?ask=like+Rodri+Manchester+City%2C+23+or+younger#fotmob%3A1083323" });
  await p.until(() => p.$("#askRows li")); assert.match(p.$("#askChips").textContent, /Like Rodri Manchester City/);
  await p.until(() => p.$("#card h2")); p.click(p.$("#askRows a[data-go]"));
  const name = p.$("#askRows a[data-go]").textContent; await p.until(() => p.$("#card h2").textContent === name);
  assert.match(p.w.location.search, /ask=/); assert.deepEqual(p.errors, []); p.close();
});

test("the back-test page shows every section in all designs", async () => {
  for (const s of ["c", "a", "d"]) {
    const p = openPage("backtest.html", { query: "?style=" + s });
    await p.until(() => p.$("#squad-fit") && p.$("#look-alikes") && p.$("#transfers"));
    const e = read("embedding_eval.json").test, txt = p.$("#look-alikes").textContent;
    for (const cut of ["all", "changed_club", "changed_league"]) assert.ok(txt.includes(e[cut].n.toLocaleString("en-US")), cut);
    assert.ok(!/undefined|NaN/.test(p.$("main").textContent)); assert.deepEqual(p.errors, []); p.close();
  }
});

test("page files, preload and default season belong together", () => {
  const { seasons, default: d } = read("seasons.json"), html = fs.readFileSync(path.join(ROOT, "scout-finder", "index.html"), "utf8");
  assert.ok(html.includes(`href="data/page/${d}/index.json"`)); assert.ok(html.includes(`DEFAULT_SEASON = "${d}"`));
  for (const s of seasons) {
    const u = read(`universe_${s}.json`), ix = read(`page/${s}/index.json`); assert.equal(ix.id.length, u.players.length);
    assert.ok(fs.statSync(path.join(DATA, "page", s, "index.json")).size < 260 * 1024, "the first file stays small");
  }
  for (const f of ["index.html", "backtest.html"]) assert.ok(!/(?:href|src)="\/assets/.test(fs.readFileSync(path.join(ROOT, "scout-finder", f), "utf8")), f + " links are relative");
});
