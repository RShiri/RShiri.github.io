/* Draws the page from out/*.json, the files the last run wrote. No library, no query: everything here is a saved result. */
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var isNum = function (v) { return typeof v === "number"; };
  var fmt = function (v) {
    if (v === null || v === undefined || v === "") return "none";
    if (typeof v === "boolean") return v ? "yes" : "no";
    if (Array.isArray(v)) return v.join(", ");
    return isNum(v) ? v.toLocaleString("en-US", { maximumFractionDigits: 3 }) : String(v);
  };
  var day = function (iso) { return new Date(iso.length > 10 ? iso + "Z" : iso + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }); };

  /* column names of the SQL -> words on the page */
  var WORDS = { xg: "xG", above_xg: "Goals above xG", z: "z", xg_difference: "xG difference", above_line: "Points above the line", set_piece_xg: "Set-piece xG",
    all_xg: "All xG", set_piece_share: "Set-piece share, %", ppda: "PPDA", points_per_match: "Points a match", xg_diff_per_match: "xG difference a match", xg_margin: "xG edge",
    shots_per_90: "Shots per 90", xg_per_shot: "xG a shot", xg_per_90: "xG per 90", goals_per_90: "Goals per 90", won: "Won, %", drawn: "Drawn, %", lost: "Lost, %",
    into_box: "Passes into the box", per_90: "Into the box per 90", club_season: "Club and season", state: "The team is", minutes_at_main: "Minutes for that club", match_id: "Match", player_id: "Player id" };
  var word = function (c) { return WORDS[c] || (c.charAt(0).toUpperCase() + c.slice(1)).replace(/_/g, " "); };

  var COMP = { epl: "Premier League", laliga: "La Liga", ucl: "Champions League", seriea: "Serie A", bundesliga: "Bundesliga", ligue1: "Ligue 1", ligat: "Ligat HaAl" };

  function table(cols, rows, opt) {
    opt = opt || {};
    var ci = cols.indexOf("competition");
    if (ci >= 0) rows = rows.map(function (r) { r = r.slice(); r[ci] = COMP[r[ci]] || r[ci]; return r; });
    var num = cols.map(function (_, i) { return rows.length > 0 && rows.every(function (r) { return r[i] === null || isNum(r[i]); }); });
    return "<thead><tr>" + cols.map(function (c, i) { return '<th scope="col"' + (num[i] ? ' class="n"' : "") + ">" + esc(opt.raw ? c : word(c)) + "</th>"; }).join("") + "</tr></thead><tbody>" +
      rows.map(function (r, ri) {
        return "<tr" + (opt.sum && ri === rows.length - 1 ? ' class="sum"' : "") + ">" + r.map(function (v, i) {
          return i === 0 ? '<th scope="row">' + esc(fmt(v)) + "</th>" : "<td" + (num[i] ? ' class="n"' : "") + ">" + esc(fmt(v)) + "</td>";
        }).join("") + "</tr>";
      }).join("") + "</tbody>";
  }
  var scroller = function (label, inner) { return '<div class="scroll" tabindex="0" role="region" aria-label="' + esc(label) + '"><table>' + inner + "</table></div>"; };

  /* ---------------------------------------------------------------- SQL colours */
  var SQL = /(--[^\n]*)|('(?:[^']|'')*')|\b(\d+(?:\.\d+)?)\b|\b(SELECT|FROM|JOIN|LEFT|FULL|CROSS|ON|USING|WHERE|GROUP|ORDER|BY|HAVING|LIMIT|AS|WITH|OVER|PARTITION|WINDOW|FILTER|CASE|WHEN|THEN|ELSE|END|AND|OR|NOT|IS|NULL|IN|BETWEEN|DISTINCT|UNION|ALL|DESC|ASC|VALUES|EXISTS)\b/g;
  function colour(sql) {
    var out = "", at = 0;
    sql.replace(SQL, function (m, c, s, d, k, i) {
      out += esc(sql.slice(at, i)) + '<span class="' + (c ? "c" : s ? "s" : d ? "d" : "k") + '">' + esc(m) + "</span>";
      at = i + m.length;
      return m;
    });
    return out + esc(sql.slice(at));
  }

  /* ---------------------------------------------------------------- top */
  function tiles(c) {
    var t = c.total;
    $("tiles").innerHTML = [[t.matches_with_events, "matches with every shot and pass"], [t.shots, "shots"], [t.passes, "passes"], [t.players, "players"], [t.clubs, "clubs"]]
      .map(function (x) { return "<div><dt>" + x[1] + "</dt><dd>" + (x[0] >= 1e6 ? (x[0] / 1e6).toFixed(1) + "M" : fmt(x[0])) + "</dd></div>"; }).join("");
  }

  /* ---------------------------------------------------------------- lineage */
  function flow(run) {
    var FILES = [["files.match", "One file per match", run.bronze, ["match_"]], ["files.season", "One file per season", run.bronze, ["season_"]], ["files.competition", "One file per competition", run.bronze, ["competitions"]]];
    var nodes = {}, bronzeAbout = { match_headers: "One row per match file: teams, date, extra time, penalties.", match_shots: "Every shot as the match file has it, in JSON.", match_goals: "Every goal, own goals included.",
      match_lineups: "Every player of both line-ups.", match_passes: "Every pass, in columns.", season_matches: "The fixture list of each season.", season_standings: "The published table.",
      season_players: "The published season totals per player.", season_shots: "The season's shots again, from the other file: used to check the first.", competitions: "Names, ids and points deductions." };
    FILES.forEach(function (f) { nodes[f[0]] = { label: f[1], about: { "files.match": "Packed JavaScript files with shots, goals, passes and line-ups.", "files.season": "Fixtures, table, player totals and shots of a season.", "files.competition": "Names, ids and rules of a competition." }[f[0]], inputs: [], rows: null }; });
    run.bronze.forEach(function (b) {
      var n = b.table.slice(7), from = FILES.filter(function (f) { return f[3].some(function (p) { return n.indexOf(p) === 0; }); })[0];
      nodes[b.table] = { label: n.replace(/_/g, " "), about: bronzeAbout[n], inputs: from ? [from[0]] : [], rows: b.rows };
    });
    run.models.forEach(function (m) { nodes[m.model] = { label: m.model.split(".")[1].replace(/_/g, " "), about: m.description, grain: m.grain, inputs: m.inputs, rows: m.rows }; });
    var stages = [["files", "Files", fmt(run.files.files) + " files, " + Math.round(run.files.bytes / 1e6) + " MB"], ["bronze", "Bronze", "The records as they came, with the file each came from"],
      ["silver", "Silver", "Typed, one row per thing, one id per club and player"], ["gold", "Gold", "Tables built to answer a question"]];
    var short = function (n) { return n === null ? "" : n >= 1e6 ? (n / 1e6).toFixed(1) + "M" : n >= 1e4 ? Math.round(n / 1e3) + "k" : fmt(n); };
    $("flow").innerHTML = stages.map(function (s) {
      return '<div class="stage"><h3>' + s[1] + "</h3><p>" + esc(s[2]) + "</p><ul>" + Object.keys(nodes).filter(function (k) { return k.indexOf(s[0] + ".") === 0; }).map(function (k) {
        return '<li><button type="button" class="node" aria-pressed="false" data-k="' + k + '"><span>' + esc(nodes[k].label) + "</span><b>" + short(nodes[k].rows) + "</b></button></li>";
      }).join("") + "</ul></div>";
    }).join("");
    var outs = {};
    Object.keys(nodes).forEach(function (k) { nodes[k].inputs.forEach(function (i) { (outs[i] = outs[i] || []).push(k); }); });
    var walk = function (k, next, seen) { next(k).forEach(function (n) { if (!seen[n]) { seen[n] = 1; walk(n, next, seen); } }); return seen; };
    var names = function (list) { return list.map(function (k) { return esc(k.indexOf("files.") === 0 ? nodes[k].label.toLowerCase() : k); }).join(", "); };
    function pick(k) {
      var up = walk(k, function (x) { return nodes[x] ? nodes[x].inputs : []; }, {}), down = walk(k, function (x) { return outs[x] || []; }, {}), n = nodes[k];
      $("flow").classList.add("picked");
      $("flow").querySelectorAll(".node").forEach(function (b) {
        b.setAttribute("aria-pressed", b.dataset.k === k);
        b.classList.toggle("up", !!up[b.dataset.k]); b.classList.toggle("down", !!down[b.dataset.k]);
      });
      $("flow-info").innerHTML = "<p><b>" + esc(n.label) + "</b>" + (n.rows === null ? "" : ", " + fmt(n.rows) + " rows") + ". " + esc(n.about || "") + (n.grain ? " One row per " + esc(n.grain) + "." : "") + "</p>" +
        (n.inputs.length ? "<p>Reads " + names(n.inputs) + ".</p>" : "") + "<p>" + ((outs[k] || []).length ? "Read by " + names(outs[k]) + "." : "Nothing reads it but the checks and the questions.") + "</p>";
    }
    $("flow").addEventListener("click", function (e) { var b = e.target.closest(".node"); if (b) pick(b.dataset.k); });
    pick("silver.shots");
  }

  /* ---------------------------------------------------------------- questions */
  function ask(qs, run) {
    $("ask-date").textContent = ", on " + day(run.started_utc);
    $("ask-list").innerHTML = qs.map(function (q) { return '<li><button type="button" aria-pressed="false" data-id="' + q.id + '">' + esc(q.title) + "</button></li>"; }).join("");
    $("ask-select").innerHTML = qs.map(function (q) { return '<option value="' + q.id + '">' + esc(q.title) + "</option>"; }).join("");
    function show(id, keep) {
      var q = qs.filter(function (x) { return x.id === id; })[0] || qs[0];
      var li = q.columns.indexOf(q.label), vi = q.columns.indexOf(q.value), max = Math.max.apply(null, q.rows.map(function (r) { return Math.abs(r[vi]); })) || 1;
      $("ask-list").querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.id === q.id); });
      $("ask-select").value = q.id;
      $("answer").innerHTML = "<h3>" + esc(q.title) + '</h3><p class="says">' + esc(q.answer) + '</p><p class="measure">' + esc(word(q.value)) + "</p>" +
        '<ul class="bars">' + q.rows.map(function (r) {
          return "<li><span>" + esc(fmt(r[li])) + '</span><span class="t" aria-hidden="true"><span class="f" style="width:' + (100 * Math.abs(r[vi]) / max).toFixed(1) + '%"></span></span><b>' + esc(fmt(r[vi])) + "</b></li>";
        }).join("") + "</ul>" + scroller("Full result: " + q.title, table(q.columns, q.rows)) + '<p class="note">' + esc(q.note) + "</p>" +
        '<div class="sql"><div class="sql-head"><span>The SQL behind it</span><button type="button" class="copy">Copy</button></div><pre tabindex="0" aria-label="SQL"><code>' + colour(q.sql) + "</code></pre></div>";
      $("answer").querySelector(".copy").addEventListener("click", function () { copy(this, q.sql); });
      if (keep) $("ask-status").textContent = "Showing: " + q.title;
      if (keep) try { history.replaceState(null, "", "#ask-" + q.id); } catch (e) { /* a sandboxed frame */ }
    }
    $("ask-list").addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) show(b.dataset.id, true); });
    $("ask-select").addEventListener("change", function () { show(this.value, true); });
    show((/^#ask-(.+)$/.exec(location.hash) || [])[1]);
  }
  function copy(btn, text) {
    var done = function (ok) { btn.textContent = ok ? "Copied" : "Select and copy"; setTimeout(function () { btn.textContent = "Copy"; }, 2000); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
    else done(false);
  }

  /* ---------------------------------------------------------------- checks */
  function quality(cs) {
    var bad = cs.filter(function (c) { return c.status === "fail"; }), known = cs.filter(function (c) { return c.status === "known finding"; }), ok = cs.filter(function (c) { return c.status === "pass"; });
    $("checks-lead").textContent = "A check is a query that returns the rows that break a rule. Of " + cs.length + ", " + ok.length + " return nothing. " + known.length +
      " return rows that are already known, and each one below says what is behind them. " + (bad.length ? bad.length + " found something new that has not been explained yet." : "If one of them returns a row more than last time, the run fails.");
    known.sort(function (a, b) { return rank(a) - rank(b); });
    $("findings").innerHTML = bad.concat(known).map(function (c) {
      return '<article class="finding' + (c.status === "fail" ? " fail" : "") + '"><div class="count">' + fmt(c.rows) + "<small>" + (c.rows === 1 ? "row breaks" : "rows break") + " the rule</small></div><div><h3>" + esc(c.title) + "</h3><p>" +
        esc(c.finding || "New rows since the last look.") + "</p><details><summary>" + (c.rows > c.sample.length ? "First " + c.sample.length + " rows" : c.rows === 1 ? "The row" : "The rows") + "</summary>" +
        scroller("Rows for: " + c.title, table(c.columns, c.sample)) + "</details></div></article>";
    }).join("");
    $("h-passed").textContent = ok.length + " checks with nothing to report";
    $("passed").innerHTML = ok.map(function (c) { return "<li>" + esc(c.title) + "</li>"; }).join("");
  }
  /* the findings that change an answer first */
  var FIRST = ["season_totals_at_right_club", "table_equals_results", "score_equals_goals", "match_file_date", "xg_calibrated", "played_matches_have_events"];
  function rank(c) { var i = FIRST.indexOf(c.check); return i < 0 ? 99 : i; }

  /* ---------------------------------------------------------------- runs and counts */
  function runs(hist, run) {
    $("runs").innerHTML = table(["Started (UTC)", "Source commit", "Files loaded", "Files skipped", "Tables built", "Tables skipped", "Checks failed", "Seconds"], hist.map(function (h) {
      return [h.started_utc.replace("T", " ").slice(0, 16), h.source || "unknown", h.files.new + h.files.changed, h.files.unchanged, h.models_built, h.models_unchanged, h.checks.fail, h.seconds.total];
    }), { raw: true });
    $("run-note").textContent = "Newest first. Run by hand on DuckDB " + run.duckdb + " and Python " + run.python + ", last on " + day(run.started_utc) + ".";
    $("built").innerHTML = table(["Table", "Rows", "Seconds to build"], run.models.map(function (m) { return [m.model, m.rows, m.seconds]; }), { raw: true });
  }
  function counts(c) {
    var keys = ["seasons", "matches_played", "matches_with_events", "shots", "goals", "passes", "players", "clubs"], t = c.total;
    $("counts-lead").textContent = fmt(t.matches_played) + " played matches up to " + day(c.as_of) + ". " + fmt(t.matches_with_events) + " have events; for the rest there is only a result.";
    $("counts").innerHTML = table(["Competition", "Seasons", "Played", "With events", "Shots", "Goals", "Passes", "Players", "Clubs"],
      c.competitions.map(function (p) { return [p.name].concat(keys.map(function (k) { return p[k]; })); })
        .concat([["Total", null].concat(keys.slice(1).map(function (k) { return t[k]; }))]), { raw: true, sum: true }).replace(/(<tr class="sum">.*?<\/th><td class="n">)none/, "$1");
  }

  function get(n) { return fetch("out/" + n + ".json").then(function (r) { if (!r.ok) throw new Error(n + ".json: " + r.status); return r.json(); }); }
  Promise.all(["run", "counts", "checks", "questions", "history"].map(get)).then(function (d) {
    tiles(d[1]); flow(d[0]); ask(d[3], d[0]); quality(d[2]); runs(d[4], d[0]); counts(d[1]);
    document.documentElement.setAttribute("data-ready", "");
  }).catch(function (e) {
    $("answer").innerHTML = '<p>The results did not load. They are plain files in <a href="https://github.com/RShiri/rshiri.github.io/tree/main/data-platform/out">data-platform/out</a>.</p>';
    if (window.console) console.error(e);
  });
})();
