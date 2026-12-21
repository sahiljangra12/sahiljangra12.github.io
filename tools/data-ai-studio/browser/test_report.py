"""Reports typeset with Typst (assets/report.js): from the table and the conversation to a LaTeX-style PDF, on the device.
Checks the panel, the PDF's contents (title, abstract, column table, findings with numbered figures and tables, appendix),
editing, choosing sections, the self-contained .typ download, Markdown to Typst (tables, maths, lists, code, links and
characters Typst treats specially), errors in hand-edited source, and that nothing leaves the site. Run by run.sh (8766)."""
import os, sys, tempfile, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res, shot

tmp = tempfile.mkdtemp(); CSV = os.path.join(tmp, "shops.csv")
open(CSV, "w").write("date,region,units,sales\n" + "\n".join(f"2024-{1 + i % 12:02d}-{1 + i % 27:02d},{['North', 'South', 'East', 'West'][i % 4]},{1 + i % 9},{40 + (i % 9) * 11 + (i % 4) * 3}" for i in range(160)) + "\n")
def text_of(pdf_bytes):
    f = os.path.join(tmp, "r.pdf"); open(f, "wb").write(pdf_bytes)
    return subprocess.run(["pdftotext", "-layout", f, "-"], capture_output=True, text=True).stdout
def fask(p, q):
    n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", q); p.click("#fc-go")
    p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=90000)
def ready(p):
    p.wait_for_function("() => /pages ·/.test(document.querySelector('.rp-status').textContent) || document.querySelector('.rp-status.bad')", timeout=120000)
    return p.inner_text(".rp-status")
def pdf(p):
    with p.expect_download() as dl: p.click(".rp-pdf")
    return open(dl.value.path(), "rb").read()

MD = r"""Revenue rose **12.5%** to $5,000 in Q4, against _expectations_ of #3 @team [see the source](https://example.org/a?b=1&c=2).

| Region | Mean | n |
|---|---:|---:|
| North | 25.49 | 831 |
| West* | 24.26 | 617 |

1. First point with `code_here` and a path a/b//c
2. Second point
   - nested item with <angle> brackets ~ and [brackets]

The estimator is $\hat{\beta} = (X^\top X)^{-1} X^\top y$ and the test gives p < 0.05.

$$\bar{x} = \frac{1}{n}\sum_{i=1}^{n} x_i$$

> A quoted caveat: correlation is not causation.

```python
df.groupby("region")["sales"].mean()  # comment with // slashes
```
= not a heading
- a list item
"""

