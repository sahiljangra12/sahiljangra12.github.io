"""A deep analysis on its own: right after a table opens (no form to fill in), and when asked for a full analysis. It names
the main measure, checks the data, finds the trend, the group differences with their tests, what moves with the measure,
a model of what explains it, ranked findings and next steps, with charts. Without any AI."""
import os, tempfile, random
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

random.seed(3); D = tempfile.mkdtemp(); CSV = f"{D}/sales.csv"
rows = ["date,region,product,units,price,revenue"]
for i in range(360):
    reg = ["North", "South", "East", "West"][i % 4]; u = 2 + (i % 7) + (3 if reg == "North" else 0); pr = [300, 500, 900][i % 3]
    rows.append(f"2026-{1 + i % 12:02d}-{1 + i % 27:02d},{reg},{['A', 'B', 'C'][i % 3]},{u},{pr},{u * pr + i * 2}")
open(CSV, "w").write("\n".join(rows) + "\n")
with sync_playwright() as pw:
    b = pw.chromium.launch(); c, p, errs = make(b, public=True, deep=True)
    p.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}")
    p.goto(BASE); p.wait_for_timeout(600); p.set_input_files("#file", CSV)
    p.wait_for_function("() => [...document.querySelectorAll('#fc-thread .msg.ai')].some(m => /Key findings/.test(m.innerText))", timeout=60000)
    m = p.locator("#fc-thread .msg.ai").last; t = m.inner_text()
    check("opens with a deep analysis, no form", p.locator("dialog[open]").count() == 0 and "Key findings" in t, t[:200])
    check("it picks the main measure", "Main measure: revenue" in t, t[:400])
    check("group differences with a test", "Differences across groups" in t and "region" in t and ("ANOVA" in t or "Kruskal" in t), t[:900])
    check("what moves with it", "What moves with revenue" in t and "Spearman" in t)
    check("a model of what explains it", "What explains revenue, together" in t and "%" in t)
    check("next steps", "What to do next" in t)
    check("charts drawn, none empty", m.locator("svg").count() >= 3 and "No rows have both values" not in t, m.locator("svg").count())
    check("a trend over time", "Over time" in t and "Mann–Kendall" in t)
    n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", "Run a full analysis"); p.click("#fc-go")
    p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=60000)
    check("asking for a full analysis runs it, no planning form", p.locator("dialog[open]").count() == 0 and "Key findings" in p.locator("#fc-thread .msg.ai").last.inner_text())
    check("no page errors", not errs, errs[:3])
    b.close()
print(f"{sum(res)} of {len(res)} passed")
raise SystemExit(0 if all(res) else 1)
