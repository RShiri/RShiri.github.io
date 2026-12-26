// Runs the pages' own scripts in jsdom and fails on any JavaScript error or missing piece.
//   npm install --no-save jsdom@31 && node tests/pages_smoke.js
// (or NODE_PATH=/somewhere/node_modules node tests/pages_smoke.js)
// jsdom has no layout, so this checks behaviour and markup, not looks.
const fs = require("fs"), path = require("path");
const { JSDOM, VirtualConsole, requestInterceptor } = require("jsdom");
const ROOT = path.resolve(__dirname, ".."), ORIGIN = "https://rshiri.github.io/";
const fails = [];
const check = (ok, what) => { if (!ok) fails.push(what); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const onDisk = (url) => {
  const u = new URL(url);
  if (u.origin + "/" !== ORIGIN) return null;
  let f = path.join(ROOT, decodeURIComponent(u.pathname));
  if (u.pathname.endsWith("/")) f = path.join(f, "index.html");
  return fs.existsSync(f) ? f : null;
};
// everything comes from this folder; other hosts and sibling sites answer 404
const TYPE = { ".css": "text/css", ".js": "application/javascript" };
const disk = requestInterceptor((req) => {
  const f = onDisk(req.url);
  return f ? new Response(fs.readFileSync(f), { headers: { "Content-Type": TYPE[path.extname(f)] || "application/octet-stream" } }) : new Response("", { status: 404 });
});

async function open(page, label, facts) {
  const errors = [], asked = [], vc = new VirtualConsole();
  vc.on("jsdomError", (e) => { if (!/Not implemented|Could not load/.test(e.message)) errors.push((e.detail && e.detail.stack) || e.message); });
  vc.on("error", (m) => errors.push(String(m)));
  const url = new URL(page, ORIGIN);
  const dom = new JSDOM(fs.readFileSync(onDisk(url.origin + url.pathname)), {
    url: url.href, runScripts: "dangerously", resources: { interceptors: [disk] }, pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(w) {
      w.fetch = (u) => {
        const abs = new URL(u, w.document.baseURI).href, f = onDisk(abs);
        asked.push(abs.replace(ORIGIN, ""));
        if (facts && /site_facts\.json/.test(abs)) return Promise.resolve({ ok: true, status: 200, json: async () => facts });
        return Promise.resolve(f ? { ok: true, status: 200, json: async () => JSON.parse(fs.readFileSync(f, "utf8")), text: async () => fs.readFileSync(f, "utf8") }
          : { ok: false, status: 404, json: async () => { throw new Error("404"); } });
      };
      // elements "scroll into view" only when the test says so: window.reveal()
      const seen = [];
      w.IntersectionObserver = class { constructor(cb) { this.cb = cb; this.on = []; seen.push(this); } observe(el) { this.on.push(el); } unobserve() {} disconnect() { this.on = []; } };
      w.reveal = () => seen.forEach((io) => { const els = io.on.slice(); if (els.length) io.cb(els.map((target) => ({ target, isIntersecting: true, intersectionRatio: 1 })), io); });
      w.matchMedia = (q) => ({ matches: false, media: q, addEventListener() {}, addListener() {}, removeEventListener() {} });
      w.scrollTo = () => {};
      w.Element.prototype.scrollTo = function () {};
      w.SVGElement.prototype.getTotalLength = () => 100;
      w.SVGElement.prototype.getPointAtLength = () => ({ x: 0, y: 0 });
      if (w.HTMLCanvasElement) w.HTMLCanvasElement.prototype.getContext = () => null;
    },
  });
  await new Promise((r) => { if (dom.window.document.readyState === "complete") r(); else dom.window.addEventListener("load", r); });
  await wait(60);
  return { w: dom.window, d: dom.window.document, errors, asked, label, done() { errors.forEach((e) => fails.push(label + ": " + e.split("\n").slice(0, 3).join(" | "))); dom.window.close(); } };
}

const click = (p, el) => el.dispatchEvent(new p.w.MouseEvent("click", { bubbles: true, cancelable: true }));
const key = (p, el, k) => el.dispatchEvent(new p.w.KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }));

