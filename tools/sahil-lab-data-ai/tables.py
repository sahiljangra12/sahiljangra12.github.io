"""Made-up tables for training Sahil Lab Data AI.

Each domain describes a kind of table people bring to Data AI Studio: column names, what kind each column is, and how
its values are drawn. Values are random but realistic in shape (skew, missing cells, a real relationship between some
columns, a trend over time), so the questions asked of them have answers worth computing.

TRAIN_DOMAINS are used for training. TEST_ONLY_DOMAINS never appear in training: the scorecard reports how the model
does on tables it has never seen the like of, which is the honest measure of whether it learned the skill.
"""
from __future__ import annotations

import random
from datetime import datetime, timezone

import numpy as np

from protocol import Col, Table

DAY = 864e5


def _ms(y, m=1, d=1):
    return datetime(y, m, d, tzinfo=timezone.utc).timestamp() * 1000


# A domain: name, file-name stem, list of column specs.
# Column spec: (name or [alternative names], kind, generator name, options)
DOMAINS = {
    "shop_sales": ("sales", [
        (["order_date", "date", "Order Date"], "date", "dates", {"from": 2021, "years": 3}),
        (["region", "Region", "sales_region"], "cat", "choice", {"of": ["North", "South", "East", "West", "Central"]}),
        (["product", "category", "Product Category"], "cat", "choice", {"of": ["Furniture", "Technology", "Office Supplies", "Clothing", "Toys"]}),
        (["units", "quantity", "qty"], "num", "count", {"mean": 6}),
        (["revenue", "sales", "Revenue (USD)"], "num", "money", {"base": 180, "from": "units"}),
        (["discount", "discount_pct"], "num", "share", {}),
    ]),
    "farm_yields": ("crop_yields", [
        (["year", "Year", "season_year"], "num", "years", {"from": 2005, "n": 19}),
        (["district", "District", "county"], "cat", "choice", {"of": ["Hisar", "Karnal", "Sirsa", "Rohtak", "Ambala", "Jind", "Panipat"]}),
        (["crop", "Crop"], "cat", "choice", {"of": ["Wheat", "Rice", "Cotton", "Mustard", "Sugarcane"]}),
        (["rainfall_mm", "rainfall", "Rainfall (mm)"], "num", "normal", {"mean": 620, "sd": 160}),
        (["yield_t_ha", "yield", "Yield (t/ha)"], "num", "linked", {"to": "rainfall_mm", "slope": 0.004, "base": 1.2, "noise": 0.5, "trend": 0.03}),
        (["fertiliser_kg_ha", "fertilizer_kg", "N applied (kg/ha)"], "num", "normal", {"mean": 150, "sd": 35}),
    ]),
    "clinic_visits": ("clinic_visits", [
        (["visit_date", "date"], "date", "dates", {"from": 2023, "years": 1}),
        (["clinic", "Clinic", "site"], "cat", "choice", {"of": ["Eastside", "Harbor", "Midtown", "Northpoint"]}),
        (["age", "patient_age", "Age"], "num", "normal", {"mean": 44, "sd": 17, "min": 1, "max": 95, "int": True}),
        (["wait_minutes", "wait_time", "Wait (min)"], "num", "skewed", {"scale": 22}),
        (["satisfaction", "satisfaction_score"], "num", "linked", {"to": "wait_minutes", "slope": -0.03, "base": 8.6, "noise": 1.1, "clip": [0, 10]}),
        (["insurance", "payer"], "cat", "choice", {"of": ["Private", "Medicaid", "Medicare", "Uninsured"]}),
    ]),
    "air_quality": ("air_quality", [
        (["date", "reading_date"], "date", "dates", {"from": 2022, "years": 2}),
        (["station", "monitor", "Site Name"], "cat", "choice", {"of": ["Oldtown", "Essex", "Fort McHenry", "Padonia", "Glen Burnie"]}),
        (["pm25", "PM2.5", "pm2_5_ugm3"], "num", "skewed", {"scale": 9}),
        (["ozone_ppb", "ozone", "O3 (ppb)"], "num", "normal", {"mean": 38, "sd": 11}),
        (["temp_c", "temperature", "Temperature (C)"], "num", "seasonal", {"mean": 14, "amp": 11}),
        (["aqi", "AQI"], "num", "linked", {"to": "pm25", "slope": 3.2, "base": 10, "noise": 6}),
    ]),
    "countries": ("countries", [
        (["country", "Country", "country_name"], "cat", "unique_names", {"of": "countries"}),
        (["continent", "region", "Region"], "cat", "choice", {"of": ["Africa", "Asia", "Europe", "Americas", "Oceania"]}),
        (["gdp_per_capita", "GDP per capita (USD)", "gdp_pc"], "num", "lognormal", {"mean": 9.2, "sd": 1.1}),
        (["life_expectancy", "Life expectancy", "life_exp"], "num", "linked", {"to": "gdp_per_capita", "log": True, "slope": 4.8, "base": 28, "noise": 3.5}),
        (["co2_per_capita", "CO2 (t per person)", "co2_pc"], "num", "linked", {"to": "gdp_per_capita", "log": True, "slope": 1.9, "base": -13, "noise": 1.6, "clip": [0.05, 40]}),
        (["population_m", "population (millions)", "pop_millions"], "num", "lognormal", {"mean": 2.4, "sd": 1.6}),
    ]),
    "energy_use": ("building_energy", [
        (["month", "date", "billing_month"], "date", "months", {"from": 2019, "n": 60}),
        (["building", "Building", "site"], "cat", "choice", {"of": ["Library", "Gym", "Lab A", "Lab B", "Dorm 1", "Dorm 2"]}),
        (["kwh", "electricity_kwh", "Electricity (kWh)"], "num", "seasonal", {"mean": 42000, "amp": 9000, "trend": -0.004}),
        (["gas_therms", "gas", "Gas (therms)"], "num", "seasonal", {"mean": 3100, "amp": -1800}),
        (["cost_usd", "cost", "Cost ($)"], "num", "linked", {"to": "kwh", "slope": 0.13, "base": 400, "noise": 600}),
    ]),
    "school_scores": ("school_scores", [
        (["school", "School"], "cat", "choice", {"of": ["Lincoln", "Roosevelt", "Garfield", "Hamilton", "Jefferson", "Adams"]}),
        (["grade", "Grade", "grade_level"], "cat", "choice", {"of": ["Grade 6", "Grade 7", "Grade 8"]}),
        (["attendance_pct", "attendance", "Attendance (%)"], "num", "normal", {"mean": 91, "sd": 5, "max": 100}),
        (["math_score", "Math", "math"], "num", "linked", {"to": "attendance_pct", "slope": 1.4, "base": 110, "noise": 18}),
        (["reading_score", "Reading", "reading"], "num", "linked", {"to": "math_score", "slope": 0.7, "base": 80, "noise": 15}),
        (["free_lunch", "lunch_program"], "cat", "choice", {"of": ["Yes", "No"]}),
    ]),
    "program_outcomes": ("program_outcomes", [
        (["participant_id", "id"], "num", "ids", {}),
        (["cohort", "Cohort", "intake"], "cat", "choice", {"of": ["2022A", "2022B", "2023A", "2023B"]}),
        (["group", "arm", "Treatment"], "cat", "choice", {"of": ["Treatment", "Control"]}),
        (["income_before", "baseline_income", "Income before ($)"], "num", "lognormal", {"mean": 9.9, "sd": 0.5}),
        (["income_after", "endline_income", "Income after ($)"], "num", "linked", {"to": "income_before", "slope": 1.08, "base": 900, "noise": 2500, "group_bonus": 1800}),
        (["hours_trained", "training_hours"], "num", "count", {"mean": 30}),
    ]),
    # ---- never in training: the honest test
    "ride_share": ("trips", [
        (["pickup_date", "date"], "date", "dates", {"from": 2024, "years": 1}),
        (["borough", "zone"], "cat", "choice", {"of": ["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"]}),
        (["distance_mi", "distance", "Trip distance (mi)"], "num", "skewed", {"scale": 3.1}),
        (["fare_usd", "fare", "Fare ($)"], "num", "linked", {"to": "distance_mi", "slope": 2.6, "base": 4, "noise": 3}),
        (["tip_usd", "tip"], "num", "linked", {"to": "fare_usd", "slope": 0.16, "base": 0, "noise": 1.5, "clip": [0, 100]}),
        (["payment", "payment_type"], "cat", "choice", {"of": ["Card", "Cash", "App credit"]}),
    ]),
    "water_quality": ("river_samples", [
        (["sample_year", "year"], "num", "years", {"from": 2000, "n": 24}),
        (["river", "River", "site"], "cat", "choice", {"of": ["Jones Falls", "Gwynns Falls", "Herring Run", "Patapsco"]}),
        (["nitrate_mgl", "nitrate", "Nitrate (mg/L)"], "num", "skewed", {"scale": 1.6, "trend": -0.02}),
        (["dissolved_o2", "DO (mg/L)"], "num", "normal", {"mean": 8.4, "sd": 1.6}),
        (["ecoli_cfu", "E. coli (CFU/100mL)"], "num", "lognormal", {"mean": 5.5, "sd": 1.2}),
    ]),
}
TEST_ONLY_DOMAINS = ["ride_share", "water_quality"]
TRAIN_DOMAINS = [d for d in DOMAINS if d not in TEST_ONLY_DOMAINS]

