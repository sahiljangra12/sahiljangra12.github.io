"""The first look at a table: shown at once, numbers computed (checked against pandas), labels from the file kept apart
from guesses, corrections kept after a reload and sent with the column summaries, and it fits a phone."""
import os, sys, tempfile, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from lib import BASE, check, make, res, shot, mlog
from playwright.sync_api import sync_playwright

tmp = tempfile.mkdtemp()
rng = np.random.default_rng(7)
n = 400
df = pd.DataFrame({
    "person_id": np.arange(1, n + 1),
    "age": rng.integers(18, 80, n),
    "education": rng.choice(["Primary", "Secondary", "Graduate"], n),
    "income": np.round(rng.normal(52000, 15000, n), 2),
    "health_score": np.round(rng.normal(70, 10, n), 1),
    "year": rng.integers(2015, 2024, n),
})
df["income"] = df["income"] + df["age"] * 800                  # a real link for the relationship list
df.loc[rng.choice(n, 120, replace=False), "health_score"] = np.nan   # 30% missing: a warning
df.loc[5, "income"] = 9_000_000                                 # one far value
df = pd.concat([df, df.iloc[[10, 11]]], ignore_index=True)       # two exact repeats
CSV = os.path.join(tmp, "health_survey.csv"); df.to_csv(CSV, index=False)
DTA = os.path.join(tmp, "labelled.dta")
pd.DataFrame({"inc": [10.0, 20.0, 30.0, 25.0], "grp": [1, 2, 1, 2]}).to_stata(DTA, write_index=False, variable_labels={"inc": "Household income (USD)", "grp": "Treatment group"})

def opn(p, path, name):
    p.set_input_files("#file", path)
    p.wait_for_function("n => document.querySelector('#fc-file').textContent === n && document.querySelector('#fc-thread .ov')", arg=name, timeout=30000)

