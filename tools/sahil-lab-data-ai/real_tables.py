"""Real public tables for training and testing Sahil Lab Data AI.

Made-up tables (tables.py) are tidy. Real files are not: odd column names, codes, missing cells, dates written many
ways, columns nobody asked about. A model that only ever saw made-up tables can score well on them and still stumble
on a real one, so the scorecard also tests it on real tables, half of which it never trains on.

    python3 tools/sahil-lab-data-ai/real_tables.py fetch      # download, trim, and read each file the way the studio does

`fetch` writes real/<key>.csv (the trimmed file) and real/<key>.json (the table exactly as Data AI Studio reads it:
column kinds, values, year and id flags, taken from the studio's own code in a real browser). Training and the exam
use the .json, so they see what a visitor's studio sees. Sources and licences are in real/SOURCES.md.
"""
from __future__ import annotations

import io
import json
import math
import os
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "real"
sys.path.insert(0, str(HERE))
from protocol import Col, Table  # noqa: E402

V = "https://raw.githubusercontent.com/vega/vega-datasets/main/data/"
F = "https://raw.githubusercontent.com/fivethirtyeight/data/master/"
D = "https://raw.githubusercontent.com/datasets/"
PL = "https://raw.githubusercontent.com/plotly/datasets/master/"
LIC = {V: ("Vega Datasets", "BSD-3-Clause (repository); data from public sources", "https://github.com/vega/vega-datasets"),
       F: ("FiveThirtyEight", "CC BY 4.0", "https://github.com/fivethirtyeight/data"),
       D: ("datasets.io (Open Knowledge)", "ODC-PDDL (public domain) unless the package says otherwise", "https://github.com/datasets"),
       PL: ("Plotly datasets", "MIT", "https://github.com/plotly/datasets")}