COUNTRY_NAMES = ["India", "Kenya", "Brazil", "Germany", "Japan", "Peru", "Ghana", "Vietnam", "Canada", "Chile", "Egypt", "France",
                 "Mexico", "Nepal", "Norway", "Spain", "Turkey", "Uganda", "Australia", "Bangladesh", "Colombia", "Ethiopia", "Fiji",
                 "Indonesia", "Italy", "Morocco", "Nigeria", "Pakistan", "Poland", "Rwanda", "Senegal", "Sweden", "Tanzania",
                 "Thailand", "Tunisia", "Ukraine", "Uruguay", "Zambia", "Argentina", "Austria", "Belgium", "Bolivia", "Cambodia",
                 "Denmark", "Ecuador", "Finland", "Greece", "Hungary", "Ireland", "Jordan", "Laos", "Malawi", "Mongolia", "Namibia",
                 "Oman", "Panama", "Portugal", "Qatar", "Romania", "Samoa"]


def _gen_col(rng: np.random.Generator, kind, how, opt, n, built):
    if how == "dates":
        start, span = _ms(opt["from"]), opt["years"] * 365 * DAY
        v = np.sort(start + np.floor(rng.random(n) * span / DAY) * DAY)
        return [float(x) for x in v]
    if how == "months":
        k = opt["n"]
        months = [_ms(opt["from"] + (i // 12), i % 12 + 1) for i in range(k)]
        return [months[i % k] for i in range(n)]
    if how == "years":
        return [float(opt["from"] + int(x)) for x in np.sort(rng.integers(0, opt["n"], n))]
    if how == "choice":
        of = opt["of"]
        w = rng.dirichlet(np.ones(len(of)) * 3)
        return [str(x) for x in rng.choice(of, size=n, p=w)]
    if how == "unique_names":
        names = list(COUNTRY_NAMES)
        rng.shuffle(names)
        return names[:n]
    if how == "ids":
        start = int(rng.integers(1000, 9000))
        return [float(start + i) for i in range(n)]
    if how == "count":
        return [float(x) for x in rng.poisson(opt["mean"], n) + 1]
    if how == "normal":
        v = rng.normal(opt["mean"], opt["sd"], n)
    elif how == "skewed":
        v = rng.gamma(2.0, opt["scale"] / 2, n)
    elif how == "lognormal":
        v = np.exp(rng.normal(opt["mean"], opt["sd"], n))
    elif how == "share":
        v = np.round(rng.choice([0, 0, 0, 5, 10, 15, 20, 25], n).astype(float), 0)
    elif how == "seasonal":
        t = np.arange(n)
        v = opt["mean"] * (1 + opt.get("trend", 0) * t / 12) + opt["amp"] * np.cos(2 * np.pi * (t % 12) / 12) + rng.normal(0, abs(opt["amp"]) * 0.15, n)
    elif how == "money":
        base = np.array(built.get(opt["from"], np.ones(n)), float)
        v = base * rng.gamma(4, opt["base"] / 4, n)
    elif how == "linked":
        src = np.array(built[opt["to"]], float)
        src = np.where(np.isnan(src), np.nanmean(src), src)
        x = np.log(src) if opt.get("log") else src
        v = opt["base"] + opt["slope"] * x + rng.normal(0, opt["noise"], n)
        if opt.get("trend"):
            v = v + opt["trend"] * np.arange(n) / max(1, n) * 20
        if opt.get("group_bonus") and "group" in built:
            v = v + np.where(np.array(built["group"]) == "Treatment", opt["group_bonus"], 0)
        if "clip" in opt:
            v = np.clip(v, *opt["clip"])
    else:
        raise ValueError(how)
    if "min" in opt or "max" in opt:
        v = np.clip(v, opt.get("min", -np.inf), opt.get("max", np.inf))
    v = np.round(v, 0 if opt.get("int") else int(rng.choice([1, 2, 2, 3])) if np.nanmax(np.abs(v)) < 1000 else 0)
    return [float(x) for x in v]


def make_table(domain: str, rng: np.random.Generator) -> Table:
    if domain.startswith("real:"):                     # a real public table (real_tables.py), exactly as the studio reads it
        import copy
        import real_tables
        return copy.copy(real_tables.load(domain[5:]))
    stem, specs = DOMAINS[domain]
    n = int(rng.choice([24, 40, 60, 120, 250, 500, 1200, 3000]))
    if domain == "countries":
        n = int(rng.integers(25, len(COUNTRY_NAMES)))
    built, cols = {}, []
    keep = [s for s in specs if rng.random() > 0.12 or s[1] == "num"]          # sometimes a column is left out
    for names, kind, how, opt in keep:
        key = names[0]
        v = _gen_col(rng, kind, how, opt, n, built)
        built[key] = v
        name = names[int(rng.integers(len(names)))] if rng.random() < 0.6 else names[0]
        if kind in ("num", "date") and how not in ("ids", "years", "unique_names") and rng.random() < 0.35:
            for i in rng.choice(n, size=max(1, int(n * rng.uniform(0.01, 0.08))), replace=False):
                v[i] = float("nan")
        if kind == "cat" and rng.random() < 0.15:
            for i in rng.choice(n, size=max(1, int(n * 0.03)), replace=False):
                v[i] = None
        if kind == "cat":                              # the studio's rule (analyse.js): many different words make a text column
            present = [x for x in v if x is not None]
            u = len(set(present))
            kind = "cat" if u <= 30 or (u <= len(present) * 0.2 and u <= 500) else "text"
        cols.append(Col(name=name, kind=kind, v=list(v), year_like=(how == "years"), id_like=(how == "ids")))
    if rng.random() < 0.5:                                                    # column order is not always the same
        head, rest = cols[:1], cols[1:]
        rng.shuffle(rest)
        cols = head + rest
    fname = f"{stem}{random.Random(int(rng.integers(1 << 30))).choice(['', '_2024', '_export', '_clean', '_v2', ' (1)'])}" + rng.choice([".csv", ".csv", ".xlsx", ".tsv"])
    fmt = {"csv": "CSV", "xlsx": "Spreadsheet", "tsv": "Tab-separated text"}[fname.rsplit(".", 1)[1]]
    return Table(name=fname, cols=cols, format=fmt)