with sync_playwright() as pw:
    b = pw.chromium.launch()
    c, p, errs = make(b)
    p.goto(BASE); p.wait_for_load_state("networkidle")
    opn(p, CSV, "health_survey.csv")
    kp = p.eval_on_selector_all("#fc-thread .ov-kpi", "xs => xs.map(x => [x.querySelector('span').textContent, x.querySelector('b').textContent])")
    k = dict(kp)
    check("overview: shown as soon as the table opens, with no question asked", len(kp) == 4 and p.locator("#fc-thread .msg").count() == 1, kp)
    check("overview: observations and variables match the file", k.get("Observations") == f"{len(df):,}" and k.get("Variables") == str(df.shape[1]), k)
    miss = df.isna().sum().sum() / df.size
    check("overview: missing share matches pandas", k.get("Missing values") == f"{miss*100:.1f}%", (k.get("Missing values"), miss))
    check("overview: duplicate rows match pandas", k.get("Duplicate rows") == str(int(df.duplicated().sum())), (k.get("Duplicate rows"), int(df.duplicated().sum())))
    rows = p.eval_on_selector_all("#fc-thread .ov-table tbody tr:not(.ov-open)", "rs => rs.map(r => [...r.cells].map(c => c.textContent.trim()))")
    names = [r[0] for r in rows]
    check("dictionary: one row per variable", names == list(df.columns), names)
    hs = next(r for r in rows if r[0] == "health_score")
    check("dictionary: per-variable missing share is right", hs[3] == f"{df['health_score'].isna().mean()*100:.0f}%", hs)
    check("dictionary: meanings with no label are marked as inferred", all("Inferred" in r[2] for r in rows), [r[2] for r in rows])
    pid = next(r for r in rows if r[0] == "person_id"); check("dictionary: a running number is read as an identifier", "Identifier" in pid[2], pid)
    p.fill("#fc-thread .ov-tools input", "inc");
    check("dictionary: search filters the variables", p.locator("#fc-thread .ov-table tbody tr:not(.ov-open)").count() == 1)
    p.fill("#fc-thread .ov-tools input", "")
    p.click("#fc-thread .ov-table th:nth-child(4) button"); p.click("#fc-thread .ov-table th:nth-child(4) button")
    first = p.eval_on_selector("#fc-thread .ov-table tbody tr td", "td => td.textContent.trim()")
    check("dictionary: sorting by Missing puts the emptiest first", first == "health_score", first)
    text = p.inner_text("#fc-thread .ov")
    check("quality: the 30% gap, the repeats and the far value are flagged", "health_score is missing in 30%" in text and "2 rows exactly repeat" in text and "income has 1 value far outside" in text, text[:600])
    check("structure: year coverage and the age–income link are reported", "year covers 2015 to 2023" in text and "age and income move together" in text and "Possible identifier: person_id" in text and "not a cause" in text, [l for l in text.splitlines() if "cover" in l or "move" in l or "identifier" in l])
    recs = p.eval_on_selector_all("#fc-thread .ov-rec b", "xs => xs.map(x => x.textContent)")
    check("recommendations: fit the columns", "Regression" in recs and "Correlation" in recs and any("ANOVA" in r for r in recs), recs)
    # a correction is kept and reaches the column summaries
    p.click("#fc-thread .ov-table .ov-name:text-is('education')")
    p.fill("#fc-thread .ov-fix input", "Highest level of school finished"); p.click("#fc-thread .ov-fix button[type=submit]")
    ed = p.eval_on_selector_all("#fc-thread .ov-table tbody tr:not(.ov-open)", "rs => rs.filter(r => r.cells[0].textContent === 'education').map(r => r.cells[2].textContent)")[0]
    check("correction: shown as the person's words", "Highest level of school finished" in ed and "You wrote" in ed, ed)
    sent = p.evaluate("() => Overview.descFor(T, 'education')")
    check("correction: attached to the column the AI is told about", sent == "Highest level of school finished", sent)
    p.wait_for_timeout(900); p.evaluate("() => document.querySelector('#fc-thread .ov').scrollIntoView()"); shot(p, "overview-desktop.png")
    p.reload(); p.wait_for_load_state("networkidle"); opn(p, CSV, "health_survey.csv")
    ed2 = p.eval_on_selector_all("#fc-thread .ov-table tbody tr:not(.ov-open)", "rs => rs.map(r => r.cells[2].textContent)")[2]
    check("correction: still there after a reload", "Highest level of school finished" in ed2, ed2)
    rec = p.locator("#fc-thread .ov-rec").first; rec.click()
    p.wait_for_function("() => document.querySelectorAll('#fc-thread .msg.ai').length > 1 && document.querySelector('#fc-go').dataset.state === 'send'", timeout=60000)
    check("recommendation: one tap asks it and gets an answer", p.locator("#fc-thread .msg.ai").count() >= 2)
    # labels stored in a Stata file
    opn(p, DTA, "labelled.dta")
    lab = p.eval_on_selector_all("#fc-thread .ov-table tbody tr:not(.ov-open)", "rs => rs.map(r => r.cells[2].textContent)")
    check("file labels: shown as From the file, never as a guess", "Household income (USD)" in lab[0] and "From the file" in lab[0] and "Treatment group" in lab[1], lab)
    check("no errors on the page", not errs, errs[:3])
    c.close()
    for theme in ("light", "dark"):
        c, p, errs = make(b, vp=(390, 760), light=theme == "light", dark=theme == "dark")
        p.goto(BASE); p.wait_for_load_state("networkidle"); opn(p, CSV, "health_survey.csv")
        wide = p.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        ov = p.evaluate("() => { const r = document.querySelector('#fc-thread .ov').getBoundingClientRect(); return [r.left, r.right, innerWidth]; }")
        check(f"phone ({theme}): the overview fits without sideways scrolling", wide <= 1 and ov[0] >= 0 and ov[1] <= ov[2] + 1, (wide, ov))
        p.wait_for_timeout(900); p.evaluate("() => document.querySelector('#fc-thread .ov').scrollIntoView()"); shot(p, f"overview-phone-{theme}.png"); c.close()
    b.close()
print(f"{sum(res)}/{len(res)} checks passed"); sys.exit(0 if all(res) else 1)
