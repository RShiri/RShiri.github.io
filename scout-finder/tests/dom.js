// Opens a page of this folder in jsdom with fetch served from disk: no server, no browser.
//   JSDOM=/path/to/node_modules/jsdom node --test scout-finder/tests/*.test.js
// jsdom does no layout, so this checks behaviour and errors, not how the page looks.
const fs = require("fs"), path = require("path");
const { JSDOM, VirtualConsole } = require(process.env.JSDOM || "jsdom");
const ROOT = path.resolve(__dirname, "..", "..");

function openPage(file, { query = "", width = 1280, storage = {} } = {}) {
  const errors = [], fetched = [];
  const vc = new VirtualConsole();
  vc.on("jsdomError", (e) => { if (!/Not implemented|Could not load (img|link)/.test(e.message)) errors.push(e.stack || e.message); });
  vc.on("error", (...a) => errors.push(a.join(" ")));
  let html = fs.readFileSync(path.join(ROOT, "scout-finder", file), "utf8");
  // Scripts run from disk, in document order, exactly the files the page names.
  html = html.replace(/<script src="([^"]+)"><\/script>/g, (_, src) => {
    if (/^\/|^https?:/.test(src)) { errors.push("script is not relative: " + src); return ""; }
    return "<script>" + fs.readFileSync(path.resolve(ROOT, "scout-finder", src), "utf8").replace(/<\/script/g, "<\\/script") + "</script>";
  });
  const dom = new JSDOM(html, {
    url: "https://example.org/preview/scout-finder/" + (file === "index.html" ? "" : file) + query,
    runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(w) {
      Object.defineProperty(w, "innerWidth", { value: width, configurable: true });
      w.scrollTo = () => {}; w.HTMLElement.prototype.scrollIntoView = () => {};
      w.matchMedia = (q) => ({ matches: /max-width: (\d+)/.test(q) ? width <= +RegExp.$1 : false, addEventListener() {}, addListener() {} });
      Object.keys(storage).forEach((k) => w.localStorage.setItem(k, storage[k]));
      w.addEventListener("unhandledrejection", (e) => errors.push("unhandled: " + e.reason));
      w.fetch = (url) => {
        const u = new URL(url, w.location.href), rel = u.pathname.replace(/^\/preview\//, "");
        fetched.push(rel);
        const f = path.join(ROOT, rel), ok = fs.existsSync(f);
        return new Promise((res) => setTimeout(() => res({ ok, status: ok ? 200 : 404, json: async () => w.JSON.parse(fs.readFileSync(f, "utf8")) }), 1));
      };
    },
  });
  const w = dom.window, $ = (s) => w.document.querySelector(s), $$ = (s) => [...w.document.querySelectorAll(s)];
  const until = async (fn, what) => {
    for (let i = 0; i < 1500; i++) { let v; try { v = fn(); } catch { v = null; } if (v) return v; await new Promise((r) => setTimeout(r, 5)); }
    throw new Error("timed out waiting for " + (what || fn) + (errors.length ? "\n" + errors.join("\n") : ""));
  };
  const click = (el) => el.dispatchEvent(new w.MouseEvent("click", { bubbles: true, cancelable: true }));
  const type = (el, v, ev = "input") => { el.value = v; el.dispatchEvent(new w.Event(ev, { bubbles: true })); };
  const key = (el, k) => el.dispatchEvent(new w.KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }));
  return { w, $, $$, until, click, type, key, errors, fetched, close: () => w.close() };
}
module.exports = { openPage, ROOT };