async function home(style) {
  const p = await open("?style=" + style, "home " + style), $ = (s) => p.d.querySelector(s), $$ = (s) => [...p.d.querySelectorAll(s)];
  const L = (m) => p.label + ": " + m;
  // one look's sheets, nothing else
  const sheets = $$('link[rel="stylesheet"]').filter((l) => !l.disabled).map((l) => l.id).join(",");
  check(sheets === { c: "styleC,styleShared", a: "styleA,styleShared", d: "styleA,styleShared,styleD" }[style], L("sheets on: " + sheets));
  // no chart data before a chart is near
  check(p.asked.every((u) => /site_facts/.test(u)), L("fetched on load: " + p.asked.join(" ")));
  p.w.reveal(); await wait(120);

  // phone menu
  const t = $("#navToggle"), m = $("#navMenu");
  click(p, t); check(t.getAttribute("aria-expanded") === "true" && m.classList.contains("open"), L("menu does not open"));
  key(p, t, "Escape"); check(t.getAttribute("aria-expanded") === "false" && p.d.activeElement === t, L("Escape does not close the menu"));
  click(p, t); click(p, $("#navMenu a")); check(!m.classList.contains("open"), L("a menu link does not close the menu"));
  click(p, t); click(p, $("#main")); check(!m.classList.contains("open"), L("a click outside does not close the menu"));

  // sampler tabs
  const tabs = $$(".smp-tab");
  tabs.forEach((x) => { click(p, x); check($$(".smp-pane:not([hidden])").length === 1 && !p.d.getElementById(x.getAttribute("aria-controls")).hidden, L("tab " + x.textContent)); });
  key(p, tabs[tabs.length - 1], "ArrowRight"); check(tabs[0].getAttribute("aria-selected") === "true" && p.d.activeElement === tabs[0], L("arrow keys do not wrap"));
  check($$("#smpSfBars .smp-bar").length === 10, L("percentile bars"));

  // charts
  check($$("#shotLayer .shot").length === 152, L("shot map"));
  check($$("#takeonLayer .takeon").length === 388, L("take-on map"));
  check(!$$("svg [tabindex], svg [role=img]").length, L("dots are still separate stops for a keyboard or screen reader"));
  check(/179 won, 209 failed/.test($("#takeonmap").getAttribute("aria-label")), L("take-on summary"));
  const rows = $$("#takeonList tbody tr"), col = (i) => rows.reduce((a, r) => a + Number(r.cells[i].textContent), 0);
  check(col(1) === 179 && col(2) === 209, L("take-on list does not add up"));
  const next = $("#takeonStep button:last-child"); click(p, next);
  check($$(".takeon.active").length === 1 && /^1 of 388/.test($("#takeonStep span").textContent), L("take-on stepper"));
  click(p, $('#takeonToggles [data-cat="failed"]')); check(/179 in all/.test($("#takeonStep span").textContent), L("stepper ignores the hidden category"));
  check($$("#mcMatchTabs button").length === 8 && $$("#mcShotLayer .mc-shot").length > 10 && !$("#mcWinprob").hidden, L("match centre"));
  click(p, $("#mcMatchTabs button:nth-child(3)")); await wait(60); check(/Jordan/.test($("#mcScore").textContent), L("match picker"));
  click(p, $("#mcPlay"));
  check($$("#sfcBars .sfc-row").length > 5, L("player comparison"));

  // headline numbers, today: the ones not known yet leave no hole in the text
  check(!$$("[data-fact]").some((e) => !e.closest("[hidden]") && !e.textContent.trim()), L("a visible number is empty"));

  // builds filter
  const f = $$("#buildFilter button"), list = $$("#buildList > li");
  f.forEach((b) => { click(p, b); const n = list.filter((x) => !x.hidden).length; check(n > 0 && (b.dataset.skill ? n < list.length : n === list.length), L("filter " + b.textContent + " shows " + n)); });

  // design switch goes round and comes back
  for (let i = 0; i < 3; i++) { click(p, $("#styleSwitch")); await wait(80); }
  check(p.d.documentElement.getAttribute("data-style") === style, L("design switch"));
  p.done();
}

async function filled() {
  const facts = JSON.parse(fs.readFileSync(path.join(ROOT, "assets/data/site_facts.json"), "utf8"));
  Object.assign(facts.facts, { similarity_hit_learned: 0.44, similarity_hit_baseline: 0.31, warehouse_matches: 4321, warehouse_tests: 57 });
  const p = await open("", "home with every number", facts), t = p.d.querySelector("#needs").textContent.replace(/\s+/g, " ");
  check(/warehouse of 4,321 matches with 57 data tests\./.test(t), "filled: warehouse sentence");
  check(/44%/.test(t) && /31% before/.test(t), "filled: similarity");
  check(p.d.querySelector('[data-unless="similarity_hit_learned"]').hidden, "filled: the old similarity number stays");
  p.done();
}

(async () => {
  for (const s of ["c", "a", "d"]) await home(s);
  await filled();
  const he = await open("?lang=he", "home in Hebrew"); check(/קורות חיים/.test(he.d.body.textContent), "Hebrew does not load with ?lang=he"); he.done();
  for (const page of ["xg-model/", "winprob-model/", "live-pipeline/", "reports/barcelona/", "404.html"])
    for (const s of ["c", "a", "d"]) {
      const p = await open(page + "?style=" + s, page + " " + s); p.w.reveal(); await wait(60);
      check(p.d.querySelector(".rs-bar"), p.label + ": no top bar"); check(p.d.compatMode === "CSS1Compat", p.label + ": no doctype"); p.done();
    }
  if (fails.length) { console.error("FAILED\n- " + [...new Set(fails)].join("\n- ")); process.exit(1); }
  console.log("pages smoke test: all good");
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
