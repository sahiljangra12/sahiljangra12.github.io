"""Helpers for the browser checks. The site is served on 8766 and a stand-in Data AI service on 8767 (see run.sh)."""
import os, json, urllib.request
from playwright.sync_api import sync_playwright
BASE = "http://localhost:8766/"; FN = "http://localhost:8767"
SHOTS = os.environ.get("SHOTS", "")
def shot(p, name):
    if SHOTS: os.makedirs(SHOTS, exist_ok=True); p.screenshot(path=os.path.join(SHOTS, name))
def mlog(): return json.loads(urllib.request.urlopen(FN + "/__log").read().decode())
res = []
OPENALEX = []                                                               # the paper searches the page made, answered from PAPERS below
def _work(i, title, year, cites, oa, doi, venue, abstract):
    inv = {}
    for k, w in enumerate(abstract.split()): inv.setdefault(w, []).append(k)
    return {"id": f"https://openalex.org/W{i}", "doi": f"https://doi.org/{doi}", "title": title, "publication_year": year, "cited_by_count": cites, "type": "article",
            "authorships": [{"author": {"display_name": n}} for n in ["A. Rivera", "B. Okafor", "C. Lindqvist", "D. Mehta"][: 2 + i % 3]],
            "primary_location": {"source": {"display_name": venue}, "landing_page_url": None}, "open_access": {"is_oa": oa}, "abstract_inverted_index": inv}
PAPERS = {"meta": {"count": 1342}, "results": [
    _work(1, "Street trees and the cooling of urban air in summer", 2019, 412, True, "10.1000/trees.1", "Urban Climate", "Across 30 neighbourhoods, tree canopy lowered afternoon air temperature by 1.2 degrees on average."),
    _work(2, "Canopy cover thresholds for heat mitigation", 2021, 158, False, "10.1000/trees.2", "Landscape and Urban Planning", "Cooling rose sharply once canopy cover passed 40 percent of a block."),
    _work(3, "Trees, shade and pedestrian thermal comfort", 2017, 96, True, "10.1000/trees.3", "Building and Environment", "Shade from trees cut radiant temperature far more than air temperature."),
    _work(4, "Urban heat islands: a review", 2015, 2210, False, "10.1000/trees.4", "Remote Sensing of Environment", "Reviews satellite and ground studies of urban heat islands."),
    _work(5, "Species traits and cooling from street trees", 2022, 41, True, "10.1000/trees.5", "Urban Forestry & Urban Greening", "Broad-leaved species cooled more than conifers.")]}
def check(name, ok, detail=""):
    res.append(bool(ok)); print(("ok   " if ok else "FAIL ") + name + ((" | " + str(detail)[:230]) if detail else ""))
WIKI_SEARCH = {"query": {"search": [{"pageid": 4120, "title": "Baltimore"}]}}
WIKI_PAGES = {"query": {"pages": {"4120": {"pageid": 4120, "title": "Baltimore", "fullurl": "https://en.wikipedia.org/wiki/Baltimore", "revisions": [{"timestamp": "2026-12-01T10:00:00Z"}], "extract": "Baltimore is the most populous city in the U.S. state of Maryland."}}}}
def make(browser, vp=(1280, 900), dark=False, light=False, sw=False):   # the studio opens dark unless the visitor chose light
    c = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, service_workers="allow" if sw else "block")
    if dark or light: c.add_init_script("try{localStorage.setItem('studio-theme','%s')}catch(e){}" % ("light" if light else "dark"))
    def core(route):
        r = route.fetch(); route.fulfill(response=r, body=r.text().replace("https://open-data-ai.netlify.app/api/data-ai", FN + "/api/data-ai"))
    c.route("**/assets/core.js", core)
    c.route("https://en.wikipedia.org/**", lambda r: r.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps(WIKI_SEARCH if "list=search" in r.request.url else WIKI_PAGES)))
    c.route("https://api.openalex.org/**", lambda r: (OPENALEX.append(r.request.url), r.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps(PAPERS)))[-1])
    p = c.new_page(); errs = []
    p.on("console", lambda m: errs.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    p.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
    return c, p, errs
