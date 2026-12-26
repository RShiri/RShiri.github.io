// Browser smoke test for scout-finder/index.html.
//   python -m http.server 8765            (from the repo root)
//   node scout-finder/tests/page_smoke.js [http://localhost:8765/scout-finder/]
// Needs the playwright package; CHROME=/path/to/chrome picks a browser binary.
// Checks both looks, Hebrew and a phone width: a profile renders, similar players and the
// finder fill, the head-to-head works, there are no page errors, and the page's own
// similarity ranking agrees with the pipeline's precomputed lists.
const { chromium } = require("playwright");
const BASE = process.argv[2] || "http://localhost:8765/scout-finder/";
const OUT = process.env.SHOTS;  // optional folder for screenshots

(async () => {
  const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : {});
  const fails = [];
  const check = (ok, msg) => { if (!ok) fails.push(msg); };
  const runs = [
    ["c-en", "?style=c&lang=en", 1280, "#fotmob%3A1467236"],
    ["a-he", "?style=a&lang=he", 1280, "#fotmob%3A113318"],
    ["mobile", "?style=c&lang=en", 390, ""],
  ];
  for (const [name, query, width, hash] of runs) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => { if (m.type() === "error" && !/fonts\.g|favicon|seasons\.json|ERR_|Failed to load resource/.test(m.text())) errors.push(m.text()); });
    await page.goto(BASE + query + hash);
    await page.waitForSelector("#app:not([hidden]) #card h2", { timeout: 20000 });
    await page.waitForSelector("#fitBlock:not([hidden]) #fit .fit-score", { timeout: 20000 }).catch(() => {});
    const s = await page.evaluate(() => ({
      name: document.querySelector("#card h2").textContent,
      bars: document.querySelectorAll("#card .bar").length,
      similar: document.querySelectorAll("#similar tbody tr").length,
      finder: document.querySelectorAll("#finder tbody tr").length,
      h2h: document.querySelectorAll("#h2h .h2h-row").length,
      note: document.querySelectorAll("#note p").length,
      dots: document.querySelectorAll("#scatter circle").length,
      value: document.querySelectorAll("#value tbody tr").length,
      fit: document.querySelectorAll("#fitList tbody tr").length,
      overall: document.querySelector("#card .ring b").textContent,
      avatars: document.querySelectorAll("#similar .av, #finder .av, #card .av.xl").length,
      overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
    }));
    check(s.bars >= 3 && s.similar === 10 && s.finder > 0 && s.h2h >= 3 && s.note >= 2 && s.dots > 50 && /\d/.test(s.overall) && s.avatars >= 11 && s.fit === 10, `${name}: page incomplete ${JSON.stringify(s)}`);
    check(!s.overflow, `${name}: page scrolls sideways`);
    if (name === "c-en") {
      await page.click("#askEx button"); await page.waitForSelector("#askRows li");
      check(new URL(page.url()).searchParams.has("ask"), "c-en: the question is not in the address");
      // Search, open, then compare through the head-to-head picker.
      await page.fill("#q", "pedri"); await page.keyboard.press("Enter");
      await page.waitForFunction(() => document.querySelector("#card h2").textContent === "Pedri");
      await page.fill("#q2", "declan rice"); await page.keyboard.press("Enter");
      await page.waitForFunction(() => /Rice/.test(document.querySelector("#h2h .side.b").textContent));
      check(decodeURIComponent(await page.evaluate(() => location.hash)).includes("~fotmob:654096"), "c-en: compare not in the URL");
      // Star Pedri: the shortlist section appears with one row, and survives a reload.
      await page.click("#card [data-act=star]");
      check(await page.$$eval("#shortlist tbody tr", (r) => r.length) === 1, "c-en: shortlist did not take the star");
      await page.reload(); await page.waitForSelector("#app:not([hidden]) #card h2");
      check(await page.$$eval("#shortlist tbody tr", (r) => r.length) === 1, "c-en: shortlist lost after reload");
      await page.click("#card [data-act=star]");
      check(await page.$eval("#slBlock", (e) => e.hidden), "c-en: shortlist not hidden when empty");
      // "Same numbers" must reproduce the pipeline's top-8 (rounding of per90 aside).
      await page.click("[data-sim=same]");
      const agree = await page.evaluate(async () => {
        const d = await (await fetch("data/universe_2025-26.json")).json();
        const sample = d.players.filter((_, i) => i % 97 === 0);
        let same = 0, total = 0;
        for (const p of sample) {
          location.hash = "#" + encodeURIComponent(p.id);
          for (let i = 0; i < 100 && document.querySelector("#card h2").textContent !== p.name; i++) await new Promise((r) => setTimeout(r, 30));
          await new Promise((r) => setTimeout(r, 30));
          const shown = [...document.querySelectorAll("#similar tbody tr")].slice(0, 8).map((tr) => tr.dataset.id);
          const want = p.similar.map((x) => x.id);
          total += want.length; same += want.filter((id) => shown.includes(id)).length;
        }
        return same / total;
      });
      check(agree >= 0.95, `c-en: page similarity agrees with the pipeline on only ${(agree * 100).toFixed(1)}%`);
      console.log(`similarity agreement with pipeline: ${(agree * 100).toFixed(1)}%`);
    }
    check(!errors.length, `${name}: errors ${errors.join(" | ")}`);
    if (OUT) await page.screenshot({ path: `${OUT}/${name}.png`, fullPage: true });
    console.log(name, JSON.stringify(s));
    await page.close();
  }
  await browser.close();
  if (fails.length) { console.error("FAIL\n" + fails.join("\n")); process.exit(1); }
  console.log("OK");
})();
