(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var NAMES = { shots: "Shots", key_passes: "Chances created", dribbles: "Dribbles completed", passes: "Passes", interceptions: "Interceptions", aerials_won: "Headers won", clearances: "Clearances" };
  var SMALL = { shots: "shots", key_passes: "chances created", dribbles: "dribbles", passes: "passes", interceptions: "interceptions", aerials_won: "headers won", clearances: "clearances" };
  var MANY = { CB: "centre-backs", FB: "full-backs", CM: "midfielders", AM: "attacking midfielders", W: "wingers", FW: "forwards" };
  var ONE = { CB: "Centre-back", FB: "Full-back", CM: "Midfielder", AM: "Attacking midfielder", W: "Winger", FW: "Forward" };
  var LEAGUE = { ENG1: "Premier League", ENG2: "Championship", ESP1: "LaLiga", ITA1: "Serie A", GER1: "Bundesliga", FRA1: "Ligue 1", NED1: "Eredivisie", BEL1: "Belgian Pro League", POR1: "Primeira Liga", ARG1: "Argentina", BRA1: "Brazil" };
  var STARTERS = ["1297165", "906937", "675088", "1477878"];
  var moves = [], any = null, loading = null, chosen = null, summary = null;

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function num(v, m) { return m === "passes" ? String(Math.round(v)) : v.toFixed(1); }
  function pct(v) { return Math.round(v * 100) + "%"; }
  function get(name) { return fetch("out/page/" + name).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function press(on, off) { on.setAttribute("aria-pressed", "true"); off.setAttribute("aria-pressed", "false"); }

  /* One row: where he was, the range, the forecast, and what happened if it did. */
  function row(m, r) {
    var top = Math.max(r.high, r.before, r.actual || 0) * 1.06, at = function (v) { return (100 * v / top).toFixed(1) + "%"; };
    var inside = r.actual === undefined ? null : r.actual >= r.low - 0.005 && r.actual <= r.high + 0.005;
    var words = NAMES[m] + ": " + num(r.before, m) + " last season, " + num(r.forecast, m) + " expected, range " + num(r.low, m) + " to " + num(r.high, m) +
      (inside === null ? "" : ", " + num(r.actual, m) + " so far, " + (inside ? "inside the range" : "outside the range"));
    return '<li><span class="sr">' + words + '</span><div aria-hidden="true"><div class="r-top"><b>' + NAMES[m] + "</b><span>" + num(r.before, m) + " → <strong>" + num(r.forecast, m) + "</strong> <small>(" +
      num(r.low, m) + " to " + num(r.high, m) + ")</small></span></div>" +
      '<div class="bar"><i class="band" style="left:' + at(r.low) + ";width:" + (100 * (r.high - r.low) / top).toFixed(1) + '%"></i><i class="was" style="left:' + at(r.before) + '"></i><i class="exp" style="left:' + at(r.forecast) + '"></i>' +
      (inside === null ? "" : '<i class="did' + (inside ? "" : " out") + '" style="left:' + at(r.actual) + '"></i>') + "</div>" +
      (inside === null ? "" : '<p class="did-text' + (inside ? "" : " out") + '">' + num(r.actual, m) + " so far" + (inside ? "" : ", outside the range") + "</p>") + "</div></li>";
  }

  function compared(v) { var d = Math.round((v - 1) * 100); return Math.abs(d) < 3 ? "about as many passes as" : Math.abs(d) + "% " + (d > 0 ? "more" : "fewer") + " passes than"; }
  function because(pos, a, b, old, now) {
    return "<p class=\"why\"><b>Why passes change:</b> last season the other " + MANY[pos] + " at " + esc(a) + " made " + compared(old) + " is usual in their league. At " + esc(b) + " they made " + compared(now) + " usual.</p>";
  }
  function legend(real) {
    return '<p class="key"><span class="k was"></span>last season <span class="k exp"></span>expected <span class="k band"></span>80% range' + (real ? ' <span class="k did"></span>so far' : "") + "</p>";
  }

  function showReal(id) {
    var x = moves.filter(function (q) { return q.id === id; })[0] || moves[0];
    var rows = summary.metrics.map(function (m, i) { var v = x.v[i]; return { m: m, r: { before: v[0], forecast: v[1], low: v[2], high: v[3], actual: v[4] } }; });
    var ok = rows.filter(function (q) { return q.r.actual >= q.r.low - 0.005 && q.r.actual <= q.r.high + 0.005; }).length;
    $("real").value = x.id;
    [].forEach.call($("quick").children, function (b) { b.setAttribute("aria-pressed", String(b.value === x.id)); });
    $("card").innerHTML = "<h3>" + esc(x.name) + "</h3><p class=\"route\">" + ONE[x.pos] + ". " + esc(x.from[0]) + " → " + esc(x.to[0]) + "</p>" +
      "<p class=\"says\">" + ok + " of 7 numbers landed inside the range.</p>" + legend(true) +
      '<ul class="rows">' + rows.map(function (q) { return row(q.m, q.r); }).join("") + "</ul>" +
      because(x.pos, x.from[0], x.to[0], x.pass_share[0], x.pass_share[1]) +
      '<p class="note">Per 90 minutes. "So far" is ' + x.after.toFixed(1) + " full matches from 15 October to 21 December 2026. The range is for that many matches.</p>";
  }

  function showAny() {
    if (!any || !chosen) { $("card").innerHTML = "<p>" + (any ? "Type a name and choose a club." : "Loading the players…") + "</p>"; return; }
    var club = +$("where").value, c = any.clubs[club], list = WhatTravels.forecast(any, chosen, club, any.season);
    var a = chosen[5], b = c[1], stays = chosen[4] === club, n = a === b ? any.same_league : any.routes[a + ">" + b] || 0;
    var proof = stays ? "He is already there, so this is a forecast for staying." : a === b ? "Learned from " + n + " earlier moves inside one league." :
      n === 0 ? "Thin evidence: no player in the data made this move between leagues before. The number leans on moves through other leagues." :
      (n < 5 ? "Thin evidence: only " : "Learned from ") + n + " earlier " + (n === 1 ? "move" : "moves") + " from " + LEAGUE[a] + " to " + LEAGUE[b] + ", and the moves between other leagues.";
    var known = c[3][chosen[2]];
    $("card").innerHTML = "<h3>" + esc(chosen[1]) + "</h3><p class=\"route\">" + ONE[chosen[2]] + ". " + esc(any.clubs[chosen[4]][0]) + " → " + esc(c[0]) + "</p>" +
      '<p class="says' + (n < 5 && !stays ? " thin" : "") + '">' + proof + "</p>" + legend(false) +
      '<ul class="rows">' + list.map(function (r) { return row(r.metric, r); }).join("") + "</ul>" +
      (stays ? "" : known ? because(chosen[2], any.clubs[chosen[4]][0], c[0], list[3].old, list[3].now) : "<p class=\"why\"><b>Not in the forecast:</b> " + esc(c[0]) + " have no last season in the data for this position, so an average club of the league is used.</p>") +
      '<p class="note">Per 90 minutes. The range is for ' + any.season + " full matches, if he plays them.</p>";
  }

  function plain(s) { return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/ø/gi, "o").replace(/ł/gi, "l").replace(/ı/g, "i").toLowerCase(); }
  function find() {
    var q = plain($("who").value.trim()), ul = $("found");
    if (!any || q.length < 2) { ul.hidden = true; $("who").setAttribute("aria-expanded", "false"); return; }
    var hit = any.players.filter(function (p) { return p.key.indexOf(q) >= 0; }).sort(function (a, b) { return b[6] - a[6]; }).slice(0, 7);
    ul.innerHTML = hit.length ? hit.map(function (p) { return '<li role="option" aria-selected="false" tabindex="-1" data-id="' + p[0] + '">' + esc(p[1]) + " <small>" + esc(any.clubs[p[4]][0]) + "</small></li>"; }).join("")
      : '<li class="none">No one by that name played 10 full matches in these nine leagues in 2025-26. Israel, Argentina and Brazil are not included here.</li>';
    ul.hidden = false; $("who").setAttribute("aria-expanded", "true");
  }
  function take(li) {
    if (!li || !li.dataset.id) return;
    chosen = any.players.filter(function (p) { return p[0] === li.dataset.id; })[0];
    $("who").value = chosen[1]; $("found").hidden = true; $("who").setAttribute("aria-expanded", "false"); showAny();
  }

  function needAny() {
    if (!loading) loading = get("anyone.json").then(function (d) {
      d.players.forEach(function (p) { p.key = plain(p[1]); });
      any = d;
      var by = {};
      d.clubs.forEach(function (c, i) { if (c[1]) (by[c[1]] = by[c[1]] || []).push([c[0], i]); });
      $("where").innerHTML = Object.keys(LEAGUE).filter(function (l) { return by[l] && l !== "ARG1" && l !== "BRA1"; }).map(function (l) {
        return '<optgroup label="' + LEAGUE[l] + '">' + by[l].map(function (c) { return '<option value="' + c[1] + '">' + esc(c[0]) + "</option>"; }).join("") + "</optgroup>"; }).join("");
      chosen = d.players.filter(function (p) { return p[0] === "906937"; })[0] || d.players[0];
      $("who").value = chosen[1];
      d.clubs.forEach(function (c, i) { if (c[0] === "Bayern München" && c[1]) $("where").value = String(i); });
      showAny();
    }).catch(function () { loading = null; $("card").innerHTML = "<p>The players did not load. Check the connection and choose “What if” again.</p>"; });
    showAny();
  }

  function kept(which) {
    var k = summary.kept, order = summary.metrics.slice().sort(function (a, b) { return (k[b].stayed.learned.kept - k[b].moved.learned.kept) - (k[a].stayed.learned.kept - k[a].moved.learned.kept); });
    $("kept").innerHTML = '<ul class="kept">' + order.map(function (m) {
      var s = k[m].stayed[which], v = k[m].moved[which], a = Math.min(s.kept, v.kept), b = Math.max(s.kept, v.kept), at = function (x) { return (100 * Math.min(x, 1)).toFixed(1) + "%"; };
      return '<li><span class="t">' + NAMES[m] + '</span><span class="line" aria-hidden="true"><i class="gap" style="left:' + at(a) + ";width:" + (100 * (b - a)).toFixed(1) + '%"></i><i class="p stay" style="left:' + at(s.kept) + '"></i><i class="p move" style="left:' + at(v.kept) + '"></i></span><span class="v"><span class="sr">stayed </span>' + pct(s.kept) + ' <span aria-hidden="true">→</span><span class="sr">, changed club </span> <b>' + pct(v.kept) + "</b></span></li>"; }).join("") + "</ul>";
    var p = k.passes;
    $("kept-note").textContent = (which === "learned" ? "Seasons 2024 to 2025-26: " : "Matches from 15 October to 21 December 2026, five leagues: ") + p.stayed[which].n.toLocaleString("en") + " players who stayed and " + p.moved[which].n + " who changed club. Passing, changed club: " +
      pct(p.moved[which].kept) + ", 90% interval " + pct(p.moved[which].low) + " to " + pct(p.moved[which].high) + ". Players who stay lose some too, because part of a very good season is luck.";
  }

  function tables() {
    var s = summary.score, e = s.movers.error, g = s.by_metric_over_pulled, c = s.movers.coverage;
    $("errors").innerHTML = "<thead><tr><th>Per 90</th><th class=\"n\">Forecast</th><th class=\"n\">Simple rule</th><th class=\"n\">Repeats</th><th class=\"n\">Average</th><th class=\"n\">Against simple rule</th><th class=\"n\">In range</th></tr></thead><tbody>" +
      summary.metrics.map(function (m) { return "<tr><th>" + NAMES[m] + "</th>" + ["model", "pulled", "same", "average"].map(function (k) { return '<td class="n">' + e[m][k].toFixed(3) + "</td>"; }).join("") +
        '<td class="n">' + (g[m][0] >= 0 ? pct(g[m][0]) + " less" : pct(-g[m][0]) + " more") + '</td><td class="n">' + pct(c[m]) + "</td></tr>"; }).join("") + "</tbody>";
    var N = { touches: "Touches", fouls: "Fouls", tackles: "Tackles", xg: "xG", xa: "xA" };
    $("agree").innerHTML = "<thead><tr><th>Number</th><th class=\"n\">Ratio</th><th class=\"n\">Identical</th><th>Verdict</th></tr></thead><tbody>" +
      summary.suppliers.metrics.map(function (m) { return "<tr" + (m.passes ? "" : ' class="bad"') + "><th>" + (NAMES[m.metric] || N[m.metric]) + '</th><td class="n">' + m.ratio.toFixed(3) + '</td><td class="n">' + (100 * m.identical).toFixed(1) + "%</td><td>" + (!m.passes ? "Left out" : m.used ? "Used" : "Not used") + "</td></tr>"; }).join("") + "</tbody>";
  }

  Promise.all([get("summary.json"), get("moves.json")]).then(function (d) {
    summary = d[0]; moves = d[1];
    $("real").innerHTML = moves.map(function (x) { return '<option value="' + x.id + '">' + esc(x.name + ": " + x.from[0] + " → " + x.to[0]) + "</option>"; }).join("");
    $("quick").innerHTML = STARTERS.map(function (id) { var x = moves.filter(function (q) { return q.id === id; })[0]; return x ? '<button type="button" value="' + id + '">' + esc(x.name) + "</button>" : ""; }).join("");
    showReal(STARTERS[0]); kept("learned"); tables();
    $("quick").addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) showReal(b.value); });
    $("real").addEventListener("change", function () { showReal(this.value); });
    $("tab-real").addEventListener("click", function () { press(this, $("tab-any")); $("pick-real").hidden = false; $("pick-any").hidden = true; showReal($("real").value); });
    $("tab-any").addEventListener("click", function () { press(this, $("tab-real")); $("pick-real").hidden = true; $("pick-any").hidden = false; needAny(); });
    $("s-learned").addEventListener("click", function () { press(this, $("s-repeat")); kept("learned"); });
    $("s-repeat").addEventListener("click", function () { press(this, $("s-learned")); kept("repeat"); });
    $("where").addEventListener("change", showAny);
    $("who").addEventListener("input", find);
    $("who").addEventListener("focus", function () { this.select(); });
    $("who").addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { var f = $("found").querySelector("[data-id]"); if (f && !$("found").hidden) { e.preventDefault(); f.focus(); } }
      else if (e.key === "Enter") { e.preventDefault(); if (!$("found").hidden) take($("found").querySelector("[data-id]")); }
      else if (e.key === "Escape") $("found").hidden = true;
    });
    $("found").addEventListener("click", function (e) { take(e.target.closest("li")); });
    $("found").addEventListener("keydown", function (e) {
      var li = document.activeElement;
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); take(li); $("who").focus(); $("found").hidden = true; }
      else if (e.key === "ArrowDown" && li.nextElementSibling) { e.preventDefault(); li.nextElementSibling.focus(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); (li.previousElementSibling || $("who")).focus(); }
    });
  }).catch(function () {
    $("card").innerHTML = '<p>The results did not load. They are plain files in the <a href="https://github.com/RShiri/rshiri.github.io/tree/main/what-travels/out/page">what-travels folder</a>.</p>';
  });
})();
