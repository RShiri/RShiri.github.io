"""Every link, image, script and #anchor that points inside this site leads somewhere.

Links to the sibling sites (RSoccer and the rest) and to other hosts are not opened: this runs offline.
"""
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://rshiri.github.io/"
CODE = re.compile(r"https://github\.com/RShiri/rshiri\.github\.io/(?:blob|tree)/main/([^#?]+)", re.I)
OTHER_REPOS = {"RSoccer", "RSFootEconomy", "amb-demo", "nba-dashboard", "XWORLDCUPTWIT", "XEPL", "XLALIGA", "XUCL",
               "XSERIEA", "F1Visualized", "BCNFINAL"}
PAGES = sorted(p for p in ROOT.rglob("*.html")
               if not {"cv-src", "node_modules", ".impeccable", "tests", ".git"} & set(p.relative_to(ROOT).parts))


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links, self.ids = [], set()
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.ids.update(v for k, v in a.items() if k in ("id", "name") and v)
        for k in ("href", "src", "poster"):
            if a.get(k):
                self.links.append(a[k])
        if a.get("srcset"):
            self.links += [s.split()[0] for s in a["srcset"].split(",")]
        if tag == "meta" and str(a.get("content", "")).startswith(SITE):
            self.links.append(a["content"])


PARSED = {p: Page(p) for p in PAGES}


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_links(page):
    here = SITE + page.relative_to(ROOT).as_posix()
    broken, waiting = [], []
    for link in PARSED[page].links:
        code = CODE.match(link)
        url = urlsplit(SITE + code[1] if code else urljoin(here, link))
        if url.scheme + "://" + url.netloc + "/" != SITE:
            continue
        rel = unquote(url.path).lstrip("/")
        if rel.split("/")[0] in OTHER_REPOS or "${" in link or "' +" in link:
            continue
        target = ROOT / rel
        if target.is_dir() and not code:
            target = target / "index.html"
        if not target.exists():
            (waiting if rel.startswith("data-platform") and not (ROOT / "data-platform").exists() else broken).append(link)
        elif url.fragment and target in PARSED and not re.search(r"[~%:]", url.fragment) and url.fragment not in PARSED[target].ids:
            broken.append(link + "  (no such anchor)")
    assert not broken, "\n".join(broken)
    if waiting:
        pytest.xfail("data-platform/ is not merged yet")


def test_sitemap_pages_exist():
    urls = re.findall(r"<loc>(.*?)</loc>", (ROOT / "sitemap.xml").read_text(encoding="utf-8"))
    assert SITE in urls
    missing = [u for u in urls if not (ROOT / u.removeprefix(SITE) / "index.html").exists() and not (ROOT / u.removeprefix(SITE)).is_file()]
    if missing == [SITE + "data-platform/"] and not (ROOT / "data-platform").exists():
        pytest.xfail("data-platform/ is not merged yet")
    assert not missing


def test_pages_outside_the_root_use_relative_assets():
    """/assets/... breaks in a preview served from a sub-folder. 404.html is the exception: it is shown at any depth."""
    bad = [p.relative_to(ROOT).as_posix() for p in PAGES
           if p.name != "404.html" and "scout-finder" not in p.parts and any(l.startswith("/") for l in PARSED[p].links)]
    assert not bad
