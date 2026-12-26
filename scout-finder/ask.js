/* Scout Finder: a scout's question in plain words -> a structured query -> a ranked shortlist.

   This is a fixed set of rules, not an AI model: the same words always give the same query, and
   every word it could not use is reported instead of guessed. It runs in the browser and in node
   (tests/ask.test.js); it knows nothing about the page.

     SFAsk.parse(text, {findPlayer})  -> query
     SFAsk.toText(query)              -> the same query written out; parse(toText(q)) gives q back
     SFAsk.rank(query, players, opts) -> {rows, used, ignored, left, leftGroups}
*/
(function (root, make) {
  if (typeof module === "object" && module.exports) module.exports = make();
  else root.SFAsk = make();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var THIN_MINUTES = 1350;   // fifteen full matches

  /* ---------------------------------------------------------- vocabulary */
  // Traits: what a scout says -> the metrics that carry it. A position is only measured on its own
  // profile metrics, so each trait uses whichever of these the position has.
  var TRAITS = {
    dribbling: { label: "Dribbling", say: "dribbling", metrics: ["dribbles"], words: ["dribbl\\w*", "take[- ]?ons?", "takes? (?:players|men|people|defenders) on", "beats? (?:his|a|their|the) (?:man|marker|opponent|defender)s?", "beats? (?:players|men|defenders|people)", "1 ?v ?1s?", "one[- ](?:on|v|versus)[- ]one"] },
    creating: { label: "Creating chances", say: "creates chances", metrics: ["key_passes", "big_chances_created", "xa"], words: ["creat(?:es?|ing|ive|ivity|or)(?: (?:lots of |many |a lot of |big |good )?chances?)?", "chance[- ]?creat(?:ion|or|ing)", "assists?", "assisting", "key pass(?:es|ing)?", "xa", "expected assists", "playmak(?:er|ing)", "vision", "final ball", "sets? up (?:goals|chances|shots|team-?mates)"] },
    scoring: { label: "Goal threat", say: "goal threat", metrics: ["npxg", "xg"], prefer: 1, words: ["scor(?:es?|ing|er)(?: goals)?", "goal[- ]?(?:scor(?:er|ing)|threat)", "goals", "xg", "expected goals", "gets? (?:good |big |into )?(?:good )?chances"] },
    shooting: { label: "Shooting volume", say: "shoots a lot", metrics: ["shots", "shots_on_target"], words: ["shoot(?:s|ing)?(?: a lot| often)?", "shots?(?: volume)?", "shots on target"] },
    box: { label: "Touches in the box", say: "gets into the box", metrics: ["box_touches"], words: ["(?:gets?|arriv(?:es|ing)|runs?|active|touches|presence|dangerous) (?:in|into|inside) the (?:box|area)", "box (?:touches|presence)", "penalty box"] },
    crossing: { label: "Crossing", say: "crosses", metrics: ["crosses_accurate"], words: ["cross(?:es|ing|er)?(?: well)?", "deliver(?:y|s)(?: from wide)?"] },
    passing: { label: "Passing", say: "passes well", metrics: ["passes", "pass_pct"], words: ["ball[- ]playing", "pass(?:es|ing|er)?(?: (?:well|a lot|accurately|range))?", "good (?:on|with) the ball", "comfortable on the ball", "distribut(?:es|ion|or)", "circulat(?:es|ion|ing)(?: the ball)?", "pass(?:ing)? (?:accuracy|completion)"] },
    progression: { label: "Passes into the final third", say: "passes into the final third", metrics: ["final_third_passes"], words: ["pass(?:es|ing)? into the final third", "final[- ]third pass(?:es|ing)?", "progress(?:es|ive|ion|ing)?(?: (?:pass(?:es|ing|er)?|the ball|play))*", "breaks? (?:the )?lines", "line[- ]breaking(?: pass(?:es|ing|er)?)?"], noteFor: /^(?:progress|break|line)/, note: "progressive passes are not published for these leagues, so this reads passes into the final third" },
    longballs: { label: "Long passing", say: "long passing", metrics: ["long_balls_accurate"], words: ["long[- ](?:balls?|pass(?:es|ing|er)?|range pass(?:es|ing)?)", "switch(?:es|ing)? (?:the )?play", "diagonals"] },
    ballwinning: { label: "Ball winning", say: "wins the ball", metrics: ["tackles_padj", "interceptions_padj", "recoveries"], words: ["w(?:ins?|inning) (?:the ball|it|possession)(?: back)?", "ball[- ]?w(?:inn(?:er|ing)|in)", "regains?", "recover(?:s|y|ies)(?: the ball)?", "ball recoveries", "destroyer", "breaks? up play"] },
    pressing: { label: "Ball winning", say: "presses", as: "ballwinning", metrics: ["tackles_padj", "interceptions_padj", "recoveries"], words: ["press(?:es|ing|er)?(?: (?:high|hard|well))?", "counter[- ]?press(?:es|ing)?", "work[- ]?rate", "hard[- ]?working"], note: "pressures are not in the data, so pressing reads tackles, interceptions and recoveries" },
    tackling: { label: "Tackling", say: "tackles", metrics: ["tackles_padj"], words: ["tackl(?:es?|ing|er)(?: (?:well|a lot|hard))?"] },
    intercepting: { label: "Interceptions", say: "intercepts", metrics: ["interceptions_padj"], words: ["intercept(?:s|ing|ions?)", "reads? the game", "anticipat(?:es|ion)"] },
    defending: { label: "Defending", say: "defends well", metrics: ["tackles_padj", "interceptions_padj", "ground_duel_pct"], words: ["defen(?:ds?|ding|sively)(?: (?:well|solid|strong|good))?", "defensive(?:ly)? (?:work|solid|strong|good|actions)", "(?:solid|strong|good) (?:defensively|in defence|at the back)"] },
    duels: { label: "Ground duels won", say: "wins ground duels", metrics: ["ground_duel_pct"], words: ["(?:wins? )?(?:ground |his |their )?duels?(?: won)?", "(?:doesn't|does not|rarely|never) loses? (?:his |the |a |many )?(?:duels?|challenges?)", "strong in (?:the )?(?:tackle|duels|challenges)"] },
    aerial: { label: "In the air", say: "strong in the air", metrics: ["aerials_won", "aerial_pct"], words: ["(?:strong|good|great|dominant|dominates|wins?|win everything) in the air", "aerial(?:s|ly)?(?: (?:duels?|strong|dominant|threat|ability|presence))*", "(?:wins? )?header(?:s)?", "heading", "target[- ](?:man|men|forward)"] },
    blocking: { label: "Blocks and clearances", say: "blocks and clears", metrics: ["blocks", "clearances"], words: ["blocks?(?: and clears?)?(?: shots)?", "clear(?:s|ances?)(?: (?:the ball|his lines))?", "last[- ]ditch"] },
    retention: { label: "Keeping the ball", say: "keeps the ball", metrics: ["dispossessed", "pass_pct"], words: ["keeps? (?:hold of )?(?:the ball|possession|it)(?: well)?", "(?:doesn'?t|does not|rarely|never) (?:lose|loses|give away|gives away) (?:the ball|it|possession)", "press[- ]?resist(?:ant|ance)", "ball retention", "retains? (?:the ball|possession)", "tidy(?: on the ball)?", "secure on the ball"] },
    shotstopping: { label: "Shot-stopping", say: "shot-stopping", metrics: ["goals_prevented", "save_pct"], words: ["shot[- ]?stopp(?:er|ing)", "stops? (?:lots of |many )?(?:shots|goals)", "saves?(?: shots)?", "goals prevented", "prevents? goals"] },
    sweeping: { label: "Sweeping behind the defence", say: "sweeps", metrics: ["sweeper_actions"], words: ["sweep(?:s|er|ing)?(?:[- ]keeper)?", "comes? off (?:his|the|their) line"] },
    claiming: { label: "Claiming crosses", say: "claims high balls", metrics: ["high_claims"], words: ["claims? (?:crosses|high balls)", "commands? (?:his|the|their) (?:box|area)", "high claims"] }
  };
  // Words a scout uses that nothing in this data can answer. Said plainly, never approximated.
  var UNSUPPORTED = [
    ["\\b(?:(?:very |really )?(?:fast|quick|pacy|pacey|rapid)|pace|speed|sprint\\w*|athletic\\w*|explosive)\\b", "speed and athleticism need tracking data"],
    ["\\b(?:left|right|both|two|either)[- ]foot(?:ed|er|edness)?\\b|\\b(?:good |strong |weak )?with both feet\\b", "preferred foot is not in the data"],
    ["(?<![\\u20ac$\\u00a3\\d.])\\b(?:(?:at least|over|above|under|below|min(?:imum)?) )?(?:1[.,][5-9]\\d ?m(?:etres?|eters?)?|2[.,][01]\\d ?m(?:etres?|eters?)?|[12]\\d\\d ?cm|[56] ?(?:ft|foot|feet)(?: ?\\d\\d?)?)(?: tall)?\\b(?! ?(?:eur|euros?))|\\b(?:tall|short|height|big and strong|physical(?:ly)?(?: strong)?|strength)\\b", "height and strength are not in the data"],
    ["\\b(?:out of contract|contract\\w*|free (?:agents?|transfer)|expiring|on a free|release clause|available on loan|loan\\w*)\\b", "contracts and availability are not in the data"],
    ["\\b\\d+ ?\\+? ?(?:apps?|appearances|games|matches|starts|caps)\\b", "use minutes instead, for example 1500+ minutes"],
    ["\\b(?:wages?|salary|salaries|on low wages)\\b", "wages are not in the data"],
    ["\\b(?:injur\\w*|fit and available|stays fit)\\b", "injuries are not in the data"],
    ["\\b(?:clinical|finish(?:es|er|ing)?(?: (?:well|chances))?|composed)\\b", "finishing beyond chance quality is mostly luck in one season, so it is not scored; ask for goal threat instead"],
    ["\\b(?:leader\\w*|mentality|character|personality|attitude|professional)\\b", "character is not something these numbers see"],
    ["\\b(?:potential|high ceiling|talent(?:ed)?|wonderkids?|promising|upside)\\b", "potential is a forecast this data does not make; use age and percentiles"],
    ["\\b(?:homegrown|home[- ]grown|eu passport|work permit|passport)\\b", "registration status is not in the data"],
    ["\\b(?:set[- ]pieces?|free[- ]kicks?|corners?|penalt(?:y|ies)|throw[- ]ins?)\\b", "set pieces are not split out in the data"]
  ];
  // Tried in this order ("wide forward" before "forward"). Groups are FotMob's starting slots; a third
  // entry is a trait the word also asks for.
  var POSITIONS = [
    ["(?:target[- ])(?:man|men|forward)s?", ["FW"], "aerial"],
    ["shot[- ]?stoppers?", ["GK"], "shotstopping"],
    ["goal ?keepers?|keepers?|goalies?|\\bgks?\\b", ["GK"]],
    ["wide (?:forwards?|players?|men|man)|inside forwards?|wingers?|\\bwings?\\b(?![- ]?backs?)|\\b[lr]w\\b", ["W"]],
    ["attacking mid(?:field(?:er)?)?s?|number (?:10|ten)s?|no\\.? ?10s?|\\bcams?\\b|\\bams?\\b|second strikers?|trequartistas?", ["AM"]],
    ["(?:centre|center)[- ]?forwards?|strikers?|forwards?|number (?:9|nine)s?|no\\.? ?9s?|\\b9s?\\b(?! ?(?:m|k|%))|\\bcfs?\\b|\\bsts?\\b|goalscorers?", ["FW"]],
    ["(?:defensive|holding|deep[- ]lying) (?:mid(?:field(?:er)?)?s?|playmakers?)|number (?:6|six)(?:es)?|no\\.? ?6s?|\\bc?dms?\\b|anchor(?: ?m[ae]n)?|pivots?|regista", ["DM"]],
    ["(?:central|centre|center|box[- ]to[- ]box) mid(?:field(?:er)?)?s?|number (?:8|eight)s?|no\\.? ?8s?|\\bcms?\\b|box[- ]to[- ]box(?: players?)?", ["CM"]],
    ["(?:centre|center|central)[- ]?(?:backs?|hal(?:f|ves)|defenders?)|\\bcbs?\\b|stoppers?", ["CB"]],
    ["mid(?:field(?:er)?)?s?", ["DM", "CM", "AM"]],
    ["full[- ]?backs?|wing[- ]?backs?|\\b[lr]w?bs?\\b|(?:left|right)[- ]backs?", ["FB"]],
    ["defenders?", ["CB", "FB"]],
    ["attackers?|attacking players?", ["FW", "W", "AM"]]
  ];
  var LEAGUES = [
    [["ENG1"], "Premier League", "english premier league|premier league|\\bepl\\b|\\bprem\\b"],
    [["ENG2"], "Championship", "(?:english |efl )?championship"],
    [["BRA1"], "Brasileir\u00e3o", "brasileirao(?: serie a)?|brazilian (?:serie a|league|top flight)"],
    [["ESP1"], "LaLiga", "la ?liga|spanish (?:league|top flight)"],
    [["ITA1"], "Serie A", "(?:italian )?serie a|italian (?:league|top flight)"],
    [["GER1"], "Bundesliga", "(?:german )?bundesliga|german (?:league|top flight)"],
    [["FRA1"], "Ligue 1", "ligue (?:1|un)|french (?:league|top flight)"],
    [["POR1"], "Liga Portugal", "liga portugal|primeira liga|portuguese (?:league|top flight)"],
    [["NED1"], "Eredivisie", "eredivisie|dutch (?:league|top flight)"],
    [["BEL1"], "Belgian Pro League", "(?:belgian |jupiler )?pro league|jupiler|belgian (?:league|top flight)"],
    [["ARG1"], "Liga Profesional", "liga profesional|argentin(?:e|ian) (?:league|primera|top flight)"],
    [["ISR1"], "Ligat ha'Al", "ligat ha'?al|israeli (?:premier league|league|top flight)"],
    [["ENG1", "ENG2"], "England", "english (?:leagues?|football)"],
    [["ENG1", "ESP1", "ITA1", "GER1", "FRA1"], "Big five", "(?:the )?(?:big|top)[- ](?:five|5)(?: (?:european )?leagues?)?"]
  ];
  // country -> [leagues here, demonym pattern, spelling in the data]
  var COUNTRIES = {
    england: [["ENG1", "ENG2"], "english(?:man|men)?", ["England"]], spain: [["ESP1"], "spanish|spaniards?", ["Spain"]],
    italy: [["ITA1"], "italians?", ["Italy"]], germany: [["GER1"], "germans?", ["Germany"]], france: [["FRA1"], "french(?:man|men)?", ["France"]],
    portugal: [["POR1"], "portuguese", ["Portugal"]], netherlands: [["NED1"], "dutch(?:man|men)?", ["Netherlands"], "(?:the )?netherlands|holland"],
    belgium: [["BEL1"], "belgians?", ["Belgium"]], brazil: [["BRA1"], "brazilians?", ["Brazil"]],
    argentina: [["ARG1"], "argentin(?:e|es|ian|ians)", ["Argentina"]], israel: [["ISR1"], "israelis?", ["Israel"]],
    uruguay: [[], "uruguayans?", ["Uruguay"]], colombia: [[], "colombians?", ["Colombia"]], denmark: [[], "danish|danes?", ["Denmark"]],
    sweden: [[], "swedish|swedes?", ["Sweden"]], norway: [[], "norwegians?", ["Norway"]], japan: [[], "japanese", ["Japan"]],
    morocco: [[], "moroccans?", ["Morocco"]], senegal: [[], "senegalese", ["Senegal"]], nigeria: [[], "nigerians?", ["Nigeria"]],
    ghana: [[], "ghanaians?", ["Ghana"]], "ivory coast": [[], "ivorians?", ["Ivory Coast", "C\u00f4te d'Ivoire"], "ivory coast|cote d'?ivoire"],
    croatia: [[], "croatians?|croats?", ["Croatia"]], serbia: [[], "serbians?|serbs?", ["Serbia"]], austria: [[], "austrians?", ["Austria"]],
    switzerland: [[], "swiss", ["Switzerland"]], scotland: [[], "scottish|scots?", ["Scotland"]], wales: [[], "welsh(?:man|men)?", ["Wales"]],
    ireland: [[], "irish(?:man|men)?", ["Ireland", "Republic of Ireland", "Northern Ireland"], "(?:republic of |northern )?ireland"],
    poland: [[], "polish|poles?", ["Poland"]], turkey: [[], "turkish|turks?", ["Turkiye", "Turkey"], "turkey|turkiye"],
    usa: [[], "americans?", ["USA"], "usa|united states|america"], ecuador: [[], "ecuador(?:ian|ean)s?", ["Ecuador"]],
    paraguay: [[], "paraguayans?", ["Paraguay"]], chile: [[], "chileans?", ["Chile"]], algeria: [[], "algerians?", ["Algeria"]],
    mali: [[], "malians?", ["Mali"]], greece: [[], "greeks?", ["Greece"]], cameroon: [[], "cameroonians?", ["Cameroon"]],
    "south korea": [[], "(?:south )?koreans?", ["South Korea", "Korea Republic"], "(?:south )?korea"], ukraine: [[], "ukrainians?", ["Ukraine"]],
    czechia: [[], "czechs?", ["Czechia"], "czechia|czech republic"], hungary: [[], "hungarians?", ["Hungary"]], mexico: [[], "mexicans?", ["Mexico"]]
  };
  var STOP = ("a an the i im i'm me my we us our you to of and or & plus also but with who whom that which is are be being been was has have having had can could would should " +
    "like looking look looks for find finding show give need needs needed want wants wanted search get gets got some any all every player players footballer footballers profile profiles option options " +
    "someone somebody one ones guy guys man men male person he him his they them their her she it its this these those there here in on at from by as into within around about than then so if not-used " +
    "something anything good great best top nice quality really very quite lot lots well also just only please currently now based playing plays play played league leagues country countries club clubs team teams football " +
    "aged age years year old yo season seasons euro euros eur million worth valued value price priced cost costs costing budget market fee minutes minute mins min per 90 more less least most max maximum minimum " +
    "ideally preferably maybe perhaps possibly bit little type style kind sort new signing signings target targets sign buy list shortlist ranked rank other others another cheaper similar who's whos what where").split(/\s+/);
  var ALL_LEAGUES = ["ENG1", "ESP1", "ITA1", "GER1", "FRA1", "POR1", "NED1", "BEL1", "ENG2", "BRA1", "ARG1", "ISR1"];

  /* ---------------------------------------------------------- helpers */
  function fold(s) {
    return String(s).normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/\u00f8/gi, "o").replace(/\u00df/g, "ss").replace(/\u0142/gi, "l")
      .replace(/[\u2018\u2019`]/g, "'").replace(/[\u2010-\u2015\u2212]/g, "-").toLowerCase();
  }
  var word = function (src) { return new RegExp("(^|[^a-z0-9'])(" + src + ")(?![a-z0-9])", "g"); };
  function uniq(a) { return a.filter(function (x, i) { return a.indexOf(x) === i; }); }
  function millions(v) { var m = v / 1e6; return m >= 1 ? "\u20ac" + (Math.round(m * 100) / 100) + "m" : "\u20ac" + Math.round(v / 1e3) + "k"; }
  function empty() {
    return { groups: [], traits: [], leagues: [], countries: [], ageMin: null, ageMax: null, valueMin: null, valueMax: null, minutesMin: null, minutesMax: null, like: null, notes: [], unknown: [] };
  }

  /* ---------------------------------------------------------- parse */
  function parse(text, ctx) {
    ctx = ctx || {};
    var q = empty(), raw = String(text || "").slice(0, 400), s = " " + fold(raw).replace(/<=|\u2264/g, " at most ").replace(/>=|\u2265/g, " at least ").replace(/</g, " under ").replace(/>/g, " over ").replace(/\s+/g, " ") + " ";
    // Every rule cuts what it used out of s; what is left at the end was not understood.
    function take(re, fn) {
      s = s.replace(re, function (m) {
        var keep = fn.apply(null, arguments);
        return keep === false ? m : " | ";
      });
    }
    function each(src, fn) { take(word(src), function (m, before, hit) { var r = fn(hit); if (r === false) return false; }); }
    var note = function (t) { if (q.notes.indexOf(t) < 0) q.notes.push(t); };
    var unknown = function (w, why) { if (!q.unknown.some(function (u) { return u.text === w; })) q.unknown.push({ text: w, why: why || "" }); };

    // 1. "like Pedri", "similar to Rodri", "a cheaper Bukayo Saka", "replacement for ..."
    var likeRe = /(^|[ ,|])((?:plays? |profile )?(?:just )?like|similar(?: in style)? to|replacements? for|replace|alternatives? to|successors? (?:to|for)|(?:a |another )?cheaper(?: version of)?|(?:the )?next|another) ([^,;|]+)/;
    var m = s.match(likeRe);
    var cheaper = null, likeAge = null;
    if (m) {
      var tail = m[3].trim().split(" "), found = null, used = 0;
      for (var n = Math.min(5, tail.length); n > 0 && !found; n--) {
        var name = tail.slice(0, n).join(" ").replace(/[.?!]+$/, "");
        if (ctx.findPlayer && name.length > 2 && !isWord(name)) { found = ctx.findPlayer(name); if (found) used = n; }
      }
      var strict = /like|similar|replace|alternative|successor/.test(m[2]);
      if (found) {
        q.like = { id: found.id, name: found.name, group: found.group };
        likeAge = found.age;
        if (/cheaper/.test(m[2]) && found.value_eur) cheaper = found;
        s = s.replace(m[0], m[1] + " | " + tail.slice(used).join(" ") + " ");
      } else if (strict && !isWord(tail[0])) {
        var bad = tail.slice(0, stopAt(tail)).join(" ").replace(/[.?!]+$/, "");
        unknown(bad, "no player of that name in this season's data");
        s = s.replace(m[0], m[1] + " | " + tail.slice(stopAt(tail)).join(" ") + " ");
      }
    }

    // 2. negatives on a trait cannot be ranked honestly: a low percentile is not the same as a dislike
    take(/(^|[ |])((?:not|no|without|isn't|doesn't need to|does not need to|don't need|doesn't|does not|can't|cannot|never|rarely|bad at|poor at|poor|weak at|weak) (?!in |from |more |less |older |younger |over |under |above |below |bad)(?:a |any |just )?)([a-z][a-z-]+)/g, function (_, b, neg, w) {
      if (/^(?:lose|loses|give|gives)$/.test(w)) return false;
      unknown((neg + w).trim(), "only leagues can be excluded; a low percentile is not a reason to pick someone");
    });

    // 3. things this data cannot answer
    UNSUPPORTED.forEach(function (u) { take(new RegExp(u[0], "g"), function (hit) { unknown(hit.trim(), u[1]); }); });

    // 4. money, before ages and minutes because "under 10m" is not an age
    var AMT = "(?:\u20ac|eur ?|\u00a3|\\$)? ?(\\d+(?:[.,]\\d+)?) ?(m(?:illion|ill?|n)?|k|thousand)?(?: ?(?:\u20ac(?! ?\\d)|euros?\\b|eur\\b)|\\b)", UP = "(?:under|below|less than|up to|max(?:imum)?(?: of)?|at most|no more than|not more than|within|cheaper than|budget(?: of| is|:)?|for)";
    var DOWN = "(?:over|above|more than|at least|min(?:imum)?(?: of)?|from)";
    function amount(numTxt, unit, whole) {
      var x = parseFloat(numTxt.replace(",", "."));
      if (/^m/.test(unit || "")) return x * 1e6;
      if (unit) return x * 1e3;
      return /\u20ac|eur|\u00a3|\$/.test(whole) ? (x < 1000 ? x * 1e6 : x) : null;
    }
    var currency = function (w) { if (/\u00a3|\$/.test(w)) note("values in the data are in euros"); };
    take(new RegExp("(?:between |from )?" + AMT + " ?(?:-|to|and) ?" + AMT + "(?: (?:value|budget|fee))?", "g"), function (w, a, ua, b, ub) {
      var hi = amount(b, ub, w), lo = amount(a, ua || ub, w); if (hi == null || lo == null) return false;
      q.valueMin = Math.min(lo, hi); q.valueMax = Math.max(lo, hi); currency(w);
    });
    take(new RegExp("\\b" + UP + " " + AMT, "g"), function (w, a, u) { var v = amount(a, u, w); if (v == null) return false; q.valueMax = v; currency(w); });
    take(new RegExp("\\b" + DOWN + " " + AMT, "g"), function (w, a, u) { var v = amount(a, u, w); if (v == null) return false; q.valueMin = v; currency(w); });
    take(new RegExp(AMT + " ?(or less|or under|or below|or cheaper|max(?:imum)?|budget|or more|or over|\\+)?", "g"), function (w, a, u, rel) {
      var v = amount(a, u, w); if (v == null) return false;
      if (/more|over|\+/.test(rel || "")) q.valueMin = v; else { q.valueMax = v; if (!rel) note("\u201c" + w.trim() + "\u201d read as a maximum price"); }
      currency(w);
    });

    if (cheaper && q.valueMax == null) { q.valueMax = Math.max(0, Math.ceil(cheaper.value_eur / 1e5) - 1) * 1e5; note("\u201ccheaper\u201d read as below " + cheaper.name + "'s own value, " + millions(Math.round(cheaper.value_eur / 1e5) * 1e5)); }

    // 5. minutes
    var MIN = " ?(?:league )?(?:minutes?|mins?)\\b(?: (?:played|this season|last season))?", num = function (x) { return parseInt(String(x).replace(/[ ,.]/g, ""), 10); };
    take(new RegExp("\\b(?:under|below|less than|fewer than|at most|max(?:imum)?(?: of)?) (\\d[\\d,]*)" + MIN, "g"), function (_, a) { q.minutesMax = num(a); });
    take(new RegExp("(?:\\b(?:over|above|more than|at least|min(?:imum)?(?: of)?|with|played) )?(\\d[\\d,]*) ?(?:\\+|plus|or more)?" + MIN + "(?: or more|\\+)?", "g"), function (_, a) { q.minutesMin = num(a); });
    each("(?:plays?|playing) (?:regularly|every week|a lot)|regular starters?|regulars?|first[- ]choice|(?:nailed[- ]on )?starters?", function (w) { if (q.minutesMin == null) q.minutesMin = 1800; note("\u201c" + w + "\u201d read as 1,800 minutes or more"); });

    // 6. age
    var YR = "(?: ?(?:years?(?:[- ]olds?)?|yrs?|yo|y\\/o)(?: old| of age)?)?", age = function (x) { x = +x; return x >= 14 && x <= 45 ? x : null; };
    take(new RegExp("\\b(?:aged? |between |from )*(\\d\\d) ?(?:-|to|and) ?(\\d\\d)\\b" + YR, "g"), function (_, a, b) { if (!age(a) || !age(b)) return false; q.ageMin = Math.min(a, b); q.ageMax = Math.max(a, b); });
    take(new RegExp("\\b(?:under|below|younger than|less than)(?: the age of)?[- ]?(\\d\\d)s?\\b" + YR, "g"), function (_, a) { if (!age(a)) return false; q.ageMax = a - 1; });
    take(/\bu-?(\d\d)s?\b/g, function (_, a) { if (!age(a)) return false; q.ageMax = a - 1; });
    take(new RegExp("\\b(?:over|above|older than|more than)(?: the age of)? (\\d\\d)\\b" + YR, "g"), function (_, a) { if (!age(a)) return false; q.ageMin = +a + 1; });
    take(new RegExp("\\b(?:aged? )?(?:max(?:imum)? (?:age )?(?:of )?|at most |no older than |up to )(?:age )?(\\d\\d)\\b" + YR, "g"), function (_, a) { if (!age(a)) return false; q.ageMax = +a; });
    take(new RegExp("\\b(?:at least |min(?:imum)? (?:age )?(?:of )?)(\\d\\d)\\b" + YR, "g"), function (_, a) { if (!age(a)) return false; q.ageMin = +a; });
    take(new RegExp("\\b(?:aged? )?(\\d\\d)" + YR + " ?(?:(?:or|and) (?:younger|under|below)|max(?:imum)?)", "g"), function (_, a) { if (!age(a)) return false; q.ageMax = +a; });
    take(new RegExp("\\b(?:aged? )?(\\d\\d)" + YR + " ?(?:(?:or|and) (?:older|over|above)|\\+)", "g"), function (_, a) { if (!age(a)) return false; q.ageMin = +a; });
    take(/\b(?:aged?|age is) (\d\d)\b(?: years?(?: old)?)?/g, function (_, a) { if (!age(a)) return false; q.ageMin = q.ageMax = +a; });
    take(/\b(\d\d)[- ]?(?:years?[- ]olds?|yo|y\/o)\b/g, function (_, a) { if (!age(a)) return false; q.ageMin = q.ageMax = +a; });
    each("younger", function () {
      if (q.ageMax != null) return; if (!likeAge) return false;
      q.ageMax = likeAge - 1; note("\u201cyounger\u201d read as younger than " + q.like.name + " (" + likeAge + ")"); });
    each("young(?:sters?)?|teen(?:ager|age)s?", function (w) {
      var t = /^teen/.test(w) ? 19 : 23; if (q.ageMax == null) { q.ageMax = t; note("\u201c" + w + "\u201d read as " + t + " or younger"); } });
    each("experienced|veterans?", function (w) { if (q.ageMin == null) { q.ageMin = 28; note("\u201c" + w + "\u201d read as 28 or older"); } });
    each("cheap|bargains?|low[- ]cost|affordable|inexpensive", function (w) { if (q.valueMax == null) { q.valueMax = 5e6; note("\u201c" + w + "\u201d read as \u20ac5m or less"); } });

    // 7. leagues and countries. "in Portugal" = the league he plays in; "Portuguese" or "from Portugal" = nationality.
    var out = [], OUT = "(?:(?:but |and )?(?:outside(?: of)?|not in|excluding|except(?: for| in)?|other than|not from|avoid(?:ing)?) (?:the )?)", IN = "(?:(?:plays?|playing|based|currently|active) )?(?:in|inside|within) (?:the )?";
    // "in Portugal or the Netherlands": the preposition carries over the list
    var names = Object.keys(COUNTRIES), pat = function (c) { return COUNTRIES[c][3] || c; };
    var anyC = "(?:" + names.map(pat).join("|") + ")", listC = anyC + "(?:(?: ?, ?| ?/ ?| or | and |, or |, and )(?:in |the |from )*" + anyC + ")*";
    function countriesIn(txt) { return names.filter(function (c) { return word(pat(c)).test(" " + txt + " "); }); }
    function leaguesIn(cs, from) {
      cs.forEach(function (c) {
        if (COUNTRIES[c][0].length) from.push.apply(from, COUNTRIES[c][0]);
        else unknown("in " + c, "none of the leagues in the data is there; for nationality write \u201cfrom " + title(c) + "\u201d");
      });
    }
    var L = LEAGUES.map(function (l) { return l[2]; }).join("|"), listL = "(?:" + L + ")(?:(?: ?, ?| ?/ ?| or | and |, or |, and )(?:in |the )*(?:" + L + "))*";
    function codesIn(txt) {
      var got = [];
      LEAGUES.forEach(function (l) { txt = (" " + txt + " ").replace(word(l[2]), function () { got.push.apply(got, l[0]); return " "; }); });
      return got;
    }
    each(OUT + listL, function (w) { out.push.apply(out, codesIn(w)); });
    each(OUT + listC, function (w) { leaguesIn(countriesIn(w), out); });
    each(listL, function (w) { q.leagues.push.apply(q.leagues, codesIn(w)); });
    each(IN + listC, function (w) { leaguesIn(countriesIn(w), q.leagues); });
    each("(?:(?:originally |born )?from )(?:the )?" + listC, function (w) {
      countriesIn(w).forEach(function (c) { q.countries.push(c); if (COUNTRIES[c][0].length) note("\u201cfrom " + title(c) + "\u201d read as nationality; for the league write \u201cin " + title(c) + "\u201d"); });
    });
    names.forEach(function (c) { each("(?:" + COUNTRIES[c][1] + ")", function () { q.countries.push(c); }); });
    each(listC, function (w) { leaguesIn(countriesIn(w), q.leagues); });
    if (out.length) q.leagues = (q.leagues.length ? q.leagues : ALL_LEAGUES).filter(function (x) { return out.indexOf(x) < 0; });

    // 8. positions, with a side the data does not have
    var sided = null;
    each("attacking(?= (?:full|wing|left|right|lb|rb))", function () { q.traits.push("creating", "crossing"); note("\u201cattacking\u201d read as creating chances and crossing"); });
    POSITIONS.forEach(function (p) {
      each("(?:(left|right)(?:[- ]?(?:sided|side|wing))?[- ]?)?(?:" + p[0] + ")", function (w) {
        var side = /^(left|right|[lr]w?b?s?$)/.exec(w); if (side) sided = w;
        q.groups.push.apply(q.groups, p[1]);
        if (p[2]) q.traits.push(p[2]);
      });
    });
    each("(?:on )?(?:the )?(?:left|right)(?:[- ](?:side|sided|flank|wing))?", function (w) { sided = sided || w; });
    if (sided) unknown(/^[lr]/.test(sided) && !/^(left|right)/.test(sided) ? (sided.charAt(0) === "l" ? "left" : "right") : /left/.test(sided) ? "left" : "right", "the data groups both sides together, so both are shown");

    // 9. traits; the longer phrases ("passes into the final third") before the shorter ones ("passes")
    var order = ["pressing", "retention", "progression", "longballs", "crossing", "box", "aerial", "sweeping", "claiming", "shotstopping", "defending", "duels", "creating", "scoring", "passing"];
    order.concat(Object.keys(TRAITS).filter(function (k) { return order.indexOf(k) < 0; })).forEach(function (k) {
      TRAITS[k].words.slice().sort(function (a, b) { return b.length - a.length; }).forEach(function (w) {
        each(w, function (hit) { q.traits.push(TRAITS[k].as || k); if (TRAITS[k].note && (!TRAITS[k].noteFor || TRAITS[k].noteFor.test(hit))) note(TRAITS[k].note); });
      });
    });

    // 10. what is left
    s.replace(/[^a-z0-9'+.-]+/g, " ").trim().split(" ").forEach(function (w) {
      w = w.replace(/^[-'.+]+|[-'.+]+$/g, "");
      if (w && w !== "s" && STOP.indexOf(w) < 0) unknown(w);
    });
    var sorted = function (a, order_) { return uniq(a).sort(function (x, y) { return order_.indexOf(x) - order_.indexOf(y); }); };
    q.groups = sorted(q.groups, Object.keys(GROUP_SAY)); q.traits = sorted(q.traits, Object.keys(TRAITS));
    q.leagues = sorted(q.leagues, ALL_LEAGUES); q.countries = sorted(q.countries, names);
    if (q.like) {
      if (q.groups.length && q.groups.join() !== q.like.group) note("look-alikes are compared inside one position, so the search stays in " + q.like.name + "'s own");
      q.groups = [q.like.group];
    }
    return q;
  }
  function title(c) { return c === "usa" ? "the USA" : c === "netherlands" ? "the Netherlands" : c.replace(/\b[a-z]/g, function (x) { return x.toUpperCase(); }); }
  var CUES = "in from under over aged who with and or but for that below above younger older than at on winger wingers striker strikers midfielder midfielders defender defenders keeper player players a an the".split(" ");
  function isWord(w) { return CUES.indexOf(w) >= 0; }
  function stopAt(tail) { for (var i = 1; i < tail.length; i++) if (isWord(tail[i]) || /\d/.test(tail[i])) return i; return tail.length; }

  /* ---------------------------------------------------------- write a query back as words */
  var GROUP_SAY = { FW: "striker", W: "winger", AM: "attacking midfielder", CM: "central midfielder", DM: "defensive midfielder", FB: "full-back", CB: "centre-back", GK: "goalkeeper" };
  function leagueName(code) { for (var i = 0; i < LEAGUES.length; i++) if (LEAGUES[i][0].length === 1 && LEAGUES[i][0][0] === code) return LEAGUES[i][1]; return code; }
  function toText(q) {
    var b = [];
    if (q.like) b.push("like " + q.like.name);
    else if (q.groups.length) b.push(q.groups.map(function (g) { return GROUP_SAY[g]; }).join(" or "));
    if (q.ageMin != null && q.ageMax != null) b.push("aged " + q.ageMin + " to " + q.ageMax);
    else if (q.ageMax != null) b.push(q.ageMax + " or younger");
    else if (q.ageMin != null) b.push(q.ageMin + " or older");
    if (q.countries.length) b.push("from " + q.countries.map(title).join(" or "));
    if (q.leagues.length) b.push("in " + q.leagues.map(leagueName).join(" or "));
    if (q.valueMin != null && q.valueMax != null) b.push("between " + millions(q.valueMin) + " and " + millions(q.valueMax));
    else if (q.valueMax != null) b.push("under " + millions(q.valueMax));
    else if (q.valueMin != null) b.push("over " + millions(q.valueMin));
    if (q.minutesMin != null) b.push(q.minutesMin + "+ minutes");
    if (q.minutesMax != null) b.push("under " + q.minutesMax + " minutes");
    q.traits.forEach(function (k) { b.push(TRAITS[k].say); });
    return b.join(", ");
  }

  /* ---------------------------------------------------------- rank */
  function countryNames(q) { return [].concat.apply([], q.countries.map(function (c) { return COUNTRIES[c][2]; })); }
  function passes(p, q) {
    if (q.groups.length && q.groups.indexOf(p.group) < 0) return false;
    if (q.leagues.length && q.leagues.indexOf(p.league) < 0) return false;
    if (q.countries.length && countryNames(q).indexOf(p.country) < 0) return false;
    // An unknown age or value cannot pass a limit on it.
    if (q.ageMax != null && !(p.age != null && p.age <= q.ageMax)) return false;
    if (q.ageMin != null && !(p.age != null && p.age >= q.ageMin)) return false;
    if (q.valueMax != null && !(p.value_eur != null && p.value_eur <= q.valueMax)) return false;
    if (q.valueMin != null && !(p.value_eur != null && p.value_eur >= q.valueMin)) return false;
    if (q.minutesMin != null && p.minutes < q.minutesMin) return false;
    if (q.minutesMax != null && p.minutes >= q.minutesMax) return false;
    return true;
  }
  // The trait's metrics this position is measured on. "prefer" keeps only the first one available.
  function traitMetrics(k, groupMetrics) {
    var ms = TRAITS[k].metrics.filter(function (m) { return groupMetrics.indexOf(m) >= 0; });
    return TRAITS[k].prefer ? ms.slice(0, TRAITS[k].prefer) : ms;
  }
  function mean(a) { return a.reduce(function (x, y) { return x + y; }, 0) / a.length; }
  function thin(p, parts, partial) {
    var why = [];
    if (p.minutes < THIN_MINUTES) why.push("only " + p.minutes.toLocaleString("en-US") + " minutes");
    if (p.seasons === 1) why.push("one season in the data");
    if (parts.some(function (t) { return t.missing.length; }) || partial) why.push("his league does not publish every stat used here");
    return why;
  }
  /* opts: metricsOf(group), closeness(player) -> 0..100 when the query has "like".
     Everyone is ranked on the same traits. A trait that no asked position is measured on is ignored
     (ignored); a position that lacks a trait another one has is left out (leftGroups), as are
     players whose league publishes none of it (left). Ranking them on what remains would flatter them. */
  function rank(q, players, opts) {
    var pool = players.filter(function (p) { return passes(p, q) && (!q.like || p.id !== q.like.id); });
    var groups = q.groups.length ? q.groups : uniq(players.map(function (p) { return p.group; }));
    var has = function (k, g) { return traitMetrics(k, opts.metricsOf(g)).length > 0; };
    var used = q.traits.filter(function (k) { return groups.some(function (g) { return has(k, g); }); });
    var leftGroups = groups.filter(function (g) { return used.some(function (k) { return !has(k, g); }); });
    var left = 0, rows = [];
    pool.forEach(function (p) {
      if (leftGroups.indexOf(p.group) >= 0) return;
      var gm = opts.metricsOf(p.group), parts = [], drop = false;
      used.forEach(function (k) {
        var ms = traitMetrics(k, gm), have = ms.filter(function (m) { return p.pct[m] != null; });
        if (!have.length) { drop = true; return; }
        parts.push({ trait: k, metrics: have, missing: ms.filter(function (m) { return have.indexOf(m) < 0; }), pct: mean(have.map(function (m) { return p.pct[m]; })) });
      });
      if (drop) { left++; return; }
      var score = parts.length ? mean(parts.map(function (t) { return t.pct; })) : null, close = q.like ? opts.closeness(p) : null;
      if (q.like) score = score == null ? close : (close + score) / 2;
      else if (score == null) score = p.score;
      if (score == null) return;
      var partial = !parts.length && gm.some(function (m) { return p.pct[m] == null; });
      rows.push({ p: p, score: score, close: close, parts: parts, thin: thin(p, parts, partial) });
    });
    rows.sort(function (a, b) { return b.score - a.score || b.p.minutes - a.p.minutes; });
    return { rows: rows, left: left, used: used, leftGroups: leftGroups, ignored: q.traits.filter(function (k) { return used.indexOf(k) < 0; }) };
  }

  return { parse: parse, toText: toText, rank: rank, empty: empty, traitMetrics: traitMetrics, leagueName: leagueName, countryTitle: title,
    TRAITS: TRAITS, GROUP_SAY: GROUP_SAY, ALL_LEAGUES: ALL_LEAGUES, THIN_MINUTES: THIN_MINUTES, millions: millions };
});
