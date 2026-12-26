/* ===========================================================================
   Ram Shiri - portfolio interactions (dependency-free).
   Nav and phone menu, headline numbers (assets/data/site_facts.json), the charts,
   the hero sampler, the builds filter and the design switch.
   Page content is readable without JS; this only adds to it. Chart data is fetched
   when its chart comes near the screen (near()), never on page load.
   =========================================================================== */
(function () {
  "use strict";

  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var NS = "http://www.w3.org/2000/svg";
  var GOAL_X = 340, GOAL_Y = 30;    // goal-mouth centre (top-centre) in the SVG's coord space
  var GOAL_SCALE = 6.4;             // SVG px per WhoScored goalMouthY unit (640px pitch width / 100):
                                    // gy 50 → x 340 (centre), gy 45/55 → x 308/372 (posts)

  var y = $("#year"); if (y) y.textContent = new Date().getFullYear();

  var getJSON = function (url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error("http " + r.status); return r.json(); });
  };
  /* run fn once, when el is about to scroll into view (or at once in browsers that cannot tell) */
  var near = function (el, fn, margin) {
    if (!el) return;
    if (!("IntersectionObserver" in window)) { fn(); return; }
    var io = new IntersectionObserver(function (es) {
      if (es.some(function (e) { return e.isIntersecting; })) { io.disconnect(); fn(); }
    }, { rootMargin: (margin || 500) + "px" });
    io.observe(el);
  };
  /* Previous / next buttons that walk through a chart's dots, for keyboards and thumbs. The chart itself is
     one image to a screen reader; the chosen dot is read from the line of text beside the buttons. */
  var stepper = function (host, says, dots, one) {
    if (!host || !dots.length) return;
    var at = -1;
    host.innerHTML = '<button type="button" aria-label="Previous ' + one + '"><svg class="ic" aria-hidden="true"><use href="#i-left"/></svg></button>' +
      "<span>" + dots.length + " in all</span>" +
      '<button type="button" aria-label="Next ' + one + '"><svg class="ic" aria-hidden="true"><use href="#i-right"/></svg></button>';
    if (says) says.setAttribute("aria-live", "polite");
    var go = function (d) {
      if (at >= 0) dots[at].leave();
      at = at < 0 ? (d > 0 ? 0 : dots.length - 1) : (at + d + dots.length) % dots.length;
      dots[at].enter();
      host.querySelector("span").textContent = (at + 1) + " of " + dots.length;
    };
    var b = host.querySelectorAll("button");
    b[0].addEventListener("click", function () { go(-1); });
    b[1].addEventListener("click", function () { go(1); });
    b[0].addEventListener("blur", function () { if (at >= 0) dots[at].leave(); });
    b[1].addEventListener("blur", function () { if (at >= 0) dots[at].leave(); });
  };
  var byMinute = function (a, b) { return a.min - b.min; };

  /* ---- theme toggle (dark by default; choice saved per visitor) ---- */
  var themeBtn = $("#themeToggle");
  var setThemeIcon = function () {
    var dark = document.documentElement.getAttribute("data-theme") !== "light";
    // the sun/moon SVGs inside the button are swapped by CSS on html[data-theme]
    if (themeBtn) themeBtn.setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
  };
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var toLight = document.documentElement.getAttribute("data-theme") !== "light";
      document.documentElement.setAttribute("data-theme", toLight ? "light" : "dark");
      try { localStorage.setItem("theme", toLight ? "light" : "dark"); } catch (e) {}
      setThemeIcon();
    });
    setThemeIcon();
  }

  /* ---- sticky nav shadow ---- */
  var nav = $("#nav");
  var onScroll = function () { if (nav) nav.classList.toggle("scrolled", window.scrollY > 8); };
  onScroll(); window.addEventListener("scroll", onScroll, { passive: true });

  /* ---- phone menu: a disclosure button and the panel it opens ---- */
  var toggle = $("#navToggle"), menu = $("#navMenu") || $("#navLinks");
  if (toggle && menu) {
    var setMenu = function (open, refocus) {
      menu.classList.toggle("open", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      if (!open && refocus) toggle.focus();
    };
    var isOpen = function () { return toggle.getAttribute("aria-expanded") === "true"; };
    toggle.addEventListener("click", function () { setMenu(!isOpen()); });
    $$("a", menu).forEach(function (a) { a.addEventListener("click", function () { setMenu(false); }); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && isOpen()) setMenu(false, true); });
    document.addEventListener("click", function (e) { if (isOpen() && nav && !nav.contains(e.target)) setMenu(false); });
    /* tabbing out of the panel closes it, so focus never sits behind it */
    menu.addEventListener("focusout", function (e) {
      if (isOpen() && e.relatedTarget && !menu.contains(e.relatedTarget) && e.relatedTarget !== toggle) setMenu(false);
    });
  }

  /* ---- scrollspy ---- */
  var anchors = $$('.nav-links > a[href^="#"]'), map = {};
  anchors.forEach(function (a) { map[a.getAttribute("href").slice(1)] = a; });
  var secs = $$("main section[id]");
  if ("IntersectionObserver" in window && secs.length) {
    var spy = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        var a = map[e.target.id]; if (!a) return;
        if (e.isIntersecting) { anchors.forEach(function (x) { x.classList.remove("active"); }); a.classList.add("active"); }
      });
    }, { rootMargin: "-45% 0px -50% 0px" });
    secs.forEach(function (s) { spy.observe(s); });
  }

  /* =========================================================================
     Lamine Yamal - xG shot map.
     Real 2025/26 shots aggregated from WhoScored match data
     (assets/data/yamal_shots.json). xG comes from my own model (xg-model/).
     out ∈ {goal, saved (on target), off, blocked}.
     gy = WhoScored goalMouthY (0–100) where the ball crossed the line: 50 = centre,
     ≈45/≈55 = posts. Optional - without it a path fans out to a stable, outcome-aware
     spot (see goalEndX) so shots don't all stack on the goal centre.
     ========================================================================= */
  var pathLayer = $("#pathLayer"), layer = $("#shotLayer"), tip = $("#tooltip"), caption = $("#shotTip");

  var radius = function (xg) { return Math.max(3, Math.min(14, 3.5 + xg * 12)); };
  var showTip = function (h, x, yy) {
    if (!tip) return;
    tip.innerHTML = h; tip.classList.add("show");
    var pad = 14, w = tip.offsetWidth, ht = tip.offsetHeight;
    tip.style.left = Math.min(x + pad, window.innerWidth - w - 8) + "px";
    tip.style.top = Math.max(8, yy - ht - pad) + "px";
  };
  var hideTip = function () { if (tip) tip.classList.remove("show"); };
  var OUT_LABEL = { goal: "Goal", saved: "On target", off: "Off target", blocked: "Blocked" };
  var vs = function (s) { return s.note ? "vs " + s.note : "Shot"; };
  var tipHtml = function (s) {
    return "<b>" + vs(s) + "</b><br>" + s.min + "' · " + s.body + " · " + s.situ +
           "<br><span class='tt-x'>xG " + Number(s.xg).toFixed(2) + "</span> · " + OUT_LABEL[s.out];
  };
  var setCaption = function (s) {
    if (!caption) return;
    caption.textContent = s.min + "' " + vs(s) + " · " + s.situ + " · " + OUT_LABEL[s.out] + " · xG " + Number(s.xg).toFixed(2);
    caption.classList.add("show");
  };

  // --- where a shot's path ends on the goal line ---------------------------
  // Prefer the measured WhoScored goalMouthY (s.gy). Without it, derive a
  // STABLE, outcome-aware spot so paths fan out naturally instead of all
  // stacking on the goal centre. Add a real gy later and it overrides exactly.
  var hash01 = function (s) {                  // stable pseudo-random [0,1) per shot
    var h = Math.sin(s.x * 12.9898 + s.y * 78.233 + s.min * 37.719) * 43758.5453;
    return h - Math.floor(h);
  };
  var goalEndX = function (s) {
    if (typeof s.gy === "number") return GOAL_X + (s.gy - 50) * GOAL_SCALE;
    var jit = hash01(s) - 0.5;                 // −0.5..0.5
    if (s.out === "off") {                      // missed: end wide of a post
      var side = (s.x >= GOAL_X) ? 1 : -1;
      return GOAL_X + side * (42 + Math.abs(jit) * 26);
    }
    var lean = (s.x - GOAL_X) / 40;            // gentle pull toward the shot's side
    var x = GOAL_X + lean + jit * 50;          // on target/blocked: fill most of the mouth
    return Math.max(311, Math.min(369, x));    // keep just inside the posts (308 / 372)
  };

  var makePath = function (s) {
    var ex = goalEndX(s), ey = GOAL_Y;
    if (s.out === "blocked") {                  // blocked en route - stop short of goal
      ex = s.x + (ex - s.x) * 0.6;
      ey = s.y + (ey - s.y) * 0.6;
    }
    var ln = document.createElementNS(NS, "line");
    ln.setAttribute("x1", s.x); ln.setAttribute("y1", s.y);
    ln.setAttribute("x2", ex); ln.setAttribute("y2", ey);
    ln.setAttribute("class", "shot-path " + s.out);
    return ln;
  };

  var makeDot = function (s, line) {
    var c = document.createElementNS(NS, "circle");
    c.setAttribute("cx", s.x); c.setAttribute("cy", s.y); c.setAttribute("r", radius(s.xg));
    c.setAttribute("class", "shot " + s.out);
    var enter = function (ev) {
      c.classList.add("active"); if (line) line.classList.add("lit"); setCaption(s);
      if (ev && (ev.clientX || ev.clientY)) showTip(tipHtml(s), ev.clientX, ev.clientY);
      else { var r = c.getBoundingClientRect(); showTip(tipHtml(s), r.left + r.width / 2, r.top); }
    };
    var leave = function () { c.classList.remove("active"); if (line) line.classList.remove("lit"); hideTip(); };
    c.addEventListener("mouseenter", enter);
    c.addEventListener("mousemove", function (ev) { showTip(tipHtml(s), ev.clientX, ev.clientY); });
    c.addEventListener("mouseleave", leave);
    c.addEventListener("click", function (ev) { ev.preventDefault(); enter(ev); });
    return { el: c, min: s.min, enter: enter, leave: leave };
  };

  var render = function (shots) {
    [pathLayer, layer].forEach(function (g) { if (g) while (g.firstChild) g.removeChild(g.firstChild); });
    // draw non-goals first, goals last, so goals sit on top in both layers
    var ordered = shots.filter(function (s) { return s.out !== "goal"; })
                       .concat(shots.filter(function (s) { return s.out === "goal"; }));
    var dots = ordered.map(function (s) {
      var line = null;
      if (pathLayer) { line = makePath(s); pathLayer.appendChild(line); }
      var d = makeDot(s, line);
      layer.appendChild(d.el);
      return d;
    });
    stepper($("#shotStep"), caption, dots, "shot");

    var goals = shots.filter(function (s) { return s.out === "goal"; }).length;
    var xgSum = shots.reduce(function (a, s) { return a + Number(s.xg); }, 0);
    var stats = $("#shotStats");
    if (stats) {
      stats.innerHTML =
        "<div class='st'><b>" + shots.length + "</b><span>Shots</span></div>" +
        "<div class='st'><b>" + goals + "</b><span>Goals</span></div>" +
        "<div class='st'><b>" + xgSum.toFixed(1) + "</b><span>Total xG</span></div>";
    }
    var map = $("#shotmap");
    if (map) map.setAttribute("aria-label", "Shot map: Lamine Yamal, 2025/26. " + shots.length + " shots, " + goals + " goals, " + xgSum.toFixed(1) + " xG.");
  };

  document.addEventListener("click", function (e) {
    if (!e.target.closest || !e.target.closest(".shot, .takeon, .mc-shot, .mc-nodeg, .mc-hit, .stepper")) hideTip();
  });

  /* the map sits in a closed sampler tab, so this runs when the tab first opens */
  near(layer && $("#shotmap"), function () {
    getJSON("assets/data/yamal_shots.json?v=4").then(render)
      .catch(function () { if (caption) caption.textContent = "The shots did not load. The xG model page has the same model, step by step."; });
  }, 0);

  /* =========================================================================
     Lamine Yamal - take-on map (assets/data/yamal_takeons.json).
     won (beat his marker) vs failed. Toggle buttons show/hide each category.
     ========================================================================= */
  (function () {
    var tkLayer = $("#takeonLayer"), tkArrows = $("#takeonArrows"), tkSvg = $("#takeonmap");
    if (!tkLayer || !tkSvg) return;
    var tkSays = tkSvg.closest(".viz").querySelector(".chart-tip"), tkDots = [];
    /* the buttons walk only through what is on the map now */
    var tkSteps = function () {
      stepper($("#takeonStep"), tkSays, tkDots.filter(function (d) { return !tkSvg.classList.contains("hide-" + d.cat); }), "take-on");
    };
    var tkTable = function (won, failed) {
      var box = $("#takeonList"), by = {};
      if (!box) return;
      [won, failed].forEach(function (list, k) {
        list.forEach(function (p) { var o = p.opp || "Unknown"; (by[o] = by[o] || [0, 0])[k]++; });
      });
      var table = document.createElement("table");
      table.innerHTML = "<thead><tr><th scope='col'>Opponent</th><th scope='col'>Won</th><th scope='col'>Failed</th><th scope='col'>Success</th></tr></thead><tbody></tbody>";
      Object.keys(by).sort(function (a, b) { return by[b][0] + by[b][1] - by[a][0] - by[a][1] || a.localeCompare(b); }).forEach(function (o) {
        var row = table.tBodies[0].insertRow(), n = by[o][0] + by[o][1];
        [o, by[o][0], by[o][1], Math.round(100 * by[o][0] / n) + "%"].forEach(function (v) { row.insertCell().textContent = v; });
      });
      var into = box.querySelector(".chart-list-scroll");
      into.textContent = ""; into.appendChild(table);
      box.hidden = false;
    };
    var tkTip = function (p, cat) {
      return "<b>" + (p.opp ? "vs " + p.opp : "Take-on") + "</b><br>" + p.min + "' · " +
             (cat === "won" ? "<span class='tt-x'>Won</span>" : "Failed") + " take-on";
    };
    var dot = function (p, cat) {
      var c = document.createElementNS(NS, "circle");
      c.setAttribute("cx", p.x); c.setAttribute("cy", p.y);
      c.setAttribute("r", cat === "won" ? 4.6 : 4);
      c.setAttribute("class", "takeon " + cat);
      var enter = function (ev) {
        c.classList.add("active");
        if (tkSays) { tkSays.textContent = p.min + "' " + (p.opp ? "vs " + p.opp + " · " : "") + (cat === "won" ? "Won" : "Failed"); tkSays.classList.add("show"); }
        if (ev && (ev.clientX || ev.clientY)) showTip(tkTip(p, cat), ev.clientX, ev.clientY);
        else { var r = c.getBoundingClientRect(); showTip(tkTip(p, cat), r.left + r.width / 2, r.top); }
      };
      c.addEventListener("mouseenter", enter);
      c.addEventListener("mousemove", function (ev) { showTip(tkTip(p, cat), ev.clientX, ev.clientY); });
      var leave = function () { c.classList.remove("active"); hideTip(); };
      c.addEventListener("mouseleave", leave);
      c.addEventListener("click", function (ev) { ev.preventDefault(); enter(ev); });
      return { el: c, cat: cat, min: p.min, enter: enter, leave: leave };
    };
    var arrow = function (p) {
      var ln = document.createElementNS(NS, "line");
      ln.setAttribute("x1", p.x); ln.setAttribute("y1", p.y);
      ln.setAttribute("x2", p.ex); ln.setAttribute("y2", p.ey);
      ln.setAttribute("class", "tk-arrow"); ln.setAttribute("marker-end", "url(#tkArrow)");
      return ln;
    };
    var renderTk = function (data) {
      var won = (data && data.won) || [], failed = (data && data.failed) || [];
      [tkLayer, tkArrows].forEach(function (g) { if (g) while (g.firstChild) g.removeChild(g.firstChild); });
      won.forEach(function (p) { if (tkArrows && p.ex != null && p.ey != null) tkArrows.appendChild(arrow(p)); });
      tkDots = failed.map(function (p) { return dot(p, "failed"); })
        .concat(won.map(function (p) { return dot(p, "won"); }));   // won on top
      tkDots.forEach(function (d) { tkLayer.appendChild(d.el); });
      tkSteps(); tkTable(won, failed);
      var total = won.length + failed.length;
      var rate = total ? Math.round(100 * won.length / total) : 0;
      var stats = $("#takeonStats");
      if (stats) stats.innerHTML =
        "<div class='st'><b>" + won.length + "</b><span>Won</span></div>" +
        "<div class='st'><b>" + failed.length + "</b><span>Failed</span></div>" +
        "<div class='st'><b>" + rate + "%</b><span>Success</span></div>";
    };
    $$("#takeonToggles .toggle-chip").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var cat = btn.getAttribute("data-cat");
        var on = btn.getAttribute("aria-pressed") === "false";  // becomes ON
        btn.setAttribute("aria-pressed", on ? "true" : "false");
        tkSvg.classList.toggle("hide-" + cat, !on);
        tkSteps();
      });
    });
    near(tkSvg, function () {
      getJSON("assets/data/yamal_takeons.json?v=2").then(renderTk)
        .catch(function () { if (tkSays) tkSays.textContent = "The take-ons did not load."; });
    });
  })();

  /* =========================================================================
     Match Centre - Argentina vs Algeria (assets/data/arg_alg_match.json).
     Native rebuild of my WC2026 match centre: scoreboard, head-to-head stat
     bars, a two-team shot map, and animated pass-by-pass goal replays.
     Pitch space: inner rect x 18..682, y 18..422 (same as the take-on map).
     Data coords are 0-100 along/across the pitch; home attacks left -> right.
     ========================================================================= */
  (function () {
    var scoreEl = $("#mcScore"), statsEl = $("#mcStats"),
        shotLayerMc = $("#mcShotLayer"), shotLegend = $("#mcShotLegend"), shotCaption = $("#mcShotTip"),
        tabsEl = $("#mcGoalTabs"), playBtn = $("#mcPlay"),
        replaySvg = $("#mcReplay"), replayLayer = $("#mcReplayLayer"),
        replayDir = $("#mcReplayDir"), replayMeta = $("#mcReplayMeta");
    if (!scoreEl || !shotLayerMc || !replayLayer) return;

    var X0 = 18, Y0 = 18, PW = 664, PH = 404;          // inner pitch rect (px)
    var UNIT = PW / 100;                                // px per data unit
    var MAX_SEG = 52 * UNIT;                            // hide glitched cross-pitch spans
    var tx = function (side, x) { return side === "home" ? X0 + x * PW / 100 : X0 + (100 - x) * PW / 100; };
    var ty = function (side, y) { return side === "home" ? Y0 + (100 - y) * PH / 100 : Y0 + y * PH / 100; };
    var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
    var E = function (n, a) { var e = document.createElementNS(NS, n); if (a) for (var k in a) e.setAttribute(k, a[k]); return e; };
    var fmtDate = function (iso) {
      var d = new Date(iso + "T12:00:00");
      return isNaN(d) ? iso : d.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
    };

    /* ---- scoreboard + goals ---- */
    var renderScore = function (D) {
      var goalsFor = function (side) {
        return D.goals.filter(function (g) { return g.team === side; })
          .map(function (g) { return esc(g.scorer) + " " + g.min + "'" + (g.pen ? " (p)" : "") + (g.own ? " (og)" : ""); }).join(" · ");
      };
      scoreEl.innerHTML =
        '<div class="mc-row">' +
          '<div class="mc-team home"><i style="background:' + D.home.color + '"></i>' + esc(D.home.name) + "</div>" +
          '<div class="mc-num">' + D.home.score + " - " + D.away.score + "</div>" +
          '<div class="mc-team away">' + esc(D.away.name) + '<i style="background:' + D.away.color + '"></i></div>' +
        "</div>" +
        '<div class="mc-row mc-scorers">' +
          '<div class="mc-team home">' + (goalsFor("home") ? '<svg class="ic ic-ball"><use href="#i-ball"/></svg>' : "") + (goalsFor("home") || "-") + "</div>" +
          '<div class="mc-num sm">xG ' + D.xg[0].toFixed(2) + " - " + D.xg[1].toFixed(2) + "</div>" +
          '<div class="mc-team away">' + (goalsFor("away") ? '<svg class="ic ic-ball"><use href="#i-ball"/></svg>' + goalsFor("away") : "") + "</div>" +
        "</div>" +
        '<div class="mc-meta">' + esc(D.stage) + " · " + esc(D.venue) + " · " + fmtDate(D.date) + "</div>";
    };

    /* ---- head-to-head stat bars ---- */
    var renderStats = function (D) {
      statsEl.innerHTML = D.stats.map(function (s) {
        var h = Number(s.h), a = Number(s.a), tot = (h + a) || 1;
        var vh = s.fmt === "pct" ? h + "%" : (s.fmt === "dec" ? h.toFixed(2) : h);
        var va = s.fmt === "pct" ? a + "%" : (s.fmt === "dec" ? a.toFixed(2) : a);
        return '<div class="mc-stat">' +
          '<div class="mc-stat-line"><b class="' + (h >= a ? "lead" : "") + '">' + vh + "</b><span>" + esc(s.label) + '</span><b class="' + (a > h ? "lead" : "") + '">' + va + "</b></div>" +
          '<div class="mc-bar"><i class="h" style="width:' + (100 * h / tot).toFixed(1) + '%;background:' + D.home.color + '"></i>' +
          '<i class="a" style="width:' + (100 * a / tot).toFixed(1) + '%;background:' + D.away.color + '"></i></div>' +
        "</div>";
      }).join("");
    };

    /* ---- shot map (both teams, opposite directions) ---- */
    var OUTC = function (s) { return s.goal ? "goal" : s.blocked ? "blocked" : s.onTarget ? "on" : "off"; };
    var OUT_TXT = { goal: "Goal", on: "On target", off: "Off target", blocked: "Blocked" };
    var mcRadius = function (xg) { return Math.max(4, Math.min(15, 4 + xg * 15)); };
    // stable per-shot [0,1) so paths fan out to DIFFERENT spots on the goal line
    var mcHash = function (s) { var h = Math.sin(s.x * 12.9898 + s.y * 78.233 + (s.min + 1) * 37.719) * 43758.5453; return h - Math.floor(h); };
    // across-goal endpoint (data-y 0-100): on-target/goals land between the posts
    // (each at a different point), off-target fan wide of them so they clearly miss.
    var mcGoalY = function (s) {
      if (typeof s.gy === "number") return s.gy;               // real goal-mouth crossing
      var f = mcHash(s) - 0.5;                                  // fallback: outcome-aware fan
      if (OUTC(s) === "off") return 50 + (f >= 0 ? 1 : -1) * (7 + Math.abs(f) * 11);
      return Math.max(45, Math.min(55, 50 + (s.y - 50) / 6 + f * 9));
    };
    var renderShots = function (D) {
      while (shotLayerMc.firstChild) shotLayerMc.removeChild(shotLayerMc.firstChild);
      if (shotCaption) { shotCaption.textContent = esc(D.home.name) + " attack → · ← " + esc(D.away.name) + " attack. Tap or hover a shot."; shotCaption.classList.remove("show"); }
      var name = { home: D.home.name, away: D.away.name }, steps = [];
      // shot-path lines to the attacked goal (drawn first, behind the dots): goals
      // get a prominent team-coloured line, other shots stay faint — like the
      // Lamine Yamal xG shot map. Endpoints fan across the goal via mcGoalY().
      D.shots.forEach(function (s) {
        shotLayerMc.appendChild(E("line", {
          x1: tx(s.team, s.x).toFixed(1), y1: ty(s.team, s.y).toFixed(1),
          x2: tx(s.team, 100).toFixed(1), y2: ty(s.team, mcGoalY(s)).toFixed(1),
          "class": "mc-shotpath " + s.team + " " + OUTC(s)
        }));
      });
      var ordered = D.shots.filter(function (s) { return !s.goal; }).concat(D.shots.filter(function (s) { return s.goal; }));
      ordered.forEach(function (s) {
        var out = OUTC(s);
        var c = E("circle", {
          cx: tx(s.team, s.x).toFixed(1), cy: ty(s.team, s.y).toFixed(1), r: mcRadius(s.xg),
          "class": "mc-shot " + s.team + " " + out
        });
        var html = "<b>" + esc(s.player) + "</b> · " + esc(name[s.team]) + "<br>" + s.min + "' · " + esc(s.body) + " · " + esc(s.sit) +
                   "<br><span class='tt-x'>xG " + s.xg.toFixed(2) + "</span> · " + OUT_TXT[out];
        var enter = function (ev) {
          c.classList.add("active");
          if (shotCaption) { shotCaption.textContent = s.min + "' " + s.player + " (" + name[s.team] + ") · " + OUT_TXT[out] + " · xG " + s.xg.toFixed(2); shotCaption.classList.add("show"); }
          if (ev && (ev.clientX || ev.clientY)) showTip(html, ev.clientX, ev.clientY);
          else { var r = c.getBoundingClientRect(); showTip(html, r.left + r.width / 2, r.top); }
        };
        c.addEventListener("mouseenter", enter);
        c.addEventListener("mousemove", function (ev) { showTip(html, ev.clientX, ev.clientY); });
        var leave = function () { c.classList.remove("active"); hideTip(); };
        c.addEventListener("mouseleave", leave);
        c.addEventListener("click", function (ev) { ev.preventDefault(); enter(ev); });
        shotLayerMc.appendChild(c);
        steps.push({ min: s.min, enter: enter, leave: leave });
      });
      stepper($("#mcShotStep"), shotCaption, steps.sort(byMinute), "shot");
      var map = $("#mcShotmap"), cnt = function (side) { return D.shots.filter(function (s) { return s.team === side; }).length; };
      if (map) map.setAttribute("aria-label", "Shot map: " + D.home.name + " " + cnt("home") + " shots, " + D.xg[0].toFixed(2) + " xG; " +
        D.away.name + " " + cnt("away") + " shots, " + D.xg[1].toFixed(2) + " xG.");
      if (shotLegend) shotLegend.innerHTML =
        '<span><i class="lg-mc-h"></i> ' + esc(D.home.name) + "</span>" +
        '<span><i class="lg-mc-a"></i> ' + esc(D.away.name) + "</span>" +
        '<span><i class="lg-mc-goal"></i> Goal (white ring)</span>' +
        '<span><i class="lg-mc-off"></i> Off target (hollow)</span>' +
        '<span><i class="lg-mc-path"></i> shot path → goal</span>' +
        '<span class="lg-size"><i></i><i></i><i></i> size = xG</span>';
    };

    /* ---- goal replays: ball travels the real build-up ---------------------
       steps come pre-extracted from the pipeline (same sequence logic as the
       WC2026 dashboard). Node = touch; pass = dotted; carry = dashed; shot =
       solid red into the goal mouth. Play animates the ball along each move. */
    var segD = function (m) {
      if (m.type === "cross") {
        var dx = m.x2 - m.x1, dy = m.y2 - m.y1, len = Math.hypot(dx, dy) || 1, off = Math.min(7 * UNIT, len * 0.2);
        var cx = (m.x1 + m.x2) / 2 + (-dy / len) * off, cy = (m.y1 + m.y2) / 2 + (dx / len) * off;
        return "M" + m.x1.toFixed(1) + "," + m.y1.toFixed(1) + " Q" + cx.toFixed(1) + "," + cy.toFixed(1) + " " + m.x2.toFixed(1) + "," + m.y2.toFixed(1);
      }
      return "M" + m.x1.toFixed(1) + "," + m.y1.toFixed(1) + " L" + m.x2.toFixed(1) + "," + m.y2.toFixed(1);
    };
    var clamp = function (v, a, b) { return Math.max(a, Math.min(b, v)); };
    var segTip = function (kind, opt) {
      if (kind === "pass") return "<b>Pass</b><br>from " + esc(opt.by);
      if (kind === "cross") return "<b>Cross</b><br>from " + esc(opt.by);
      if (kind === "carry") return "<b>Carry / dribble</b>" + (opt.to ? "<br>to " + esc(opt.to) : "");
      return "<b>Shot</b><br>" + esc(opt.by) + (opt.xg != null ? " · xG " + opt.xg.toFixed(2) : "");
    };
    var nodeTip = function (pt, i, seq) {
      var who = "<b>" + esc(pt.player) + (pt.num != null ? " · #" + pt.num : "") + "</b><br>";
      if (pt.k === "save") return who + "Goalkeeper save";
      if (pt.k === "shot") return who + "Goal" + (pt.xg != null ? " · xG " + pt.xg.toFixed(2) : "") + " · " + seq.min + "'";
      if (pt.k === "shot_eff") return who + "Shot saved" + (pt.xg != null ? " · xG " + pt.xg.toFixed(2) : "");
      if (pt.k === "dribble") return who + "Take-on / dribble";
      return who + (i === 0 ? "Move start" : "On the ball");
    };
    // Order steps into ball moves: node -(pass)-> pass-end -(carry)-> next node ... -(shot)-> goal
    var journey = function (P, side) {
      var mv = [], i, nx, L;
      for (i = 0; i < P.length; i++) {
        var pt = P[i];
        if (pt.k === "pass") {
          mv.push({ type: pt.cross ? "cross" : "pass", x1: pt.x, y1: pt.y, x2: pt.ex, y2: pt.ey, litNode: null, tip: segTip(pt.cross ? "cross" : "pass", { by: pt.player }) });
          if (i < P.length - 1) {
            nx = P[i + 1]; L = Math.hypot(nx.x - pt.ex, nx.y - pt.ey);
            mv.push({ type: nx.k === "save" ? "shotln" : "carry", x1: pt.ex, y1: pt.ey, x2: nx.x, y2: nx.y, litNode: i + 1,
                      hidden: !(L > UNIT && L <= MAX_SEG),
                      tip: nx.k === "save" ? segTip("shot", { by: pt.player }) : segTip("carry", { to: nx.player }) });
          }
        } else if (i < P.length - 1) {
          nx = P[i + 1]; L = Math.hypot(nx.x - pt.x, nx.y - pt.y);
          mv.push({ type: nx.k === "save" ? "shotln" : "carry", x1: pt.x, y1: pt.y, x2: nx.x, y2: nx.y, litNode: i + 1,
                    hidden: !(L > UNIT && L <= MAX_SEG),
                    tip: nx.k === "save" ? segTip("shot", { by: pt.player, xg: pt.xg }) : segTip("carry", { to: nx.player }) });
        }
      }
      var Lp = P[P.length - 1], gx = tx(side, 99.4), gy = ty(side, 50);
      mv.push({ type: "shot", x1: Lp.x, y1: Lp.y, x2: gx, y2: gy, litNode: null,
                hidden: !(Math.hypot(gx - Lp.x, gy - Lp.y) <= MAX_SEG), tip: segTip("shot", { by: Lp.player, xg: Lp.xg }) });
      mv.forEach(function (m) {
        var len = Math.hypot(m.x2 - m.x1, m.y2 - m.y1) / UNIT;   // back to pitch units for pacing
        if (m.hidden) { m.dur = 160; m.dwell = 0; }
        else if (m.type === "pass" || m.type === "cross") { m.dur = clamp(380 + len * 9, 380, 950); m.dwell = 150; }
        else if (m.type === "shot") { m.dur = 470; m.dwell = 0; }
        else if (m.type === "shotln") { m.dur = 380; m.dwell = 120; }
        else { m.dur = clamp(360 + len * 30, 360, 1500); m.dwell = 220; }  // carries are slower than passes
      });
      return mv;
    };

    var current = null;   // { mv, nodeEls, ball, trail, goalText, cancel }
    var buildReplay = function (seq, D) {
      if (current && current.cancel) current.cancel();
      while (replayLayer.firstChild) replayLayer.removeChild(replayLayer.firstChild);
      var P = seq.steps.map(function (st) {
        var sd = st.team || seq.side;   // saves are recorded in the opposition frame
        return { k: st.k, player: st.player, num: st.num, xg: st.xg, cross: !!st.cross,
                 x: tx(sd, st.x), y: ty(sd, st.y),
                 ex: st.ex != null ? tx(sd, st.ex) : null, ey: st.ey != null ? ty(sd, st.ey) : null };
      });
      // pass end defaults to own spot (keeps journey() simple)
      P.forEach(function (p) { if (p.ex == null) { p.ex = p.x; p.ey = p.y; } });
      var mv = journey(P, seq.side);
      var teamName = seq.side === "home" ? D.home.name : D.away.name;
      if (replayDir) replayDir.textContent = seq.side === "home" ? teamName + " attacking →" : "← " + teamName + " attacking";
      if (replayMeta) replayMeta.textContent = seq.min + "' " + seq.scorer + (seq.assist ? " · assist " + seq.assist : "") +
        (seq.xg != null ? " · xG " + seq.xg.toFixed(2) : "") + " · " + seq.passes + " passes, " + seq.players + " players";

      mv.forEach(function (m) {
        m.len = Math.hypot(m.x2 - m.x1, m.y2 - m.y1); m.el = null;
        if (m.hidden) return;
        var segCls = m.type === "cross" ? "mc-pass mc-cross" : m.type === "pass" ? "mc-pass" : m.type === "carry" ? "mc-carry" : "mc-shotln";
        var p = E("path", { "class": segCls, d: segD(m),
                            "marker-end": "url(#" + (m.type === "shot" || m.type === "shotln" ? "mcArrShot" : "mcArrPass") + ")" });
        replayLayer.appendChild(p); m.el = p; m.len = p.getTotalLength();
        var hit = E("path", { "class": "mc-hit", d: segD(m), "data-tip": encodeURIComponent(m.tip) });
        replayLayer.appendChild(hit);
      });
      var nodeEls = P.map(function (pt, i) {
        var cls = pt.k === "save" ? " save" : pt.k === "shot" ? " shot" : pt.k === "shot_eff" ? " shot" : pt.k === "dribble" ? " drib" : (i === 0 ? " start" : "");
        var g = E("g", { "data-tip": encodeURIComponent(nodeTip(pt, i, seq)), "class": "mc-nodeg" });
        g.appendChild(E("circle", { "class": "mc-node" + cls, cx: pt.x.toFixed(1), cy: pt.y.toFixed(1), r: 9 }));
        var t = E("text", { "class": "mc-nt", x: pt.x.toFixed(1), y: pt.y.toFixed(1) });
        t.textContent = pt.num != null ? pt.num : (i + 1);
        g.appendChild(t); replayLayer.appendChild(g); return g;
      });
      // scorer + xG labels above the finishing node
      var Lp = P[P.length - 1], ly = Math.max(30, Lp.y - 14);
      var lab = E("text", { "class": "mc-scorelab", x: Lp.x.toFixed(1), y: (ly - 12).toFixed(1), "text-anchor": "middle" });
      lab.textContent = seq.scorer; replayLayer.appendChild(lab);
      if (seq.xg != null) {
        var lab2 = E("text", { "class": "mc-xglab", x: Lp.x.toFixed(1), y: ly.toFixed(1), "text-anchor": "middle" });
        lab2.textContent = "xG " + seq.xg.toFixed(2); replayLayer.appendChild(lab2);
      }
      var trail = E("polyline", { "class": "mc-trail", points: "" }); replayLayer.appendChild(trail);
      var ball = E("circle", { "class": "mc-ball", cx: P[0].x.toFixed(1), cy: P[0].y.toFixed(1), r: 6.5 });
      ball.style.opacity = "0"; replayLayer.appendChild(ball);
      var gEnd = mv[mv.length - 1];
      var goalText = E("text", { "class": "mc-goalflash", x: (seq.side === "home" ? gEnd.x2 - 66 : gEnd.x2 + 66).toFixed(1), y: Math.max(40, gEnd.y2 - 46).toFixed(1), "text-anchor": "middle" });
      goalText.textContent = "Goal!"; goalText.style.opacity = "0"; replayLayer.appendChild(goalText);

      current = {
        mv: mv, nodeEls: nodeEls, ball: ball, trail: trail, goalText: goalText, P: P, cancel: null,
        rest: function () {
          if (current.cancel) { current.cancel(); current.cancel = null; }
          mv.forEach(function (m) { if (m.el) m.el.style.opacity = "1"; });
          nodeEls.forEach(function (g) { g.style.opacity = "1"; });
          ball.style.opacity = "0"; trail.setAttribute("points", ""); goalText.style.opacity = "0";
        },
        play: function () {
          current.rest();
          mv.forEach(function (m) { if (m.el) m.el.style.opacity = "0.14"; });
          nodeEls.forEach(function (g, i) { g.style.opacity = i === 0 ? "1" : "0.25"; });
          goalText.style.opacity = "0";
          ball.style.opacity = "1"; ball.setAttribute("cx", P[0].x.toFixed(1)); ball.setAttribute("cy", P[0].y.toFixed(1));
          var i = 0, t0 = performance.now(), arrived = false, pts = [], raf;
          var SPEED = 1.15;
          var step = function (now) {
            var m = mv[i], dur = Math.max(60, m.dur / SPEED), e = now - t0, f = Math.min(e, dur) / dur;
            var pos = m.el ? m.el.getPointAtLength(f * m.len) : { x: m.x1 + (m.x2 - m.x1) * f, y: m.y1 + (m.y2 - m.y1) * f };
            if (m.el) m.el.style.opacity = "1";
            ball.setAttribute("cx", pos.x.toFixed(1)); ball.setAttribute("cy", pos.y.toFixed(1));
            pts.push(pos.x.toFixed(1) + "," + pos.y.toFixed(1)); if (pts.length > 16) pts.shift();
            trail.setAttribute("points", pts.join(" "));
            if (e >= dur && !arrived) {
              arrived = true;
              if (m.litNode != null && nodeEls[m.litNode]) nodeEls[m.litNode].style.opacity = "1";
              if (m.el) m.el.style.opacity = "0.6";
            }
            if (e >= dur + (m.dwell || 0) / SPEED) {
              i++; arrived = false; t0 = now;
              if (i >= mv.length) {
                goalText.style.opacity = "1"; current.cancel = null;
                if (playBtn) playBtn.innerHTML = '<svg class="ic"><use href="#i-replay"/></svg>Replay';
                return;
              }
            }
            raf = requestAnimationFrame(step);
          };
          raf = requestAnimationFrame(step);
          current.cancel = function () { cancelAnimationFrame(raf); };
        }
      };
      current.rest();
    };

    /* delegated hover tips for replay segments + nodes */
    if (replaySvg) {
      replaySvg.addEventListener("mousemove", function (e) {
        var t = e.target && e.target.closest ? e.target.closest("[data-tip]") : null;
        if (t) showTip(decodeURIComponent(t.getAttribute("data-tip")), e.clientX, e.clientY);
        else hideTip();
      });
      replaySvg.addEventListener("mouseleave", hideTip);
    }

    var renderReplays = function (D) {
      tabsEl.innerHTML = "";
      if (!D.replays.length) {
        if (playBtn) playBtn.disabled = true;
        if (replayDir) replayDir.textContent = "";
        while (replayLayer.firstChild) replayLayer.removeChild(replayLayer.firstChild);
        if (replayMeta) replayMeta.textContent = "No goals in this match.";
        return;
      }
      if (playBtn) playBtn.disabled = false;
      var select = function (i) {
        $$(".toggle-chip", tabsEl).forEach(function (b, j) { b.setAttribute("aria-pressed", j === i ? "true" : "false"); });
        if (playBtn) playBtn.innerHTML = '<svg class="ic"><use href="#i-play"/></svg>Play';
        buildReplay(D.replays[i], D);
      };
      D.replays.forEach(function (r, i) {
        var b = document.createElement("button");
        b.className = "toggle-chip mc-goaltab";
        b.setAttribute("aria-pressed", i === 0 ? "true" : "false");
        var who = r.own ? "OG " + esc((r.ogBy || "").split(" ").pop()) : esc(r.scorer.split(" ").pop());
        b.innerHTML = '<svg class="ic ic-ball"><use href="#i-ball"/></svg>' + r.min + "' " + who;
        b.addEventListener("click", function () { select(i); });
        tabsEl.appendChild(b);
      });
      select(0);
    };

    // Play button is wired once; it always drives the current replay.
    if (playBtn) playBtn.addEventListener("click", function () {
      if (current) { playBtn.innerHTML = '<svg class="ic"><use href="#i-replay"/></svg>Replay'; current.play(); }
    });

    /* ---- win probability (in-play model, assets/data/winprob/<id>.json) ----
       Static three-line chart of the minute-by-minute 1X2 probabilities from
       my live-pipeline demo: home/away in team colours, draw dashed grey,
       thin vertical ticks at goals, hover for the exact 1X2 read at a minute. */
    var winprobEl = $("#mcWinprob");
    var renderWinprob = function (D, W) {
      if (!winprobEl) return;
      if (!W || !W.timeline || !W.timeline.length) { winprobEl.hidden = true; return; }
      var tl = W.timeline, last = tl[tl.length - 1];
      var homeC = (D.home && D.home.color) || (W.home && W.home.color) || "#74acdf";
      var awayC = (W.away && W.away.color) || (D.away && D.away.color) || "#2fbf71";
      var WX0 = 34, WX1 = 630, WY0 = 10, WY1 = 102;
      var endMin = W.endMin || last.min || 90;   /* the real final-whistle minute */
      var px = function (min) { return WX0 + (WX1 - WX0) * min / endMin; };
      var py = function (p) { return WY1 - (WY1 - WY0) * p; };
      var pts = function (key) { return tl.map(function (r) { return px(r.min).toFixed(1) + "," + py(r[key]).toFixed(1); }).join(" "); };
      var pct = function (p) { return Math.round(p * 100) + "%"; };

      winprobEl.innerHTML =
        '<div class="mc-wp-head"><h4 class="mc-subhead">Win probability <span>· in-play model</span></h4>' +
        '<a class="mc-wp-link" href="live-pipeline/" target="_blank" rel="noopener">Full demo<svg class="ic"><use href="#i-arrow"/></svg></a></div>';
      var svg = E("svg", { viewBox: "0 0 640 120", "class": "mc-wp-svg", role: "img",
                           "aria-label": "Win probability by minute: " + D.home.name + " vs " + D.away.name });
      [0, 0.5, 1].forEach(function (p) {
        svg.appendChild(E("line", { x1: WX0, x2: WX1, y1: py(p).toFixed(1), y2: py(p).toFixed(1), "class": "mc-wp-grid" }));
        var t = E("text", { x: WX0 - 5, y: (py(p) + 3).toFixed(1), "class": "mc-wp-tick", "text-anchor": "end" });
        t.textContent = Math.round(p * 100) + (p === 1 ? "%" : "");
        svg.appendChild(t);
      });
      if (endMin > 90) {  /* thin tick at the 90-minute mark */
        svg.appendChild(E("line", { x1: px(90).toFixed(1), x2: px(90).toFixed(1),
                                    y1: WY0, y2: WY1, "class": "mc-wp-grid" }));
      }
      tl.forEach(function (r) {
        (r.events || []).forEach(function (ev) {
          if (ev.type !== "goal") return;
          var gx = px(ev.min).toFixed(1);
          svg.appendChild(E("line", { x1: gx, x2: gx, y1: WY0, y2: WY1, "class": "mc-wp-goal",
                                      style: "stroke:" + (ev.team === "home" ? homeC : awayC) }));
        });
      });
      svg.appendChild(E("polyline", { points: pts("pD"), "class": "mc-wp-line draw" }));
      svg.appendChild(E("polyline", { points: pts("pA"), "class": "mc-wp-line", style: "stroke:" + awayC }));
      svg.appendChild(E("polyline", { points: pts("pH"), "class": "mc-wp-line", style: "stroke:" + homeC }));
      svg.addEventListener("mousemove", function (e) {
        var rect = svg.getBoundingClientRect();
        if (!rect.width) return;
        var vx = (e.clientX - rect.left) / rect.width * 640;
        var min = Math.max(0, Math.min(endMin, Math.round((vx - WX0) / (WX1 - WX0) * endMin)));
        var row = tl[Math.min(min, tl.length - 1)] || last;
        showTip("<b>" + row.min + "'</b> · " + esc(D.home.name) + " " + pct(row.pH) +
                " / Draw " + pct(row.pD) + " / " + esc(D.away.name) + " " + pct(row.pA), e.clientX, e.clientY);
      });
      svg.addEventListener("mouseleave", hideTip);
      winprobEl.appendChild(svg);
      var leg = document.createElement("div");
      leg.className = "legend mc-wp-legend";
      leg.innerHTML =
        '<span><i style="background:' + homeC + '"></i> ' + esc(D.home.name) + " " + pct(last.pH) + "</span>" +
        '<span><i class="mc-wp-lg-draw"></i> Draw ' + pct(last.pD) + "</span>" +
        '<span><i style="background:' + awayC + '"></i> ' + esc(D.away.name) + " " + pct(last.pA) + "</span>";
      winprobEl.appendChild(leg);
      winprobEl.hidden = false;
    };

    /* ---- render one match ---- */
    var renderMatch = function (D) {
      renderScore(D); renderStats(D); renderShots(D); renderReplays(D);
    };

    /* ---- match picker: load the Argentina index, build tabs, swap matches ---- */
    var matchTabs = $("#mcMatchTabs"), fullLink = $("#mcFullLink");
    var DASH = "https://rshiri.github.io/XWORLDCUPTWIT/wc2026_dashboard/match.html?id=";
    var loadMatch = function (m) {
      if (replayMeta) replayMeta.textContent = "Loading…";
      if (fullLink && m.id) fullLink.href = DASH + encodeURIComponent(m.id);
      getJSON(m.file + "?v=1")
        .then(function (D) {
          renderMatch(D);
          // win-prob timeline is optional: render it when the file exists, hide otherwise
          if (!winprobEl || !m.id) { if (winprobEl) winprobEl.hidden = true; return; }
          getJSON("assets/data/winprob/" + m.id + ".json?v=1")
            .then(function (W) { renderWinprob(D, W); })
            .catch(function () { winprobEl.hidden = true; });
        })
        .catch(function () { if (replayMeta) replayMeta.textContent = "Match data could not be loaded."; });
    };
    var mcLabel = function (m) {
      var arg = m.argSide === "home" ? m.home : m.away;
      var opp = m.argSide === "home" ? m.away : m.home;
      var dt = new Date(m.date + "T12:00:00");
      var day = isNaN(dt) ? m.date : dt.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
      return '<b>' + esc(opp.name) + '</b> <span class="mc-mt-score">' + arg.score + "-" + opp.score +
             '</span> <span class="mc-mt-date">' + esc(day) + "</span>";
    };

    near($("#matchcentre"), function () {
    getJSON("assets/data/argentina/index.json?v=1")
      .then(function (idx) {
        var matches = (idx && idx.matches) || [];
        if (!matches.length) throw new Error("no matches");
        var select = function (i) {
          $$(".toggle-chip", matchTabs).forEach(function (b, j) { b.setAttribute("aria-pressed", j === i ? "true" : "false"); });
          loadMatch(matches[i]);
        };
        if (matchTabs) {
          matchTabs.innerHTML = "";
          matches.forEach(function (m, i) {
            var b = document.createElement("button");
            b.className = "toggle-chip mc-matchtab";
            b.setAttribute("aria-pressed", i === 0 ? "true" : "false");
            b.innerHTML = mcLabel(m);
            b.addEventListener("click", function () { select(i); });
            matchTabs.appendChild(b);
          });
        }
        select(0);
      })
      .catch(function () {
        // Fall back to the original single-match file if the index is unavailable.
        getJSON("assets/data/arg_alg_match.json?v=1")
          .then(renderMatch)
          .catch(function () { if (replayMeta) replayMeta.textContent = "Match data could not be loaded."; });
      });
    });
  })();

  /* -----------------------------------------------------------------------
     Live player comparison - a slice of Scout Finder 2025/26
     (assets/data/sf_compare.json, built by assets/data/build_sf_compare.py):
     pick a position group and two players, see their percentiles side by side.
     Loaded only when the card scrolls near the screen.
     ----------------------------------------------------------------------- */
  (function () {
    var host = $("#sfcompare");
    if (!host) return;
    var GROUPS = { FW: ["Strikers", "חלוצים"], W: ["Wingers", "כנפיים"], AM: ["Attacking mids", "קשרים התקפיים"],
      CM: ["Central mids", "קשרים מרכזיים"], DM: ["Defensive mids", "קשרים אחוריים"], FB: ["Full-backs", "מגינים"],
      CB: ["Centre-backs", "בלמים"], GK: ["Goalkeepers", "שוערים"] };
    var LEAGUE = { ENG1: "Premier League", ESP1: "LaLiga", GER1: "Bundesliga", ITA1: "Serie A", FRA1: "Ligue 1",
      POR1: "Liga Portugal", NED1: "Eredivisie", BEL1: "Pro League", ENG2: "Championship", BRA1: "Brasileirão",
      ARG1: "Liga Profesional", ISR1: "Ligat Ha'Al" };
    var D = null, group = "W";
    var he = function () { return window.RSBrand && RSBrand.lang && RSBrand.lang() === "he"; };
    var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
    var selA = $("#sfcA"), selB = $("#sfcB"), bars = $("#sfcBars"), names = $("#sfcNames"), tabs = $("#sfcGroups"), full = $("#sfcFull");

    function pool() { return D.players.filter(function (p) { return p.g === group; }); }
    function byId(id) { for (var i = 0; i < D.players.length; i++) if (D.players[i].id === id) return D.players[i]; return null; }
    function fill(sel, list, pick) {
      sel.innerHTML = list.map(function (p) {
        return '<option value="' + esc(p.id) + '">' + esc(p.n) + " · " + esc(p.t) + "</option>";
      }).join("");
      sel.value = pick;
    }
    function setGroup(g) {
      group = g;
      $$(".sfc-tab", tabs).forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.g === g ? "true" : "false"); });
      var list = pool();
      fill(selA, list, list[0].id);
      fill(selB, list, list[1].id);
      draw();
    }
    function draw() {
      var a = byId(selA.value), b = byId(selB.value);
      if (!a || !b) return;
      var H = he() ? 2 : 1;
      var card = function (p, side) {
        return '<div class="sfc-who sfc-' + side + '"><b>' + esc(p.n) + "</b><span>" + esc(p.t) + " · " + esc(LEAGUE[p.l] || p.l) +
          " · " + p.m.toLocaleString("en-US") + (he() ? " דק׳" : " min") + '</span><em title="' + (he() ? "ציון " : "Overall ") + p.s + '/100">#' + p.r + '<small>' + (he() ? "מתוך " : "of ") + (D.of ? D.of[group] : "") + "</small></em></div>";
      };
      names.innerHTML = card(a, "a") + card(b, "b");
      bars.innerHTML = D.groups[group].map(function (m, i) {
        var va = a.p[i], vb = b.p[i];
        var bar = function (v, side) { return '<span class="sfc-bar sfc-' + side + '"><i style="width:' + (v == null ? 0 : v) + '%"></i></span>'; };
        var num = function (v, side) { return '<b class="sfc-num sfc-' + side + '">' + (v == null ? "–" : v) + "</b>"; };
        return '<div class="sfc-row">' + num(va, "a") + bar(va, "a") + '<span class="sfc-lab">' + esc(m[H]) + "</span>" + bar(vb, "b") + num(vb, "b") + "</div>";
      }).join("");
      if (full) full.href = "scout-finder/#" + encodeURIComponent(a.id) + "~" + encodeURIComponent(b.id);
    }
    function build(data) {
      D = data;
      tabs.innerHTML = Object.keys(GROUPS).filter(function (g) { return D.groups[g]; }).map(function (g) {
        return '<button type="button" class="toggle-chip sfc-tab" data-g="' + g + '" aria-pressed="false">' + GROUPS[g][he() ? 1 : 0] + "</button>";
      }).join("");
      $$(".sfc-tab", tabs).forEach(function (b) { b.addEventListener("click", function () { setGroup(b.dataset.g); }); });
      selA.addEventListener("change", draw);
      selB.addEventListener("change", draw);
      setGroup(group);
      /* redraw labels when the visitor flips the language */
      new MutationObserver(function () {
        $$(".sfc-tab", tabs).forEach(function (b) { b.textContent = GROUPS[b.dataset.g][he() ? 1 : 0]; });
        draw();
      }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-site-lang", "lang"] });
    }
    function load() {
      getJSON("assets/data/sf_compare.json?v=2")
        .then(build)
        .catch(function () { var t = $("#sfcTip"); if (t) t.textContent = "Player data could not be loaded."; });
    }
    near(host, load, 400);
  })();

  /* design switch: C (styles.css), A (style-a.css), D (style-a.css + style-d.css). The page loads with the sheets
     of one look; the others are fetched on the first switch, and the old look stays until the new one is ready. */
  var styleBtn = $("#styleSwitch"), sheets = window.SITE_STYLES || {};
  var sheet = function (k) {
    var el = $("#style" + k);
    if (el || !sheets[k]) return Promise.resolve(el);
    return new Promise(function (done) {
      el = document.createElement("link");
      el.rel = "stylesheet"; el.id = "style" + k; el.href = sheets[k];
      el.onload = el.onerror = function () { done(el); };
      if (k === "A") document.head.insertBefore(el, $("#styleShared")); else document.head.appendChild(el);
    });
  };
  if (styleBtn) styleBtn.addEventListener("click", function () {
    var next = { c: "a", a: "d", d: "c" }[document.documentElement.getAttribute("data-style")] || "c";
    Promise.all((next === "c" ? [] : next === "a" ? ["A"] : ["A", "D"]).map(sheet)).then(function () {
      var on = { C: next === "c", A: next !== "c", D: next === "d" };
      ["C", "A", "D"].forEach(function (k) { var el = $("#style" + k); if (el) el.disabled = !on[k]; });
      document.documentElement.setAttribute("data-style", next);
      var tc = $('meta[name="theme-color"]'); if (tc) tc.content = { c: "#050b14", a: "#0c0d10", d: "#11140f" }[next];
      try { localStorage.setItem("site-style", next); } catch (e) {}
      syncOffsiteStyle();
      window.dispatchEvent(new Event("resize"));   /* the tab strip measures itself again */
    });
  });
  /* language: English by default, Hebrew on request (assets/brand/brand.js does the swapping) */
  var langBtn = $("#langSwitch"), heAsked = false;
  /* 38 KB of Hebrew is only fetched by somebody who asks for it (?lang=he while the switch is parked) */
  function loadHebrew() {
    if (heAsked || !window.RSBrand) return;
    heAsked = true;
    var s = document.createElement("script");
    s.src = "assets/i18n-he.js"; s.onload = function () { RSBrand.refresh(); };
    document.head.appendChild(s);
  }
  if (window.RSBrand && RSBrand.lang() === "he") loadHebrew();
  function syncLangBtn() {
    var he = window.RSBrand && RSBrand.lang() === "he";
    langBtn.textContent = he ? "EN" : "עברית";
    langBtn.setAttribute("lang", he ? "en" : "he");
    langBtn.setAttribute("aria-label", he ? "Switch to English" : "Switch to Hebrew");
  }
  if (langBtn && window.RSBrand && RSBrand.langUI) {
    langBtn.hidden = false;
    langBtn.addEventListener("click", function () { loadHebrew(); RSBrand.setLang(RSBrand.lang() === "he" ? "en" : "he"); syncLangBtn(); });
    syncLangBtn();
  }

  /* the NBA app lives on another origin and can't read localStorage: pass the look in its URL */
  function syncOffsiteStyle() {
    var v = document.documentElement.getAttribute("data-style") === "c" ? "c" : "a";
    $$('a[href*="streamlit.app"]').forEach(function (a) {
      var u = new URL(a.href); u.searchParams.set("style", v); a.href = u.toString();
    });
  }
  syncOffsiteStyle();
  /* =====================================================================
     Hero sampler: one real piece of each project, with a link to it.
     Tabs follow the WAI-ARIA tabs pattern (arrow keys, Home, End).
     ===================================================================== */
  (function () {
    var tabs = Array.prototype.slice.call(document.querySelectorAll("#sampler .smp-tab"));
    if (!tabs.length) return;
    function show(tab, focus) {
      tabs.forEach(function (t) {
        var on = t === tab;
        t.setAttribute("aria-selected", on ? "true" : "false");
        t.tabIndex = on ? 0 : -1;
        document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
      });
      if (focus) tab.focus({ preventScroll: true });
      reveal(tab);
    }
    /* move the strip, never the page: scrollIntoView would do both */
    var strip = $("#smpStrip"), rail = tabs[0].parentElement;
    var calm = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
    function slide(x) { if (rail.scrollTo) rail.scrollTo({ left: x, behavior: calm ? "auto" : "smooth" }); else rail.scrollLeft = x; }
    function reveal(tab) {
      var edge = 56, l = tab.offsetLeft - rail.offsetLeft, r = l + tab.offsetWidth;
      if (l - edge < rail.scrollLeft) slide(Math.max(0, l - edge));
      else if (r + edge > rail.scrollLeft + rail.clientWidth) slide(r + edge - rail.clientWidth);
    }
    function edges() {
      var more = [];
      if (rail.scrollLeft > 4) more.push("start");
      if (rail.scrollLeft + rail.clientWidth < rail.scrollWidth - 4) more.push("end");
      strip.setAttribute("data-more", more.join(" "));
    }
    if (strip) {
      rail.addEventListener("scroll", edges, { passive: true });
      window.addEventListener("resize", edges);
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(edges);
      edges();
      $$(".smp-nudge", strip).forEach(function (b) {
        b.addEventListener("click", function () { slide(rail.scrollLeft + Number(b.dataset.dir) * rail.clientWidth * .7); });
      });
    }
    tabs.forEach(function (t, i) {
      t.addEventListener("click", function () { show(t); });
      t.addEventListener("keydown", function (e) {
        var j = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
        if (j === undefined) return;
        e.preventDefault();
        show(tabs[(j + tabs.length) % tabs.length], true);
      });
    });
  })();

  /* =====================================================================
     Headline numbers: assets/data/site_facts.json is the one place they live.
       data-fact="key"          shows the number (data-fmt="pct" for a share)
       data-when="key,key"      shown only when every key has a value
       data-unless="key"        shown only while the key has none
     The page is written to read well before this runs, or if it never does.
     ===================================================================== */
  (function () {
    var facts = $$("[data-fact]"), when = $$("[data-when]"), unless = $$("[data-unless]");
    if (!facts.length) return;
    var show = function (F) {
      var has = function (k) { return F[k] !== null && F[k] !== undefined; };
      facts.forEach(function (el) {
        var v = F[el.dataset.fact];
        if (v === null || v === undefined) return;
        el.textContent = el.dataset.fmt === "pct" ? Math.round(v * 100) + "%" : typeof v === "number" ? v.toLocaleString("en-US") : v;
      });
      when.forEach(function (el) { el.hidden = !el.dataset.when.split(",").every(has); });
      unless.forEach(function (el) { el.hidden = has(el.dataset.unless); });
    };
    getJSON("assets/data/site_facts.json").then(function (d) { show(d.facts); }).catch(function () {});
  })();

  /* ---- "How the data flows": the pipeline's own health file, read live ---- */
  (function () {
    var out = $("#flowLive");
    near(out, function () {
      getJSON("https://rshiri.github.io/RSoccer/health.json").then(function (h) {
        var L = h.leagues, sum = function (k) { return L.reduce(function (a, l) { return a + (Number(l[k]) || 0); }, 0); };
        var last = L.map(function (l) { return String(l.data_updated || ""); }).sort().pop().slice(0, 10), day = new Date(last + "T12:00:00");
        if (!sum("played") || isNaN(day)) return;
        var late = sum("overdue"), line = document.createElement("span");
        line.innerHTML = "From the pipeline's health file: <b>" + sum("analysed").toLocaleString("en-US") + "</b> of <b>" + sum("played").toLocaleString("en-US") +
          "</b> matches played this season are analysed, " + (late ? "<b>" + late + "</b> overdue" : "none overdue") + ". Updated " +
          day.toLocaleDateString("en-GB", { day: "numeric", month: "long" }) + ". ";
        out.insertBefore(line, out.firstChild);
        while (line.nextSibling && line.nextSibling.nodeType === 3) out.removeChild(line.nextSibling);
      }).catch(function () {});
    });
  })();

  /* ---- all builds: filter by skill ---- */
  (function () {
    var box = $("#buildFilter"), rows = $$("#buildList > li"), count = $("#buildCount");
    if (!box || !rows.length) return;
    var btns = $$("button", box);
    btns.forEach(function (b) {
      b.addEventListener("click", function () {
        var skill = b.dataset.skill, n = 0;
        btns.forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
        rows.forEach(function (li) {
          var on = !skill || li.dataset.skills.split(" ").indexOf(skill) >= 0;
          li.hidden = !on;
          li.classList.toggle("first-shown", on && n === 0);
          if (on) n++;
        });
        count.textContent = skill ? n + " of " + rows.length : "";
      });
    });
  })();
})();