# key: (url, file name the visitor would have, split). "test" tables are never trained on.
REAL = {
    "seattle_weather": (V + "seattle-weather.csv", "seattle-weather.csv", "train"),
    "gapminder_vega": (V + "gapminder.json", "gapminder.csv", "train"),
    "movies": (V + "movies.json", "movies.csv", "train"),
    "stocks": (V + "stocks.csv", "stocks.csv", "train"),
    "disasters": (V + "disasters.csv", "disasters.csv", "test"),
    "barley": (V + "barley.json", "barley.csv", "train"),
    "iowa_electricity": (V + "iowa-electricity.csv", "iowa-electricity.csv", "test"),
    "us_population": (V + "population.json", "population.csv", "train"),
    "weather_two_cities": (V + "weather.csv", "weather.csv", "test"),
    "jobs": (V + "jobs.json", "jobs.csv", "train"),
    "income": (V + "income.json", "income by state.csv", "train"),
    "co2_concentration": (V + "co2-concentration.csv", "co2-concentration.csv", "train"),
    "penguins": (V + "penguins.json", "penguins.csv", "test"),
    "us_employment": (V + "us-employment.csv", "us-employment.csv", "train"),
    "flights": (V + "flights-2k.json", "flights.csv", "train"),
    "obesity": (V + "obesity.json", "obesity.csv", "train"),
    "driving": (V + "driving.json", "driving.csv", "train"),
    "airports": (V + "airports.csv", "airports.csv", "train"),
    "budgets": (V + "budgets.json", "budgets.csv", "test"),
    "unemployment_industries": (V + "unemployment-across-industries.json", "unemployment.csv", "train"),
    "wheat": (V + "wheat.json", "wheat prices.csv", "train"),
    "burtin": (V + "burtin.json", "antibiotics.csv", "test"),
    "recent_grads": (F + "college-majors/recent-grads.csv", "recent-grads.csv", "train"),
    "women_stem": (F + "college-majors/women-stem.csv", "women-stem.csv", "test"),
    "airline_safety": (F + "airline-safety/airline-safety.csv", "airline-safety.csv", "train"),
    "bad_drivers": (F + "bad-drivers/bad-drivers.csv", "bad-drivers.csv", "test"),
    "drinks": (F + "alcohol-consumption/drinks.csv", "drinks.csv", "train"),
    "candy": (F + "candy-power-ranking/candy-data.csv", "candy-data.csv", "test"),
    "fandango": (F + "fandango/fandango_score_comparison.csv", "fandango_score_comparison.csv", "train"),
    "us_births": (F + "births/US_births_2000-2014_SSA.csv", "US_births_2000-2014.csv", "test"),
    "avengers": (F + "avengers/avengers.csv", "avengers.csv", "train"),
    "marvel": (F + "comic-characters/marvel-wikia-data.csv", "marvel-characters.csv", "test"),
    "congress": (F + "congress-age/congress-terms.csv", "congress-terms.csv", "train"),
    "biopics": (F + "biopics/biopics.csv", "biopics.csv", "train"),
    "unisex_names": (F + "unisex-names/unisex_names_table.csv", "unisex_names.csv", "train"),
    "daily_show": (F + "daily-show-guests/daily_show_guests.csv", "daily_show_guests.csv", "test"),
    "nba_draft": (F + "nba-draft-2015/historical_projections.csv", "historical_projections.csv", "train"),
    "fifa_audience": (F + "fifa/fifa_countries_audience.csv", "fifa_countries_audience.csv", "train"),
    "covid": (D + "covid-19/main/data/countries-aggregated.csv", "countries-aggregated.csv", "train"),
    "co2_mlo": (D + "co2-ppm/main/data/co2-mm-mlo.csv", "co2-mm-mlo.csv", "test"),
    "global_temp": (D + "global-temp/main/data/annual.csv", "annual temperature.csv", "train"),
    "brent_oil": (D + "oil-prices/main/data/brent-monthly.csv", "brent-monthly.csv", "train"),
    "gold": (D + "gold-prices/main/data/monthly.csv", "gold monthly.csv", "test"),
    "cpi_us": (D + "cpi-us/main/data/cpiai.csv", "cpiai.csv", "train"),
    "natural_gas": (D + "natural-gas/main/data/monthly.csv", "natural-gas-monthly.csv", "train"),
    "world_population": (D + "population/main/data/population.csv", "population.csv", "test"),
    "employment_us": (D + "employment-us/main/data/aat1.csv", "aat1.csv", "train"),
    "world_gdp": (D + "gdp/main/data/gdp.csv", "gdp.csv", "train"),
    "gapminder_plotly": (PL + "gapminderDataFiveYear.csv", "gapminderDataFiveYear.csv", "test"),
    "apple_2014": (PL + "2014_apple_stock.csv", "2014_apple_stock.csv", "train"),
    "us_ag_exports": (PL + "2011_us_ag_exports.csv", "2011_us_ag_exports.csv", "test"),
    "world_gdp_2014": (PL + "2014_world_gdp_with_codes.csv", "2014_world_gdp.csv", "train"),
    "volcanoes": (PL + "volcano_db.csv", "volcano_db.csv", "test"),
    "earthquakes": (PL + "earthquakes-23k.csv", "earthquakes.csv", "train"),
    "apple_finance": (PL + "finance-charts-apple.csv", "finance-charts-apple.csv", "test"),
    "county_unemployment": (PL + "laucnty16.csv", "laucnty16.csv", "train"),
    "seattle_2016": (PL + "2016-weather-data-seattle.csv", "2016-weather-data-seattle.csv", "train"),
}
MAX_ROWS, MAX_COLS = 3000, 24


def source(url):
    return next(LIC[k] for k in LIC if url.startswith(k))


def trimmed(url):
    import pandas as pd
    raw = urllib.request.urlopen(url, timeout=120).read()
    df = pd.read_json(io.BytesIO(raw)) if url.endswith(".json") else pd.read_csv(io.BytesIO(raw), encoding_errors="replace", low_memory=False)
    df = df.iloc[:, :MAX_COLS]
    if len(df) > MAX_ROWS:                                  # a random but fixed sample keeps every kind of row
        df = df.sample(MAX_ROWS, random_state=7).sort_index()
    for c in df.columns:                                    # vega's JSON dates arrive as epoch milliseconds or ISO text
        if df[c].dtype.kind == "M":
            df[c] = df[c].dt.strftime("%Y-%m-%d")
    return df


