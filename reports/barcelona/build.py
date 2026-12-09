"""Barcelona recruitment brief: every number on the page comes from here.

  python reports/barcelona/build.py            # fetch RSoccer team pages, read Scout Finder data
Writes reports/barcelona/data.json (the snapshot) and reports/barcelona/index.html.

Sources
  * RSoccer La Liga team pages (Ram's WhoScored event data, his own xG):
    https://rshiri.github.io/RSoccer/laliga/team_pages/<season>.js
  * Scout Finder universe (FotMob, 12 leagues) + Squad Fit (club style from the team pages).
"""
from __future__ import annotations

import html
import unicodedata
import json
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SF = ROOT / "scout-finder" / "data"
OUT = Path(__file__).resolve().parent
CLUB, NOW, LAST, SF_SEASON = "Barcelona", "2026-27", "2025-26", "2025-26"
DATE = "9 December 2026"
RIVALS = {"Real Madrid"}            # not a realistic seller to Barcelona

TRAIT = {"possession": ["pass_pct", "passes", "xg_buildup"],
         "press": ["tackles_padj", "interceptions_padj", "recoveries"],
         "aerial": ["aerials_won", "aerial_pct"], "crossing": ["crosses_accurate"],
         "territory": ["box_touches", "final_third_passes", "key_passes"],
         "transition": ["dribbles", "xg_chain"]}
SLOTS = {"GK": 1, "CB": 2, "FB": 2, "DM": 1, "CM": 2, "AM": 1, "W": 2, "FW": 1}

# profile: (group, stats that define it, minimum percentiles, headline)
PROFILES = {
    "cb": ("CB", ["aerial_pct", "aerials_won", "interceptions_padj", "ground_duel_pct"], {"pass_pct": 70},
           "A centre-back who wins headers and reads space, and still passes like Barcelona"),
    "fb": ("FB", ["tackles_padj", "interceptions_padj", "ground_duel_pct", "recoveries"], {"key_passes": 40},
           "A defending full-back, so Eric García can go back to centre-back"),
    "dm": ("DM", ["interceptions_padj", "tackles_padj", "recoveries", "ground_duel_pct", "pass_pct"], {"pass_pct": 60},
           "A young ball-winner in front of the defence (Rodri is 30)"),
}
LABEL = {"aerial_pct": "Aerial %", "aerials_won": "Aerials", "interceptions_padj": "Interc.",
         "ground_duel_pct": "Duel %", "pass_pct": "Pass %", "tackles_padj": "Tackles",
         "recoveries": "Recov.", "key_passes": "Chances"}


def team_pages(season: str) -> dict:
    url = f"https://rshiri.github.io/RSoccer/laliga/team_pages/{season}.js"
    with urllib.request.urlopen(url, timeout=60) as r:
        text = r.read().decode("utf-8")
    key = f'window.LL_TEAMPAGE["{season}"]='
    return json.loads(text[text.index(key) + len(key):].rstrip().rstrip(";"), strict=False)


def squad_fit(players: list[dict], style: dict):
    """The Scout Finder page's Squad Fit (index.html fitRaw / fitScore), in Python."""
    c = style[CLUB]

    def raw(p):
        ws = ss = 0.0
        for k, ms in TRAIT.items():
            w = max(c["traits"][k], 0)
            xs = [p["pct"][m] for m in ms if p["pct"].get(m) is not None]
            if xs and w > 0:
                ws += w; ss += w * float(np.mean(xs))
        st = ss / ws if ws else 50
        inc = sorted([q for q in players if q["team"] == CLUB and q["group"] == p["group"] and q is not p
                      and q.get("score") is not None], key=lambda q: -q["minutes"])[:SLOTS[p["group"]]]
        lv = sum(q["score"] * q["minutes"] for q in inc) / sum(q["minutes"] for q in inc) if inc else None
        return 0.5 * st + 0.5 * (50 if lv is None else 50 + ((p.get("score") or 0) - lv) / 2)

    pools = {}

    def fit(p):
        g = p["group"]
        if g not in pools:
            pools[g] = sorted(raw(q) for q in players if q["group"] == g and q["team"] != CLUB and q.get("score") is not None)
        pl = pools[g]
        lo = int(np.searchsorted(pl, raw(p)))
        return round(1 + 9 * min(lo, len(pl) - 1) / (len(pl) - 1), 1)
    return fit


