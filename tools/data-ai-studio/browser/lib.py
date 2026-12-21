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
DB_INDEX = {"datasets": [
  {"id": "energy", "title": "Energy", "description": "Energy use and electricity by source", "domain": "Energy", "region": "World", "source": "Our World in Data", "source_url": "https://github.com/owid/energy-data", "licence": "CC BY 4.0", "file": "data/sets/energy.csv", "time": {"col": "year", "type": "year", "min": "2000", "max": "2002"}, "entity": {"col": "code", "label_col": "country", "label": "Country"}, "rows": 6,
   "columns": [{"name": "renewables_share_energy", "title": "Renewables share of primary energy", "unit": "%", "type": "num"}, {"name": "coal_share_energy", "title": "Coal share of primary energy", "unit": "%", "type": "num"}]},
  {"id": "environment-indicators", "title": "Environment indicators", "description": "Forest area, emissions and water", "domain": "Climate and environment", "region": "World", "source": "World Bank", "source_url": "https://data.worldbank.org", "licence": "CC BY 4.0", "file": "data/sets/environment-indicators.csv", "time": {"col": "year", "type": "year", "min": "2000", "max": "2002"}, "entity": {"col": "code", "label_col": "country", "label": "Country"}, "rows": 6,
   "columns": [{"name": "forest_area_pct", "title": "Forest area", "unit": "% of land area", "type": "num"}]},
  {"id": "us-crime-monthly", "title": "US crime, monthly", "description": "Reported crime", "domain": "Government and finance", "region": "US", "source": "FBI", "file": "data/sets/us-crime-monthly.csv", "time": {"col": "date", "type": "date", "min": "2020-01", "max": "2020-02"}, "entity": None, "rows": 2, "columns": [{"name": "offences", "title": "Offences", "type": "num"}]}]}
DB_COUNTRIES = {"countries": {"IND": {"name": "India"}, "CHN": {"name": "China"}}}
DB_FILES = {"sets/energy.csv": "code,country,year,renewables_share_energy,coal_share_energy\nIND,India,2000,9.5,52.1\nIND,India,2001,9.9,51.8\nIND,India,2002,10.4,51.0\nCHN,China,2000,7.2,69.0\nCHN,China,2001,7.5,68.5\nCHN,China,2002,7.9,68.0\n",
  "sets/environment-indicators.csv": "code,country,year,forest_area_pct\nIND,India,2000,22.1\nIND,India,2001,22.3\nIND,India,2002,22.6\nCHN,China,2000,18.8\nCHN,China,2001,19.1\nCHN,China,2002,19.4\n"}
def _db(route):
    u = route.request.url.split("/open-data-company/data/", 1)[1].split("?")[0]
    if u == "datasets.json": return route.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps(DB_INDEX))
    if u == "countries.json": return route.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps(DB_COUNTRIES))
    if u in DB_FILES: return route.fulfill(status=200, content_type="text/csv", headers={"access-control-allow-origin": "*"}, body=DB_FILES[u])
    route.fulfill(status=404, body="")
WIKI_SEARCH = {"query": {"search": [{"pageid": 4120, "title": "Baltimore"}]}}
WIKI_PAGES = {"query": {"pages": {"4120": {"pageid": 4120, "title": "Baltimore", "fullurl": "https://en.wikipedia.org/wiki/Baltimore", "revisions": [{"timestamp": "2026-12-01T10:00:00Z"}], "extract": "Baltimore is the most populous city in the U.S. state of Maryland."}}}}
def make(browser, vp=(1280, 900), dark=False, light=False, sw=False, public=False, deep=False):   # the studio opens dark unless the visitor chose light; public: as published, with no hosted AI
    c = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, service_workers="allow" if sw else "block")
    # These tests exercise returning visitors. First use runs in test_workspace.
    c.add_init_script("localStorage.setItem('studio-profile-v1', '{}')")
    if not deep: c.add_init_script("localStorage.setItem('studio-auto-deep', 'off')")   # most checks count messages; test_deep turns the automatic analysis on
    if dark or light: c.add_init_script("try{localStorage.setItem('studio-theme','%s')}catch(e){}" % ("light" if light else "dark"))
    def core(route):
        r = route.fetch(); route.fulfill(response=r, body=r.text().replace('const DATA_AI_URL = "";', 'const DATA_AI_URL = "' + FN + '/api/data-ai";'))
    if not public: c.route("**/assets/core.js*", core)
    c.route("https://sahiljangra12.github.io/open-data-company/data/**", _db)
    c.route("https://geocoding-api.open-meteo.com/**", lambda r: r.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps({"results": [{"name": "Baltimore", "admin1": "Maryland", "country": "United States", "country_code": "US", "latitude": 39.29, "longitude": -76.61}]})))
    c.route("https://api.open-meteo.com/**", lambda r: r.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps({"timezone": "America/New_York", "current": {"time": "2026-12-15T04:45", "temperature_2m": 1.5, "apparent_temperature": -2.0, "relative_humidity_2m": 70, "precipitation": 0, "weather_code": 3, "wind_speed_10m": 12}, "daily": {"time": ["2026-12-15", "2026-12-16", "2026-12-17"], "weather_code": [3, 61, 0], "temperature_2m_max": [5.0, 7.0, 4.0], "temperature_2m_min": [-1.0, 2.0, -3.0], "precipitation_probability_max": [10, 80, 0], "precipitation_sum": [0, 6.5, 0]}})))
    c.route("https://en.wikipedia.org/**", lambda r: r.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps(WIKI_SEARCH if "list=search" in r.request.url else WIKI_PAGES)))
    c.route("https://api.openalex.org/**", lambda r: (OPENALEX.append(r.request.url), r.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps(PAPERS)))[-1])
    p = c.new_page(); errs = []
    p.on("console", lambda m: errs.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    p.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
    return c, p, errs
