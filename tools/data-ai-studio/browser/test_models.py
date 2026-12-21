"""margins, survival, multilevel and survey models in the Stata console, run in the browser's Python (Pyodide): the same
commands check_stata_models.py checks in CPython against lifelines, statsmodels and samplics. Nothing may leave the site."""
import os, csv, tempfile, re
import numpy as np
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res
rng = np.random.default_rng(3); n = 240
grp = rng.integers(0, 2, n); age = np.round(rng.normal(60, 8, n), 1); T = rng.exponential(10 / np.exp(0.6 * grp), n); C = rng.exponential(15, n)
school = np.repeat(np.arange(24), 10); hours = np.round(rng.normal(5, 2, n), 2); score = np.round(50 + 1.2 * hours + rng.normal(0, 2, 24)[school] + rng.normal(0, 3, n), 2)
st = rng.integers(0, 3, n); psu = st * 10 + rng.integers(0, 5, n); w = np.round(rng.uniform(1, 4, n), 2); y = (rng.random(n) < 1 / (1 + np.exp(-(hours - 5) * 0.6))).astype(int)
tmp = tempfile.mkdtemp(); F = os.path.join(tmp, "study.csv")
with open(F, "w", newline="") as fh:
    wr = csv.writer(fh); wr.writerow(["time", "died", "grp", "age", "school", "hours", "score", "st", "psu", "w", "passed"])
    wr.writerows(zip(np.round(np.minimum(T, C), 4) + 0.001, (T <= C).astype(int), grp, age, school, hours, score, st, psu, w, y))
def run(p, code, timeout=300000):
    k = p.locator("#cd-log .cd-entry").count(); p.fill("#cd-box", code); p.click("#cd-run")
    p.wait_for_function("k => document.querySelectorAll('#cd-log .cd-entry').length > k && !document.querySelector('#cd-run').disabled", arg=k, timeout=timeout)
    return p.locator("#cd-log .cd-entry").last
with sync_playwright() as pw:
    b = pw.chromium.launch(); c, p, errs = make(b, public=True)
    p.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}")   # on-device work only; the AI overview is tested in test_about
    outside = []; p.on("request", lambda r: outside.append(r.url) if not r.url.startswith(BASE) and not r.url.startswith(("data:", "blob:")) else None)
    p.goto(BASE); p.set_input_files("#file", F); p.wait_for_function("() => T && T.name === 'study.csv'", timeout=30000)
    p.click("#v-explore"); p.click('#ptabs button[data-t="pane-code"]'); p.wait_for_selector("#cd-box")
    check("console says it is the studio's own Stata-compatible interpreter", "not StataCorp" in p.inner_text("#pane-code"))
    out = run(p, "logit passed hours age\nmargins, dydx(hours)").inner_text()
    check("margins after logit: average marginal effect table", "Average marginal effects" in out and "Delta-method" in out and re.search(r"hours \|\s+\.\d", out), out[-400:])
    e = run(p, "stset time, failure(died)\nsts graph, by(grp)\nsts test grp\nstcox grp age")
    out = e.inner_text()
    check("survival: stset, log-rank test and Cox hazard ratios", "failures in single-record" in out and "Log-rank test" in out and "Haz. ratio" in out, out[-400:])
    check("survival: the Kaplan–Meier curve is drawn", e.locator("svg").count() >= 1)
    out = run(p, "mixed score hours || school:").inner_text()
    check("mixed: random-intercept model with variance components and ICC", "Mixed-effects ML regression" in out and "var(_cons)" in out and "Intraclass correlation" in out, out[-300:])
    out = run(p, "svyset psu [pw=w], strata(st)\nsvy: mean score\nsvy: regress score hours").inner_text()
    check("svy: mean and regression with linearized standard errors", "Survey: Mean estimation" in out and "Survey: Linear regression" in out and "Linearized" in out and "Design df" in out, out[-300:])
    check("nothing left the site", not outside, outside[:3])
    check("no errors on the page", not errs, errs[:3])
    b.close()
print(f"{sum(res)}/{len(res)} passed")
import sys; sys.exit(0 if all(res) else 1)