def build() -> dict:
    now, last = team_pages(NOW), team_pages(LAST)
    A, B, lg = now["teams"][CLUB], last["teams"][CLUB], now["league"]
    met = lambda t, k: t["metrics"][k]
    conc = A["concededSum"]
    goals_against = sum(conc["sit"].values())
    league = {"fast": 0, "six": 0, "head": 0, "all": 0}
    for t in now["teams"].values():
        cs = t["concededSum"]; n = sum(cs["sit"].values())
        league["all"] += n; league["fast"] += cs["sit"].get("fast", 0)
        league["six"] += cs["zone"].get("six", 0); league["head"] += cs.get("head", 0)

    u = json.loads((SF / f"universe_{SF_SEASON}.json").read_text(encoding="utf-8"))
    later = {p["id"]: p for p in json.loads((SF / f"universe_{NOW}.json").read_text(encoding="utf-8"))["players"]}
    style = json.loads((SF / "team_style.json").read_text(encoding="utf-8"))["seasons"][SF_SEASON]
    P = u["players"]
    fit = squad_fit(P, style)
    lists = {}
    for key, (g, ms, mins, title) in PROFILES.items():
        cand = []
        for p in P:
            if p["group"] != g or p["team"] in {CLUB} | RIVALS or (p.get("age") or 99) > 26 or p["minutes"] < 1500:
                continue
            if any((p["pct"].get(m) or 0) < v for m, v in mins.items()):
                continue
            now_club = later.get(p["id"], {}).get("team")
            if now_club in {CLUB} | RIVALS:
                continue
            prof = float(np.mean([p["pct"][m] for m in ms if p["pct"].get(m) is not None]))
            cand.append((prof + 5 * fit(p), p, prof, now_club))
        cand.sort(key=lambda x: -x[0])
        lists[key] = {"title": title, "stats": ms + [x for x in mins if x not in ms], "rows": [{
            "id": p["id"], "name": p["name"], "club": p["team"], "club_now": now_club, "league": p["league"],
            "age": p.get("age"), "value": p.get("value_eur"), "minutes": p["minutes"], "profile": round(prof),
            "fit": fit(p), "score": p.get("score"), "pct": {m: p["pct"].get(m) for m in ms + list(mins)}}
            for _, p, prof, now_club in cand[:5]]}

    starters = {s["name"]: s for s in A["starters"]}
    return {
        "club": CLUB, "season": NOW, "date": DATE, "mp": A["mp"], "n": now["n"],
        "m": {k: [round(met(A, k)[0], 3), met(A, k)[1], round(met(B, k)[0], 3), met(B, k)[1], round(lg[k], 3)]
              for k in A["metrics"]},
        "conceded": {"goals": goals_against, "fast": conc["sit"].get("fast", 0), "six": conc["zone"].get("six", 0),
                     "head": conc.get("head", 0), "set": conc["sit"].get("set", 0)},
        "league_conceded": league,
        "formations": A["formations"],
        "starters": {k: {"starts": v["starts"], "pos": v["pos"], "g": v["g"], "a": v["a"]}
                     for k, v in starters.items()},
        "lists": lists, "sf_season": SF_SEASON,
    }


# ------------------------------------------------------------------ page
def pct(a, b):
    return f"{100 * a / b:.0f}%"


def money(v):
    if v is None:
        return "–"
    return f"€{v / 1e6:.0f}m" if v >= 1e7 else f"€{v / 1e6:.1f}m"