def read_in_studio(paths):
    """Open each CSV in Data AI Studio and take its own reading of the table."""
    import http.server
    import threading
    from functools import partial
    from playwright.sync_api import sync_playwright
    site = HERE.parent.parent / "docs" / "data-ai-studio"
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8779), partial(http.server.SimpleHTTPRequestHandler, directory=str(site)))
    srv.RequestHandlerClass.log_message = lambda *a: None
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    out = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(service_workers="block")
        p.route("**/*", lambda r: r.continue_() if r.request.url.startswith(("http://127.0.0.1:8779", "blob:", "data:")) else r.abort())
        p.goto("http://127.0.0.1:8779/")
        p.wait_for_function("() => !!document.querySelector('#file')")
        for key, path in paths.items():
            p.evaluate("() => { try { T = null } catch (e) {} }")
            p.set_input_files("#file", str(path))
            p.wait_for_function("() => T && T.cols && T.cols.length && T.cols.every(c => c.p)", timeout=60000)
            out[key] = p.evaluate("""() => ({ n: T.n, cols: T.cols.map(c => ({ name: c.name, kind: c.kind,
                v: Array.from(c.v, x => (typeof x === 'number' && isNaN(x)) ? null : x),
                year_like: !!(c.p && c.p.yearLike), id_like: !!(c.p && c.p.idLike) })) })""")
        b.close()
    srv.shutdown()
    return out


def fetch():
    OUT.mkdir(exist_ok=True)
    paths, rows = {}, []
    for key, (url, fname, split) in REAL.items():
        try:
            df = trimmed(url)
        except Exception as e:                              # a source moved: report it and carry on
            print(f"skip {key}: {e}")
            continue
        d = OUT / key
        d.mkdir(exist_ok=True)
        path = d / fname
        df.to_csv(path, index=False)
        paths[key] = path
        name, lic, home = source(url)
        rows.append(f"| {key} | {split} | {len(df)} × {df.shape[1]} | [{url.split('/')[-1]}]({url}) | {name} | {lic} |")
        print(f"{key}: {len(df)} rows × {df.shape[1]} columns")
    read = read_in_studio(paths)
    for key, t in read.items():
        url, fname, split = REAL[key]
        (OUT / key / "table.json").write_text(json.dumps({"key": key, "name": fname, "split": split, **t}, ensure_ascii=False, allow_nan=False))
    (OUT / "SOURCES.md").write_text("# Real tables\n\nPublic tables used to train and test Sahil Lab Data AI. Each was trimmed to at most "
        f"{MAX_ROWS} rows (a fixed random sample) and {MAX_COLS} columns. `test` tables are never used in training.\n\n"
        "| key | use | rows × columns | file | source | licence |\n|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n\n"
        "Sources: " + ", ".join(f"[{n}]({h})" for n, _, h in LIC.values()) + ". FiveThirtyEight data is © FiveThirtyEight, CC BY 4.0.\n")
    print(f"{len(read)} tables read by the studio")


_cache = {}


def keys(split):
    return sorted(k for k, (_, _, s) in REAL.items() if s == split and (OUT / k / "table.json").exists())


def load(key) -> Table:
    if key not in _cache:
        d = json.loads((OUT / key / "table.json").read_text())
        cols = [Col(name=c["name"], kind=c["kind"],
                    v=[(math.nan if x is None else float(x)) for x in c["v"]] if c["kind"] in ("num", "date") else list(c["v"]),
                    year_like=c["year_like"], id_like=c["id_like"]) for c in d["cols"]]
        _cache[key] = Table(name=d["name"], cols=cols, format="CSV")
    return _cache[key]


if __name__ == "__main__":
    if sys.argv[1:] == ["fetch"]:
        fetch()
    else:
        print(__doc__)