with sync_playwright() as pw:
    b = pw.chromium.launch()
    c, p, errs = make(b, vp=(1400, 950), public=True)
    outside = []
    p.on("request", lambda r: outside.append(r.url) if not r.url.startswith(BASE) and not r.url.startswith(("data:", "blob:")) else None)
    p.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}")
    p.goto(BASE)
    p.set_input_files("#file", CSV); p.wait_for_function("() => document.querySelectorAll('#fc-thread .msg').length === 1", timeout=30000)
    # ---- a report before any question: the data section alone
    p.click("#fc-save"); item = p.locator("#fc-savemenu button:has(b:text-is('Report'))")
    check("the Save menu offers a typeset report, even before a question", item.count() == 1 and item.is_enabled())
    item.click(); st = ready(p)
    check("report: typeset with no questions yet (title, abstract, the data)", "pages" in st, st)
    t = text_of(pdf(p))
    check("report: title, abstract and the column table", "Analysis of shops.csv" in t and "Abstract" in t and "Table 1." in t and "160 rows" in t, t[:300])
    p.click(".rp-x")
    for q in ["How has sales changed over date?", "Average sales by region", "sql: SELECT region, count(*) AS n, round(avg(sales), 2) AS mean_sales FROM data GROUP BY 1 ORDER BY 1", "hello there"]: fask(p, q)
    p.wait_for_timeout(1200)
    p.click("#fc-save"); p.locator("#fc-savemenu button:has(b:text-is('Report'))").click(); st = ready(p)
    ticks = p.evaluate("[...document.querySelectorAll('.rp-qs input')].map(i => i.checked)")
    check("report: findings are ticked, small talk is not", ticks == [True, True, True, False], str(ticks))
    check("report: the preview shows every page", p.locator(".rp-pages canvas").count() >= 2 and "pages" in st, st)
    shot(p, "report-panel.png")
    raw = pdf(p); t = text_of(raw)
    check("PDF: a real PDF", raw.startswith(b"%PDF"))
    check("PDF: each question is a numbered section, with numbered figures and tables",
          "2.1 Total sales by month" in t and "hello there" not in t.lower() and "2.2 Average sales by region" in t and "Query 3: region, n and mean_sales" in t and "Figure 1." in t and "Figure 2." in t and "Table 2." in t, t[:1500])
    check("PDF: the appendix shows the SQL and names the software", "Methods and reproducibility" in t and "GROUP BY 1" in t and "DuckDB" in t)
    check("PDF: the figures in it match the answers", "North" in t and "mean_sales" in t)
    # ---- editing
    p.fill(".rp-form input[name=title]", "Regional sales, 2024"); p.fill(".rp-form input[name=authors]", "Sahil, A. Researcher"); p.fill(".rp-form input[name=affiliation]", "Johns Hopkins University")
    p.wait_for_timeout(600); ready(p); t = text_of(pdf(p))
    check("editing: title, authors and affiliation appear", "Regional sales, 2024" in t and "Sahil, A. Researcher" in t and "Johns Hopkins University" in t, t[:300])
    p.locator(".rp-qs input").nth(1).uncheck(); p.wait_for_timeout(600); ready(p); t = text_of(pdf(p))
    check("sections: an unticked question is left out", "2.2 Average sales by region" not in t and "Total sales by month" in t)
    p.locator(".rp-qs input").nth(1).check(); p.select_option(".rp-form select[name=paper]", "a4"); p.wait_for_timeout(600); ready(p)
    # ---- the .typ download stands alone
    with p.expect_download() as dl: p.click(".rp-typ")
    typ = open(dl.value.path()).read()
    check("source: one self-contained .typ file (the template and the charts inside it)", typ.startswith("#let accent") and "#show: report.with(" in typ and "image(bytes(" in typ and '#import' not in typ)
    # ---- Markdown to Typst, typeset for real
    r = p.evaluate("""async md => { const e = await Report.engine(); const body = Report.markdown(md, e.m);
      e.c.addSource('/template.typ', e.template); e.c.addSource('/t.typ', '#import "/template.typ": *\\n' + body);
      const out = await e.c.compile({ mainFilePath: '/t.typ', format: 1, diagnostics: 'full' }); return { ok: !!out.result, body, errs: (out.diagnostics || []).filter(d => d.severity === 'error').map(d => d.message), pdf: out.result ? Array.from(out.result) : [] }; }""", MD)
    t = text_of(bytes(r["pdf"])) if r["ok"] else ""
    check("markdown: a rich answer typesets without errors", r["ok"] and not r["errs"], (r["errs"], r["body"][:600]))
    check("markdown: special characters survive as text ($5,000, #3, @team, //, <angle>, = at a line start)", all(x in t for x in ["$5,000", "#3", "@team", "a/b//c", "<angle>", "= not a heading", "West*"]), t[:800])
    check("markdown: tables, maths, quotes, code and links become Typst", "btable(" in r["body"] and "$hat(beta)" in r["body"] and "#note[" in r["body"] and "```python" in r["body"] and '#link("https://example.org/a?b=1&c=2")' in r["body"])
    # ---- a mistake in hand-edited source is explained
    p.locator(".rp-src summary").click(); area = p.locator(".rp-form textarea[name=src]")
    area.fill(area.input_value() + "\n#this-is-not-a-function()\n"); p.wait_for_timeout(700); st = ready(p)
    check("source: an error is shown with its line, and the last good PDF is kept", "error" in st.lower() and "line" in st and p.locator(".rp-pdf").is_enabled(), st)
    p.click(".rp-reset"); st = ready(p)
    check("source: reset brings back the generated document", "pages" in st, st)
    check("nothing left the site (Typst runs on this device)", not outside, outside[:4])
    check("no page errors", not errs, errs[:3])
    c.close(); b.close()
print(f"{sum(res)} of {len(res)} passed")
raise SystemExit(0 if all(res) else 1)
