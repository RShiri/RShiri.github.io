/* The model of travel/model.py, repeated in the browser. tests/forecast.test.js checks that both give the same numbers. */
(function (root) {
  "use strict";
  var CLUB_K = 10;

  /* How much a position does at a club, as a multiple of the club's league. minus: a player's own totals. */
  function clubRatio(d, club, pos, m, minus) {
    var c = d.clubs[club], w = c[3][pos], rate = d.rates[c[2]] && d.rates[c[2]][pos];
    if (!w || !rate) return 1;
    var n = Math.max(w[0] - (minus ? minus.n90 : 0), 0), total = Math.max(w[m + 1] - (minus ? minus.totals[m] : 0), 0);
    return (total / rate[m] + CLUB_K) / (n + CLUB_K);
  }

  function spread(f, p, base, n90) {
    var s = Math.sqrt(f[3] + f[4] * p / (base * n90));
    return [Math.max(p + f[5] * s, 0), p + f[6] * s];
  }

  /* player: a row of d.players; club: index in d.clubs. One entry per metric, all per 90 minutes. */
  function forecast(d, player, club, n90After) {
    var pos = player[2], from = player[5], to = d.clubs[club][1], stays = player[4] === club, mv = stays ? 0 : 1;
    var me = { n90: player[6], totals: player.slice(7) }, age = ((player[3] === null ? 25 : player[3]) - 25) / 5;
    return d.metrics.map(function (name, m) {
      var f = d.model[name], baseA = d.rates[from][pos][m], baseB = d.rates[to][pos][m];
      var raw = me.totals[m] / me.n90, own = (raw / baseA * me.n90 + f[0]) / (me.n90 + f[0]);
      var old = clubRatio(d, player[4], pos, m, me), now = clubRatio(d, club, pos, m, stays ? me : null);
      var x = [own, age, age * age]
        .concat(d.positions.map(function (g) { return g === pos ? 1 : 0; }))
        .concat(d.leagues.map(function (g) { return (g === to ? 1 : 0) - (g === from ? 1 : 0); }))
        .concat([old, now, mv * own, mv * old, mv * now]);
      var p = f[1];
      for (var i = 0; i < x.length; i++) p += x[i] * f[2][i];
      p = Math.max(p, 0.02);
      var r = spread(f, p, baseB, n90After);
      return { metric: name, before: raw, forecast: p * baseB, low: r[0] * baseB, high: r[1] * baseB, old: old, now: now };
    });
  }
  var api = { forecast: forecast, clubRatio: clubRatio };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.WhatTravels = api;
})(this);
