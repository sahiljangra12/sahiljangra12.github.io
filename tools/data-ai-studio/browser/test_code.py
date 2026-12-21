"""The Stata · R · Python tab: Stata commands and do-files on the table (output in Stata's layout, graphs, table changes
with Undo, errors as r(#)), real R with webR (data frame, lm, plots, data back as the table), and Python with pandas.
Checks Stata's numbers against statsmodels and R's against the same fit. Nothing may leave the site."""
import os, csv, tempfile, re
import numpy as np
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

rng = np.random.default_rng(7); n = 150
region = rng.choice(["East", "West", "North"], n); units = rng.integers(1, 10, n); price = np.round(rng.normal(50, 8, n), 2)
revenue = np.round(units * price + rng.normal(0, 20, n), 2)
tmp = tempfile.mkdtemp(); F = os.path.join(tmp, "shop.csv")
with open(F, "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["region", "units", "price", "revenue"]); w.writerows(zip(region, units, price, revenue))
X = np.column_stack([units, price, np.ones(n)]); beta = np.linalg.lstsq(X, revenue, rcond=None)[0]
resid = revenue - X @ beta; r2 = 1 - (resid ** 2).sum() / ((revenue - revenue.mean()) ** 2).sum()

def run(p, code, mode=None, timeout=300000):
    if mode: p.click(f'#cd-modes button[data-m="{mode}"]')
    k = p.locator("#cd-log .cd-entry").count(); p.fill("#cd-box", code); p.click("#cd-run")
    p.wait_for_function("k => document.querySelectorAll('#cd-log .cd-entry').length > k && !document.querySelector('#cd-run').disabled", arg=k, timeout=timeout)
    return p.locator("#cd-log .cd-entry").last
with sync_playwright() as pw:
    b = pw.chromium.launch(); c, p, errs = make(b, public=True)
    outside = []; p.on("request", lambda r: outside.append(r.url) if not r.url.startswith(BASE) and not r.url.startswith(("data:", "blob:")) else None)
    p.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}")
    p.goto(BASE); p.set_input_files("#file", F); p.wait_for_function("() => T && T.name === 'shop.csv'", timeout=30000)
    p.click("#v-explore"); p.click('#ptabs button[data-t="pane-code"]'); p.wait_for_selector("#cd-box")
    check("code tab: Stata, SPSS, R and Python, with examples from the columns", p.locator("#cd-modes button").count() == 4 and p.locator(".cd-chip").count() >= 5)

    e = run(p, "* a do-file\nsummarize revenue\ntab region\nregress revenue units price")
    out = e.inner_text()
    check("Stata summarize: Obs and Mean as Stata prints them", re.search(r"revenue \|\s+150\s+" + re.escape(f"{revenue.mean():.7g}".lstrip("0")[:6]), out) is not None, out[:300])
    check("Stata tabulate: counts add up", f"{(region == 'East').sum()}" in out and "Total |        150" in out)
    coef = re.search(r"units \|\s+(-?[\d.]+)", out)
    check("Stata regress matches least squares", coef and abs(float(coef.group(1)) - beta[0]) < 1e-4 * max(1, abs(beta[0])) and f"{r2:.4f}" in out, (coef and coef.group(1), beta[0], r2))
    e = run(p, "gen rev_per_unit = revenue / units\nbysort region: egen mean_price = mean(price)\nkeep if units > 2")
    check("Stata changes the table (generate, egen, keep)", p.evaluate("() => T.cols.map(c => c.name)").count("rev_per_unit") == 1 and p.evaluate("() => T.n") == int((units > 2).sum()) and "Table updated" in e.inner_text())
    e.locator("button:text('Undo')").click(); p.wait_for_function("() => T.n === 150", timeout=60000)
    check("Undo puts the table back", p.evaluate("() => T.n") == 150)
    e = run(p, "histogram price\ntwoway (scatter revenue price) (lfit revenue price)\ngraph bar (mean) revenue, over(region)")
    check("Stata graphs are drawn", e.locator(".cd-chart").count() == 3, e.locator(".cd-chart").count())
    e = run(p, "summarize nosuch")
    check("Stata errors read as in Stata", "variable nosuch not found" in e.inner_text() and "r(111);" in e.inner_text())
    e = run(p, "logit units price")
    check("logit on an outcome that never varies stops as Stata does", "outcome does not vary" in e.inner_text() and "r(2000);" in e.inner_text(), e.inner_text()[:200])
    e = run(p, "preserve\ngen big = revenue > 250\nlogit big price units\nrestore")
    z = re.search(r"units \|\s+(-?[\d.]+)", e.inner_text())
    check("logit on a 0/1 outcome", "Logistic regression" in e.inner_text() and "Pseudo R2" in e.inner_text() and z and float(z.group(1)) > 0, e.inner_text()[:200])

    # panel models: fixed effects must equal least squares with a dummy for every group
    D = np.column_stack([units, price] + [(region == g).astype(float) for g in ["East", "North", "West"]]); bfe = np.linalg.lstsq(D, revenue, rcond=None)[0]
    e = run(p, "encode region, generate(rid)\nxtset rid\nxtreg revenue units price, fe\nareg revenue units price, absorb(region)\nreghdfe revenue units price, absorb(region) vce(cluster region)\ndrop rid")
    out = e.inner_text(); got = [float(x) for x in re.findall(r"units \|\s+(-?[\d.]+)", out)]
    check("xtreg fe, areg and reghdfe give the within estimate", len(got) == 3 and all(abs(x - bfe[0]) < 1e-4 * max(1, abs(bfe[0])) for x in got) and "Fixed-effects (within) regression" in out and "sigma_u" in out and "Absorbed degrees of freedom" in out, (got, bfe[0]))
    e = run(p, "df.groupby('region')['revenue'].mean().round(2)", "python")
    got = e.inner_text()
    check("Python: pandas on the table as df", str(round(revenue[region == "East"].mean(), 2)) in got, got[:200])

    e = run(p, "fit <- lm(revenue ~ units + price, data = data)\nprint(round(coef(fit), 4))\nplot(data$price, data$revenue)\ndata$double <- data$units * 2", "r", timeout=600000)
    out = e.inner_text()
    check("R (webR): lm on the table gives the same fit", f"{beta[0]:.4f}" in out or f"{round(beta[0], 4)}" in out, out[:300])
    check("R draws plots", e.locator(".cd-plot").count() == 1)
    e.locator(".cd-use").click(); p.wait_for_function("() => T.cols.some(c => c.name === 'double')", timeout=60000)
    check("R's data frame can become the table", p.evaluate("() => T.cols.find(c => c.name === 'double').v[0]") == 2 * int(units[0]))
    check("nothing left the site (Stata, Python and R all ran here)", not outside, outside[:5])
    check("no page errors", not errs, errs[:3])
    b.close()
import sys; print(f"{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