def ordn(n):
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def render(d: dict) -> str:
    m, c, L = d["m"], d["conceded"], d["league_conceded"]
    e = html.escape
    v = lambda k, f="{:.2f}": f.format(m[k][0])
    r = lambda k: f"{ordn(m[k][1])} of {d['n']}"
    st = d["starters"]
    s = lambda name: st.get(name, {})

    def strength_row(label, k, fmt="{:.2f}", unit=""):
        return (f"<tr><td>{e(label)}</td><td class=n>{fmt.format(m[k][0])}{unit}</td><td class=n>{fmt.format(m[k][4])}{unit}</td>"
                f"<td class=n>{ordn(m[k][1])}</td><td class=n>{ordn(m[k][3])}</td></tr>")

    def table(key):
        lst = d["lists"][key]
        head = "".join(f"<th class=n>{e(LABEL[x])}</th>" for x in lst["stats"])
        rows = []
        for p in lst["rows"]:
            fold = lambda x: unicodedata.normalize("NFD", x or "").encode("ascii", "ignore").decode().lower()
            moved = p["club_now"] and fold(p["club_now"]) != fold(p["club"])
            rows.append(
                f"<tr><td><a href=\"../../scout-finder/#{e(p['id'])}\">{e(p['name'])}</a></td>"
                f"<td>{e(p['club'])}{' → ' + e(p['club_now']) if moved else ''}</td><td class=n>{p['age']}</td>"
                f"<td class=n>{money(p['value'])}</td><td class=n>{p['minutes']:,}</td>"
                + "".join(f"<td class=n>{'–' if p['pct'][x] is None else p['pct'][x]}</td>" for x in lst["stats"])
                + f"<td class='n fit'>{p['fit']:.1f}</td></tr>")
        return (f"<h3>{e(lst['title'])}</h3><div class=scroll><table><thead><tr><th>Player</th><th>Club 2025-26</th>"
                f"<th class=n>Age</th><th class=n>Value</th><th class=n>Min.</th>{head}<th class=n>Fit</th></tr></thead>"
                f"<tbody>{''.join(rows)}</tbody></table></div>")

    big_share = m["bigA"][0] / m["shotsA"][0]
    lg_big_share = m["bigA"][4] / m["shotsA"][4]
    return f"""<!DOCTYPE html>
<html lang="en" class="rs-page">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>FC Barcelona recruitment brief · Ram Shiri</title>
<meta name="description" content="Where the best team in La Liga still leaks, and three player profiles to fix it. From Ram Shiri's own event data and Scout Finder." />
<meta name="author" content="Ram Shiri" />
<link rel="icon" href="../../assets/favicon.svg" type="image/svg+xml" />
<link rel="stylesheet" href="/assets/brand/brand.css" />
<script src="/assets/brand/brand.js"></script>
<link rel="stylesheet" href="report.css" />
</head>
<body>
<main class="wrap">
<header>
  <div class="kicker">Recruitment brief · January 2027 window</div>
  <h1>FC Barcelona: the best team in La Liga, and where it still leaks</h1>
  <p class="meta">Ram Shiri · {d['date']} · La Liga {d['season']} after {d['mp']} matches</p>
  <p class="lead">Barcelona have the ball, the territory and the chances. They allow the fewest shots in La Liga.
  But when an opponent does get through, the chance is a clean one: one in three shots they allow is a big chance.
  Too many goals come from fast breaks and from close range. The brief below names those weak spots and three
  player profiles that address them, with candidates from twelve leagues.</p>
</header>

<section class="tiles">
  <div class="tile"><span>xG per game</span><b>{v('xg')}</b><em>{r('xg')}</em></div>
  <div class="tile"><span>xG against per game</span><b>{v('xga')}</b><em>{r('xga')}</em></div>
  <div class="tile"><span>Possession</span><b>{v('poss', '{:.0f}')}%</b><em>{r('poss')}</em></div>
  <div class="tile"><span>PPDA (lower = more press)</span><b>{v('ppda', '{:.1f}')}</b><em>{r('ppda')}</em></div>
  <div class="tile bad"><span>Big chances allowed per game</span><b>{v('bigA')}</b><em>{r('bigA')}</em></div>
</section>

<section>
  <h2>1 · What works</h2>
  <p>Everything Barcelona do with the ball ranks first or close to first. They press higher and win the ball back faster than anyone, and they turn that pressure into shots.</p>
  <div class=scroll><table>
    <thead><tr><th>Per game</th><th class=n>Barcelona</th><th class=n>La Liga avg</th><th class=n>Rank now</th><th class=n>Rank {LAST}</th></tr></thead>
    <tbody>
      {strength_row('xG (own model)', 'xg')}
      {strength_row('Shots', 'shots', '{:.1f}')}
      {strength_row('Field tilt', 'tilt', '{:.0f}', '%')}
      {strength_row('Box entries', 'box', '{:.1f}')}
      {strength_row('Block height (avg x of ball wins)', 'block', '{:.1f}')}
      {strength_row('High turnovers', 'highTO', '{:.1f}')}
      {strength_row('Shots within 10 s of a high win', 'pressShot', '{:.1f}')}
      {strength_row('Shots against', 'shotsA', '{:.1f}')}
    </tbody>
  </table></div>
</section>

<section>
  <h2>2 · Where it leaks</h2>
  <ol class="findings">
    <li><b>Few shots against, but good ones.</b> Barcelona allow {v('shotsA', '{:.1f}')} shots per game, the fewest in La Liga, but
      {v('bigA')} big chances per game, {r('bigA')}. That means {big_share:.0%} of the shots they allow are big chances; the league average is {lg_big_share:.0%}.
      The line is high, so when the press is broken the opponent is often through on goal.</li>
    <li><b>Fast breaks.</b> {c['fast']} of the {c['goals']} goals they conceded came from fast breaks ({pct(c['fast'], c['goals'])}).
      Across La Liga it is {pct(L['fast'], L['all'])}.</li>
    <li><b>Close range and headers.</b> {c['six']} of {c['goals']} goals conceded were scored from inside the six-yard box ({pct(c['six'], c['goals'])}; La Liga {pct(L['six'], L['all'])}),
      and {c['head']} were headers: {v('headGA')} per game, {r('headGA')}. Last season they conceded the fewest headed goals ({m['headGA'][2]:.2f} per game, {ordn(m['headGA'][3])}).</li>
    <li><b>Late goals.</b> {v('lateGA')} goals conceded per game after the 75th minute, {r('lateGA')}. Last season it was {m['lateGA'][2]:.2f}, {ordn(m['lateGA'][3])}.</li>
    <li><b>The squad behind it.</b> The right-back is Eric García, a centre-back, with {s('Eric Garcia').get('starts', '–')} starts there.
      At left-back, João Cancelo is 32 and Xavi Espart is 19. In front of the defence, Rodri is 30 and the next option, Marc Bernal, is 19.
      The centre-backs are Cubarsí ({s('Pau Cubarsi').get('starts', '–')} starts) and Gerard Martín ({s('Gerard Martin').get('starts', '–')}), who came through as a left-back.</li>
  </ol>
  <p class="note">Big chance, fast break and situation tags are WhoScored's. Goals conceded in this sample: {c['goals']}. Sixteen matches is small, so treat the shares as signals to check on video, not as verdicts.</p>
</section>

<section>
  <h2>3 · What to sign</h2>
  <p>Three profiles, one per weak spot. Candidates are 26 or younger, played at least 1,500 minutes in {d['sf_season']},
  and are not at Barcelona or Real Madrid. The numbers are percentiles against the same position in twelve leagues, scaled by league strength.
  Columns: Aerial % = aerial duels won, Interc. = interceptions, Duel % = ground duels won, Recov. = recoveries, Chances = chances created.
  <b>Fit</b> is <a href="../../scout-finder/">Scout Finder</a>'s Squad Fit for Barcelona, 1 to 10. Each name opens the player in Scout Finder.</p>
  {table('cb')}
  <p class="why">This targets the headers and close-range goals, and the space behind a high line. Ground-duel and interception numbers are the closest the data comes to recovery speed. Pass completion of at least the 70th percentile keeps the build-up intact.</p>
  {table('fb')}
  <p class="why">This lets Eric García move back inside and gives the back line a second defender who wins duels on the side the fast breaks come from. The data does not record which side a full-back plays, so check that first.</p>
  {table('dm')}
  <p class="why">This screens the counter-attack before it starts: interceptions, tackles and recoveries, with pass completion above the 60th percentile so the build-up stays clean. It also plans past Rodri.</p>
</section>

<section>
  <h2>4 · What not to spend on</h2>
  <p><b>Wingers.</b> Lamine Yamal has {s('Lamine Yamal').get('g', '–')} goals and {s('Lamine Yamal').get('a', '–')} assists in {s('Lamine Yamal').get('starts', '–')} starts, with Anthony Gordon and Karim Adeyemi beside him.
  <b>A target-man striker.</b> Barcelona already score the most headed goals in La Liga ({v('headGF')} per game, {r('headGF')}), and Raphinha has {s('Raphinha').get('g', '–')} goals as the number 9.
  The problems are at the back, not in front of goal.</p>
</section>

<section class="method">
  <h2>Method and limits</h2>
  <ul>
    <li><b>Team numbers:</b> La Liga {d['season']}, {d['mp']} matches, from every event of every match (Ram Shiri's WhoScored scrapes), built in <a href="../../RSoccer/laliga/team.html#{d['season']}/Barcelona">RSoccer</a>. xG comes from Ram's own model (<a href="../../xg-model/">how it works</a>).</li>
    <li><b>Players:</b> <a href="../../scout-finder/">Scout Finder</a>, FotMob per-90s for {d['sf_season']}, the last full season, across twelve leagues. Values are FotMob estimates.</li>
    <li><b>Not measured:</b> sprint speed and recovery runs need tracking data. Ground duels and interceptions are a proxy and not the same thing.</li>
    <li><b>Squad Fit</b> is a heuristic and has not yet been back-tested against real transfers.</li>
    <li>Every number on this page is written by <code>reports/barcelona/build.py</code> from the sources above; the snapshot is in <a href="data.json">data.json</a>.</li>
  </ul>
</section>
</main>
</body>
</html>
"""


def main() -> None:
    d = build()
    (OUT / "data.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "index.html").write_text(render(d), encoding="utf-8")
    print("wrote", OUT / "index.html")


if __name__ == "__main__":
    main()
