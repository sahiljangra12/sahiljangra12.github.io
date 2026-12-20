"""Save → Slides and Save → LaTeX (assets/deck.js): a conversation about a table becomes an editable PowerPoint deck
(opened with python-pptx: native charts holding the computed numbers, real tables, speaker notes) and a LaTeX article
(.zip compiled with pdflatex here: figures, booktabs tables, appendix with the code). Public mode: no hosted AI."""
import os, sys, tempfile, subprocess, zipfile, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res
import pandas as pd
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

tmp = tempfile.mkdtemp(); CSV = os.path.join(tmp, "shops.csv")
open(CSV, "w").write("date,region,units,sales\n" + "\n".join(f"2024-{1 + i % 12:02d}-{1 + i % 27:02d},{['North', 'South', 'East', 'West'][i % 4]},{1 + i % 9},{40 + (i % 9) * 11 + (i % 4) * 3}" for i in range(160)) + "\n")
df = pd.read_csv(CSV)
def fask(p, q):
    n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", q); p.click("#fc-go")
    p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=90000)
def save(p, label):
    p.click("#fc-save"); p.wait_for_selector("#fc-savemenu:not([hidden])")
    with p.expect_download(timeout=120000) as dl: p.click(f"#fc-savemenu button:has(b:text-is('{label}'))")
    d = dl.value; path = os.path.join(tmp, d.suggested_filename); d.save_as(path); return path

with sync_playwright() as pw:
    b = pw.chromium.launch(); c, p, errs = make(b, public=True)
    p.goto(BASE); p.wait_for_load_state("networkidle")
    p.set_input_files("#file", CSV); p.wait_for_function("() => document.querySelector('#fc-file').textContent === 'shops.csv' && document.querySelector('#fc-thread .ov')", timeout=30000)
    fask(p, "hi")
    fask(p, "Total sales by region")
    fask(p, "How has sales changed over date?")
    p.wait_for_timeout(1500)
    pp = save(p, "Slides")
    check("slides: a .pptx is saved", pp.endswith("-slides.pptx") and os.path.getsize(pp) > 20000, os.path.basename(pp))
    prs = Presentation(pp); slides = list(prs.slides)
    titles = [next((sh.text_frame.text for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip()), "") for s in slides]
    check("slides: title, data, findings and method, not the small talk", titles[0].startswith("Analysis of shops.csv") and "The data" in titles and "How this was worked out" in titles[-1] and not any(t.lower() == "hi" for t in titles), titles)
    charts = [sh for s in slides for sh in s.shapes if sh.has_chart]
    check("slides: charts are native PowerPoint charts", len(charts) >= 2, len(charts))
    want = df.groupby("region")["sales"].sum().to_dict()
    bar = next((ch.chart for ch in charts if ch.chart.plots and list(ch.chart.plots[0].categories) and set(ch.chart.plots[0].categories) == set(want)), None)
    got = dict(zip(bar.plots[0].categories, bar.plots[0].series[0].values)) if bar else {}
    check("slides: the bar chart holds the computed totals (pandas)", bar is not None and all(abs(got[k] - v) < 1e-6 for k, v in want.items()), (got, want))
    tables = [sh for s in slides for sh in s.shapes if sh.shape_type == MSO_SHAPE_TYPE.TABLE or getattr(sh, "has_table", False)]
    check("slides: the variables are a real table", any(sh.table.cell(0, 0).text == "Variable" for sh in tables if sh.has_table))
    notes = [s.notes_slide.notes_text_frame.text for s in slides if s.has_notes_slide]
    check("slides: the full answer is in the speaker notes", any("Total sales by region" in n for n in notes), notes[:2])
    zp = save(p, "LaTeX")
    z = zipfile.ZipFile(zp); names = z.namelist()
    check("latex: a .zip with main.tex, figures and a readme", "main.tex" in names and any(n.startswith("figures/") and n.endswith(".png") for n in names) and "README.txt" in names, names)
    d = os.path.join(tmp, "tex"); z.extractall(d); src = open(os.path.join(d, "main.tex")).read()
    check("latex: booktabs tables, figures, results and limitations", "\\toprule" in src and "\\includegraphics" in src and "\\section{Results}" in src and "\\section{Limitations}" in src, src[:200])
    r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"], cwd=d, capture_output=True, text=True, timeout=180)
    pdf = os.path.join(d, "main.pdf")
    check("latex: compiles with pdflatex", r.returncode == 0 and os.path.exists(pdf), r.stdout[-600:])
    if os.path.exists(pdf):
        t = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout
        top = max(want, key=want.get)
        check("latex: the PDF carries the findings", "Analysis of shops.csv" in t and top in t and "Figure 1" in t, t[:300])
    check("no errors on the page", not errs, errs[:3])
    b.close()
print(f"{sum(res)}/{len(res)} checks passed"); sys.exit(0 if all(res) else 1)
