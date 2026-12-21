"""Stata, SPSS, R and Python workspaces: a Stata data file opens its console beside the chat; plain English becomes code that
uses the table's own columns, runs, and is explained with next steps; SPSS syntax runs; a do-file opened before its data
loads into the editor once the data is open."""
import os, tempfile
import pandas as pd
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

D = tempfile.mkdtemp()
df = pd.DataFrame({"hh_id": range(60), "village": [f"V{i % 5}" for i in range(60)], "income": [1000 + 37 * i - 120 * (i % 2) for i in range(60)],
                   "female_head": [i % 2 for i in range(60)], "hh_size": [2 + i % 6 for i in range(60)]})
DTA = f"{D}/households.dta"; df.to_stata(DTA, write_index=False)
DO = f"{D}/analysis.do"; open(DO, "w").write("summarize income\nregress income female_head hh_size\n")

def run(p, cmd, wait=60000):
    n = p.locator("#cd-log .cd-entry").count(); p.fill("#cd-box", cmd); p.click("#cd-run")
    p.wait_for_function("n => document.querySelectorAll('#cd-log .cd-entry').length > n && !document.querySelector('#cd-run').disabled", arg=n, timeout=wait)
    p.wait_for_timeout(300); return p.locator("#cd-log .cd-entry").last

with sync_playwright() as pw:
    b = pw.chromium.launch(); c, p, errs = make(b, vp=(1400, 900), public=True)
    p.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}")
    p.goto(BASE); p.wait_for_timeout(600); p.set_input_files("#file", DTA); p.wait_for_timeout(5000)
    check("a Stata file opens the Stata console beside the chat", p.locator("#pane-code").is_visible() and p.locator("#cd-modes button[aria-pressed=true]").inner_text() == "Stata" and p.locator("#fc-q").is_visible())
    e = run(p, "regress income on female head controlling for village with robust errors", 120000)
    t = e.inner_text()
    check("plain English: the Stata code uses the table's columns", "regress income female_head i.village, vce(robust)" in t, t[:300])
    check("plain English: the model runs", "Number of obs" in t, t[:400])
    check("plain English: the output is explained in words", "female_head" in e.locator(".cd-explain").inner_text() and "p =" in e.locator(".cd-explain").inner_text(), e.locator(".cd-explain").all_inner_texts())
    check("plain English: next analyses are offered", e.locator(".cd-next button").count() >= 2, e.locator(".cd-next button").all_inner_texts())
    check("plain English: the code is left in the editor", p.input_value("#cd-box").startswith("regress income"))
    e = run(p, "Add hh_size as a control"); t = e.inner_text()
    check("a follow-up builds on the last model", "regress income female_head i.village hh_size, vce(robust)" in t and "Number of obs" in t, t[:300])
    e = run(p, "compare income between female_head"); t = e.inner_text()
    check("plain English: a comparison becomes a t-test", "ttest income, by(female_head)" in t, t[:300])
    e = run(p, "regress income female_head hh_size"); t = e.inner_text()
    check("Stata syntax still runs as Stata", "Number of obs" in t and "cd-gen" not in e.inner_html(), t[:200])
    p.click("#cd-modes button[data-m=spss]"); p.wait_for_timeout(300)
    e = run(p, "REGRESSION\n  /DEPENDENT income\n  /METHOD=ENTER female_head hh_size."); t = e.inner_text()
    check("SPSS syntax runs (translated to the engine)", "Number of obs" in t and "regress income female_head hh_size" in e.locator(".cd-how").text_content(), t[:300])
    e = run(p, "DESCRIPTIVES VARIABLES=income hh_size."); t = e.inner_text()
    check("SPSS descriptives", "income" in t and "Obs" in t, t[:300])
    e = run(p, "frequencies of village"); t = e.inner_text()
    check("SPSS mode: plain English gives SPSS syntax", "FREQUENCIES VARIABLES=village." in t and "V0" in t, t[:300])
    p.click("#cd-modes button[data-m=python]"); p.wait_for_timeout(300)
    e = run(p, "correlation between income and hh_size", 120000); t = e.inner_text()
    check("Python mode: plain English gives pandas code", 'df[["income","hh_size"]].corr()' in t, t[:300])
    check("no page errors", not errs, errs[:3])
    c.close()

    c, p, errs = make(b, vp=(1400, 900), public=True)
    p.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}")
    p.goto(BASE); p.wait_for_timeout(600); p.set_input_files("#file", DO); p.wait_for_timeout(2500)
    hello = p.locator("#fc-thread .msg.ai").last.inner_text()
    check("a do-file alone: the chat says it will load into the editor when the data opens", "loads into its editor" in hello, hello[:300])
    p.set_input_files("#file", DTA); p.wait_for_timeout(6000)
    check("then the data: the do-file is in the Stata editor, waiting for Run", "regress income female_head hh_size" in p.input_value("#cd-box") and p.locator("#pane-code").is_visible())
    c.close()

    c, p, errs = make(b, vp=(390, 844), public=True)
    p.goto(BASE); p.wait_for_timeout(600); p.set_input_files("#file", DTA); p.wait_for_timeout(5000)
    check("phone: the chat stays in front after a Stata file opens", p.locator("#fc-q").is_visible())
    check("phone: no sideways scrolling", p.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"))
    c.close(); b.close()
print(f"{sum(res)} of {len(res)} passed")
raise SystemExit(0 if all(res) else 1)
