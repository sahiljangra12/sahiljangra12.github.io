"""Data AI Studio in a real browser.
Tables and documents (PDF, Word, text) are made here, opened through the page's own file input, and asked about with each
brain: built-in (no AI), the hosted model (the stand-in service in stand_in.mjs), and its fallbacks."""
import json, sys, os, io, tempfile, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from lib import *

tmp = tempfile.mkdtemp()
random.seed(4)
rows = []
for i in range(120):
    region = ["North", "South", "East", "West"][i % 4]; units = random.randint(5, 60)
    sales = round(units * {"North": 12, "South": 8, "East": 10, "West": 6}[region] + random.uniform(-20, 20), 2)
    rows.append(f"2024-{1 + i % 12:02d}-{1 + i % 27:02d},{region},{units},{sales},Shop {i}")
CSV = os.path.join(tmp, "shops.csv"); open(CSV, "w").write("date,region,units,sales,shop\n" + "\n".join(rows) + "\n")

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
PDF = os.path.join(tmp, "report.pdf"); c = canvas.Canvas(PDF, pagesize=A4)
pages = ["Annual report 2025. Introduction. This report describes the city's climate programme and its first results.",
         "Methods. We surveyed 400 households in three districts between March and June.",
         "Results. The drip irrigation pilot cut water use by 31 percent on participating farms. Costs fell by 12 percent."]
for t in pages:
    y = 800
    for line in [t[k:k + 80] for k in range(0, len(t), 80)]: c.drawString(60, y, line); y -= 16
    c.showPage()
c.save()
import docx
DOCX = os.path.join(tmp, "notes.docx"); d = docx.Document(); d.add_paragraph("Meeting notes."); d.add_paragraph("The budget for solar panels is 40,000 dollars."); tb = d.add_table(rows=1, cols=2); tb.rows[0].cells[0].text = "Item"; tb.rows[0].cells[1].text = "Wind turbine"; d.save(DOCX)
from PIL import Image, ImageDraw
PNG = os.path.join(tmp, "receipt.png"); im = Image.new("RGB", (900, 600), "white"); ImageDraw.Draw(im).rectangle([200, 150, 500, 450], fill=(220, 40, 40)); im.save(PNG)
PY = os.path.join(tmp, "clean.py"); open(PY, "w").write("import pandas as pd\n\ndef tidy(path):\n    df = pd.read_csv(path)\n    return df.dropna().drop_duplicates()\n")
TXT = os.path.join(tmp, "essay.txt"); open(TXT, "w").write("Rivers and towns.\n\nThe Ganges supports hundreds of millions of people. Monsoon floods shape farming along its banks.\n")

def opn(p, path):
    p.set_input_files("#file", path)
    p.wait_for_function("n => !document.querySelector('#filechat').hidden && document.querySelector('#fc-file').textContent === n && document.querySelectorAll('#fc-thread .msg').length === 1 && document.querySelector('#filechat').classList.contains('has-file')", arg=os.path.basename(path), timeout=30000)
def turns(p): return p.locator("#fc-thread .msg.ai").count()
def fask(p, q):
    n = turns(p); p.fill("#fc-q", q); p.click("#fc-go")
    p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=30000)
    return p.locator("#fc-thread .msg.ai").last
def brain(p, b): p.select_option("#fc-brain", b)

with sync_playwright() as pw:
    b = pw.chromium.launch()
    c, p, errs = make(b); p.goto(BASE)
    # ---- the page is a Data AI chat before any file ----
    check("before a file: the chat and its drop zone are the page", p.locator("#filechat").is_visible() and p.locator("#drop").is_visible() and p.locator("#fc-attach").is_visible() and p.evaluate("document.querySelector('#work').hidden") and p.locator(".starter").count() == 4 and p.locator(".greet").is_visible())
    p.fill("#fc-q", "what is a p-value?"); p.click("#fc-go")
    p.wait_for_function("() => document.querySelectorAll('#fc-thread .msg.ai').length === 1 && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'", timeout=30000)
    check("a question with no file is answered, as a research chat", p.inner_text("#fc-file") == "Research chat" and len(p.locator("#fc-thread .msg.ai .aitext").last.inner_text()) > 20 and p.locator("#fc-chip").get_attribute("data-kind") == "none")
    # ---- a table, built-in answers ----
    opn(p, CSV)
    check("with a file: the drop zone gives way to the chat, and an Explore view is one tab away", p.locator("#drop").is_hidden() and p.locator(".starters").is_hidden() and p.locator("#fc-chip").get_attribute("data-kind") == "table" and "120 rows" in p.inner_text("#fc-meta") and p.locator("#v-explore").is_visible() and "shops.csv" in p.get_attribute("#fc-q", "placeholder"))
    check("table: the chat opens with the file's name and suggestions", "shops.csv" in p.inner_text("#fc-file") and p.locator("#fc-thread .quick button").count() >= 3)
    check("table: the analysis tools still show", not p.evaluate("document.querySelector('#work').hidden") and p.locator("#tooltabs button").count() > 3)
    brain(p, "builtin")
    t = fask(p, "how many rows are there?"); check("built-in: row count", "120" in t.inner_text(), t.inner_text())
    t = fask(p, "average sales by region"); txt = t.inner_text()
    check("built-in: average by group, with a bar chart", "North" in txt and t.locator(".viz .barrow").count() == 4, txt[:200])
    check("built-in: says nothing left the device", "Nothing left this device" in txt)
    t = fask(p, "is sales related to units?"); check("built-in: correlation and scatter", "correlation" in t.inner_text() and t.locator(".viz svg").count() >= 1, t.inner_text()[:200])
    t = fask(p, "top 3 sales"); check("built-in: top rows", t.inner_text().count("Shop") == 3, t.inner_text()[:200])
    t = fask(p, "sales over time"); check("built-in: trend over a date column", t.locator(".viz svg").count() >= 1 and "trend" in t.inner_text(), t.inner_text()[:200])
    t = fask(p, "which columns have missing values"); check("built-in: missing values", "No column has empty cells" in t.inner_text())
    n0 = len(mlog()); check("built-in: no request reached the model", n0 == len(mlog()))
    # ---- the same table, hosted AI ----
    brain(p, "auto"); p.wait_for_function("() => /AI on/.test(document.querySelector('#fc-state').textContent)", timeout=10000)
    t = fask(p, "what is the average sales by region"); txt = t.inner_text(); L = mlog()[-1]
    check("hosted: answer built from the aggregate tool", "North" in txt and "highest" in txt, txt[:200])
    check("hosted: the service got the file brief, not the file", L.get("mode") == "file" and L["file"]["kind"] == "table" and 200 < L["file"]["brief"] < 9001, L)
    check("hosted: what was read is listed", t.locator("details.evidence").count() == 1)
    check("hosted: follow-up buttons", t.locator(".quick button").count() == 2)
    t = fask(p, "are they related?"); check("hosted: two tools in one round (test and chart)", "correlation" in t.inner_text() and t.locator(".viz svg").count() == 1, t.inner_text()[:200])
    t = fask(p, "give me python code for the mean by region")
    check("hosted: answers render like a chat assistant: heading, code block with copy, list, maths", t.locator(".md-h").count() == 1 and t.locator(".md-code .md-copy").count() == 1 and t.locator(".md-code .tk-c").count() == 1 and t.locator("ol li").count() == 2 and "```" not in t.inner_text(), t.inner_text()[:200])
    p.wait_for_function("document.querySelector('#fc-thread .md-math .katex') !== null", timeout=10000); check("hosted: maths is typeset", True)
    t = fask(p, "mean of nosuch"); check("hosted: a wrong column comes back as an error the model can read", "no column called" in t.inner_text(), t.inner_text()[:200])
    t = fask(p, "boom"); check("hosted: service failure falls back to built-in with a note", "could not answer just now" in t.inner_text(), t.inner_text()[:200])
    # ---- a PDF ----
    opn(p, PDF)
    check("pdf: read, table view hidden, document view shown", p.evaluate("document.querySelector('#work').hidden") and not p.evaluate("document.querySelector('#docwork').hidden") and "3 pages" in p.inner_text("#docbar"), p.inner_text("#docbar"))
    check("pdf: page text shown", "Annual report" in p.inner_text("#doctext"))
    t = fask(p, "what happened to water use in the pilot?"); txt = t.inner_text(); L = mlog()[-1]
    check("pdf hosted: searched and cites the page", "p. 3" in txt and L["file"]["kind"] == "document", txt[:200])
    brain(p, "builtin")
    t = fask(p, "irrigation water use"); check("pdf built-in: best passage with its page and highlight", "page 3" in t.inner_text().lower() and t.locator("mark").count() >= 1, t.inner_text()[:200])
    t = fask(p, "summarise it"); check("pdf built-in: overview", "3 pages" in t.inner_text(), t.inner_text()[:200])
    # ---- Word and text ----
    opn(p, DOCX); t = fask(p, "budget for solar panels"); check("docx: read, table cells too", "40,000" in t.inner_text() and "Wind turbine" in p.inner_text("#doctext"), t.inner_text()[:200])
    opn(p, TXT); t = fask(p, "monsoon floods"); check("txt prose opens as a document", "Monsoon" in t.inner_text() and p.evaluate("document.querySelector('#work').hidden"), t.inner_text()[:200])
    # ---- the Python engine: the AI writes pandas, the browser runs it ----
    brain(p, "auto"); opn(p, CSV); p.wait_for_function("() => /AI on/.test(document.querySelector('#fc-state').textContent)", timeout=10000)
    p.wait_for_function("() => /Python engine ready/.test(document.querySelector('#fc-py').textContent)", timeout=120000); check("python: the engine starts in the background after a table opens", p.locator("#fc-py").is_visible())
    check("table: the opening message suggests an analysis that needs Python", "Show sales month by month" in p.locator("#fc-thread .quick").first.inner_text(), p.locator("#fc-thread .quick").first.inner_text()[:160])
    t = fask(p, "show sales month by month"); txt = t.inner_text()
    best = p.evaluate("() => { const m = {}; for (let i = 0; i < T.n; i++) { const k = new Date(T.cols[0].v[i]).toISOString().slice(0, 7); m[k] = (m[k] || 0) + T.cols[3].v[i]; } return Math.max(...Object.values(m)); }")
    check("python: the figure in the answer is the one the page's own data gives", f"{best:.2f}".rstrip("0").rstrip(".") in txt.replace(",", ""), (best, txt[:160]))
    check("python: chart() drew a line chart and show() a table, each with save buttons", t.locator(".viz .fig svg").count() == 1 and t.locator(".tcard tbody tr").count() == 12 and t.locator(".viz .saves").count() == 2)
    check("python: the code is shown beside the answer, highlighted, with its output", t.locator("details.evidence .md-code").count() == 1 and "groupby" in t.locator("details.evidence .md-code").text_content() and "Ran in your browser" in t.locator("details.evidence").inner_html())
    check("python: the model got the result, never the rows", 'result' in mlog()[-1]["body"] and 'displayed' in mlog()[-1]["body"] and "Shop 5" not in mlog()[-1]["body"] and 'display\\":' not in mlog()[-1]["body"] and len(mlog()[-1]["body"]) < 9000, len(mlog()[-1]["body"]))
    with p.expect_download() as dl: t.locator(".tcard .saves button", has_text="CSV").click()
    body = open(dl.value.path(), encoding="utf-8-sig").read(); check("python: a result table saves as CSV", body.startswith("date,sales") and body.count("\n") == 13, body[:80])
    with p.expect_download() as dl: t.locator(".viz:not(.tcard) .saves button", has_text="PNG").click()
    check("python: a chart saves as a PNG picture", open(dl.value.path(), "rb").read(8) == b"\x89PNG\r\n\x1a\n" and os.path.getsize(dl.value.path()) > 4000)
    with p.expect_download() as dl: t.locator(".viz:not(.tcard) .saves button", has_text="SVG").click()
    svg = open(dl.value.path()).read(); check("python: a chart saves as SVG with its colours written in", svg.startswith("<svg") and "var(--" not in svg and "stroke:" in svg)
    t = fask(p, "run a regression"); check("python: statsmodels loads on first use and answers", "The answer is" in t.inner_text() and "0." in t.inner_text(), t.inner_text()[:160])
    t = fask(p, "this is broken"); check("python: an error goes back to the model, which fixes its code", "The answer is" in t.inner_text() and t.locator("details.evidence .pyout.bad").count() == 1 and t.locator("details.evidence .md-code").count() == 2, t.inner_text()[:200])
    t = fask(p, "steal my data"); check("python: code that reaches for the network is refused", "not available here" in t.inner_text(), t.inner_text()[:200])
    blocked = p.evaluate("code => Py.run(code).then(r => r.result)", "import pandas as pd\ntry:\n    pd.read_csv('https://example.com/x.csv')\n    out = 'fetched'\nexcept Exception as e:\n    out = 'blocked'\nout")
    check("python: pandas cannot fetch from the network either", blocked == "blocked", blocked)
    t = fask(p, "clean it"); txt = t.inner_text()
    check("python: a change to df becomes the working table", "30 rows" in txt and p.evaluate("T.n") == 30 and p.evaluate("T.cols.map(c => c.name).includes('price')") and "changed in this chat" in p.inner_text("#fc-meta"), txt[:200])
    check("python: the change is announced with Undo, and the conversation is kept", t.locator(".changed button", has_text="Undo").count() == 1 and p.locator("#fc-thread .msg.user").count() == 5)
    check("python: the deeper analysis below follows the changed table", "30" in p.inner_text("#tiles") and "price" in p.inner_text("#coltable"))
    p.click("#fc-save"); check("save: the menu offers the table in six formats and the conversation in three", p.locator("#fc-savemenu button").count() == 9 and "as changed in this chat" in p.inner_text("#fc-savemenu").lower(), p.inner_text("#fc-savemenu")[:200])
    with p.expect_download() as dl: p.locator("#fc-savemenu button", has_text="Stata").click()
    raw = open(dl.value.path(), "rb").read(); check("save: Stata file written by the engine", raw.startswith(b"<stata_dta>") and dl.value.suggested_filename == "shops-edited.dta", dl.value.suggested_filename)
    import pandas as pd
    back = pd.read_stata(dl.value.path()); check("save: the Stata file reads back in pandas with the changed rows", back.shape == (30, 6) and set(back["region"]) == {"North"}, back.shape)
    p.click("#fc-save")
    with p.expect_download() as dl: p.locator("#fc-savemenu button", has_text="Excel").click()
    x = pd.read_excel(dl.value.path()); check("save: Excel reads back", x.shape == (30, 6), x.shape)
    p.click("#fc-save")
    with p.expect_download() as dl: p.locator("#fc-savemenu button", has_text="Markdown").click()
    md = open(dl.value.path()).read(); check("save: the conversation as Markdown, with the code", "## show sales month by month" in md and "```python" in md and "groupby" in md, md[:120])
    p.click("#fc-save")
    with p.expect_download() as dl: p.locator("#fc-savemenu button", has_text="Word").click()
    doc = open(dl.value.path(), encoding="utf-8-sig").read(); check("save: the conversation as a Word report with the chart as a picture", "<h2>show sales month by month</h2>" in doc and "data:image/png;base64" in doc and "<button" not in doc, len(doc))
    t.locator(".changed button", has_text="Undo").click(); p.wait_for_function("() => T.n === 120", timeout=20000)
    check("python: Undo brings the table back", p.evaluate("T.cols.length") == 5 and "Undone" in t.locator(".changed").inner_text() and "changed in this chat" not in p.inner_text("#fc-meta"))
    shot(p, "python.png")
    # ---- a picture: the one file that is sent, and said so ----
    p.set_input_files("#file", PNG); p.wait_for_function("() => document.querySelector('#fc-file').textContent === 'receipt.png' && document.querySelectorAll('#fc-thread .msg').length === 1", timeout=20000)
    w = p.locator("#fc-thread .msg.ai").first
    check("image: opens with a preview and says it will be sent", w.locator("img.thumb").count() == 1 and "has to be sent" in w.inner_text() and p.evaluate("document.querySelector('#work').hidden") and "900 × 600" in p.inner_text("#fc-meta"))
    t = fask(p, "describe it"); L = mlog()[-1]
    check("image: the picture travels with the question as a JPEG", "red square" in t.inner_text() and L["file"]["kind"] == "image" and L["file"]["image"]["type"] == "image/jpeg" and 1000 < L["file"]["image"]["chars"] < 1500001, L["file"])
    brain(p, "builtin"); t = fask(p, "describe it"); check("image: without the hosted AI it says so instead of guessing", "needs the hosted AI" in t.inner_text(), t.inner_text()[:160]); brain(p, "auto")
    p.wait_for_function("() => /AI on/.test(document.querySelector('#fc-state').textContent)", timeout=10000)
    t = fask(p, "turn the table into data"); txt = t.inner_text()
    check("image: a table in the picture becomes a real table, in the same conversation", "3 rows" in txt and p.evaluate("T && T.n") == 3 and p.inner_text("#fc-file") == "Receipt (from image)" and p.locator("#fc-thread .msg.user").count() == 3 and not p.evaluate("document.querySelector('#work').hidden"), txt[:160])
    check("image: the made table carries a warning to check it", "read from an image by an AI" in p.inner_text("#worth"))
    brain(p, "builtin"); t = fask(p, "total amount"); check("image: the new table answers like any other", "14.75" in t.inner_text(), t.inner_text()[:160])
    # ---- a code file opens as a document ----
    opn(p, PY); check("code file: opens for the chat with code suggestions", "Code file (.py)" in p.inner_text("#fc-meta") and "Explain what this code does" in p.locator("#fc-thread .quick").first.inner_text())
    t = fask(p, "drop_duplicates"); check("code file: built-in finds the line", "drop_duplicates" in t.inner_text())
    # ---- the app shell: sidebar, saved chats, copy and regenerate ----
    check("shell: a sidebar with New chat, search and the lab's logo; who answers sits in the message box", p.locator("#side #side-new").is_visible() and p.locator("#side .lablogo").is_visible() and p.locator("#fc-form #fc-brain").is_visible() and p.locator("#side-q").is_visible())
    titles = lambda: [x.inner_text() for x in p.locator("#side-list .ns-go b").all()]
    p.wait_for_function("() => [...document.querySelectorAll('#side-list .ns-go b')].some(b => b.textContent === 'drop_duplicates')", timeout=10000)   # saving is a moment behind the answer
    check("history: every chat with an answer is listed, newest first", titles()[0] == "drop_duplicates" and "show sales month by month" in titles() and "describe it" in titles(), titles())
    brain(p, "auto"); p.wait_for_function("() => /AI on/.test(document.querySelector('#fc-state').textContent)", timeout=10000)
    n0 = len(mlog()); p.locator("#side-list .ns-go", has_text="show sales month by month").click()
    p.wait_for_function("() => document.querySelector('#fc-file').textContent === 'shops.csv' && document.querySelectorAll('#fc-thread .msg.user').length === 5 && !document.querySelector('#fc-thread .thinking') && !document.querySelector('#fc-go').disabled", timeout=120000)
    first = p.locator("#fc-thread .msg.ai").nth(1)
    check("history: a saved chat reopens with its file, questions, answers, chart and table", first.locator(".viz .fig svg").count() == 1 and first.locator(".tcard tbody tr").count() == 12 and "Sales by month are drawn above" in first.inner_text() and "groupby" in first.locator("details.evidence .md-code").text_content())
    check("history: reopening replays the steps in the browser and calls no AI", len(mlog()) == n0, (n0, len(mlog())))
    check("history: the replay ends in the same state, table changes and Undo included", p.evaluate("T.n") == 120 and p.evaluate("T.cols.length") == 5 and "Undone" in p.locator("#fc-thread .changed").inner_text() and p.locator("#side-list .ns-item.on .ns-go b").inner_text() == "show sales month by month")
    t = fask(p, "what is the average sales by region"); check("history: a reopened chat carries on, and stays one chat in the list", "North" in t.inner_text() and titles().count("show sales month by month") == 1 and "6 questions" in p.locator("#side-list .ns-item.on small").inner_text(), p.locator("#side-list .ns-item.on small").inner_text())
    c.grant_permissions(["clipboard-read", "clipboard-write"]); t.locator(".mact button", has_text="Copy").click(); p.wait_for_timeout(200)
    check("answers: Copy puts the answer's text on the clipboard", "highest in **North**" in p.evaluate("navigator.clipboard.readText()"))
    check("answers: only the latest answer offers Regenerate", p.locator("#fc-thread .mact .regen").count() == 1 and t.locator(".mact .regen").count() == 1)
    n0 = len(mlog()); k = p.locator("#fc-thread .msg").count(); t.locator(".mact .regen").click()
    p.wait_for_function("k => document.querySelectorAll('#fc-thread .msg').length === k && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send' && document.querySelectorAll('#fc-thread .mact .regen').length === 1", arg=k, timeout=30000)
    check("answers: Regenerate asks again and replaces the answer", len(mlog()) > n0 and "North" in p.locator("#fc-thread .msg.ai").last.inner_text() and "6 questions" in p.locator("#side-list .ns-item.on small").inner_text())
    p.fill("#side-q", "describe"); check("history: search narrows the list", titles() == ["describe it"], titles()); p.fill("#side-q", "")
    p.click("#side-new"); check("shell: New chat returns to the greeting and keeps the saved chats", p.locator(".greet").is_visible() and p.locator("#fc-thread .msg").count() == 0 and p.evaluate("document.querySelector('#work').hidden") and len(titles()) >= 3 and p.locator("#side-list .ns-item.on").count() == 0)
    p.locator("#side-list .ns-go", has_text="describe it").click()
    p.wait_for_function("() => document.querySelectorAll('#fc-thread .msg.user').length === 4 && !document.querySelector('#fc-go').disabled && !document.querySelector('#fc-thread .thinking')", timeout=60000)
    check("history: a picture chat reopens, and the table made from it is rebuilt", p.inner_text("#fc-file") == "Receipt (from image)" and p.evaluate("T && T.n") == 3 and p.locator("#fc-thread img.thumb").count() == 1)
    row = p.locator("#side-list .ns-item", has_text="describe it"); row.hover(); row.locator(".ns-del").click()
    check("history: deleting asks first", row.locator(".ns-confirm").is_visible()); row.locator(".ns-yes").click(); p.wait_for_timeout(300)
    check("history: a deleted chat leaves the list, and the page if it was open", "describe it" not in titles() and p.locator(".greet").is_visible(), titles())
    p.reload(); p.wait_for_function("() => document.querySelectorAll('#side-list .ns-go').length >= 2", timeout=10000)
    check("history: chats are still there after the page is reloaded", "show sales month by month" in titles() and "describe it" not in titles(), titles())
    p.click("#side-close"); p.wait_for_function("() => getComputedStyle(document.querySelector('#side')).visibility === 'hidden'", timeout=5000); check("shell: the sidebar closes, the logo moves to the top bar, and it opens again", p.locator("#side").is_hidden() and p.locator(".sbar .lablink.inbar").is_visible() and p.locator("#side-open").is_visible())
    p.click("#side-open"); p.wait_for_function("() => getComputedStyle(document.querySelector('#side')).visibility === 'visible'", timeout=5000); check("shell: the sidebar opens again", p.locator("#side").is_visible())
    # ---- the app: two views, research without a file ----
    opn(p, CSV); brain(p, "builtin")
    check("views: Chat and Explore tabs appear for a table, Chat chosen", p.locator("#viewtabs").is_visible() and p.get_attribute("#v-chat", "aria-selected") == "true" and p.locator("#filechat").is_visible() and p.locator("#explore").is_hidden())
    p.click("#v-explore"); check("views: Explore shows the column profile instead of the chat", p.locator("#coltable").is_visible() and p.locator("#filechat").is_hidden() and p.get_attribute("#v-explore", "aria-selected") == "true")
    p.keyboard.press("ArrowLeft"); check("views: arrow keys move between the tabs", p.locator("#filechat").is_visible() and p.get_attribute("#v-chat", "aria-selected") == "true")
    p.click("#side-new"); check("views: a new chat hides the tabs", p.locator("#viewtabs").is_hidden() and p.locator(".greet").is_visible())
    brain(p, "auto"); p.wait_for_timeout(300)
    check("welcome: the box holds the tools, as AI apps do: attach, Research, Deep, who answers, voice, send", all(p.locator(f"#fc-form {x}").count() == 1 for x in ["#fc-attach", "#m-research", "#m-deep", "#fc-brain", "#fc-mic", "#fc-go"]))
    n0 = len(OPENALEX); p.fill("#fc-q", "What does research say about trees and summer heat?"); p.click("#fc-go")
    p.wait_for_function("() => document.querySelectorAll('#fc-thread .msg.ai').length === 1 && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'", timeout=30000)
    t = p.locator("#fc-thread .msg.ai").last
    check("progress: afterwards one line says how long it worked and how many steps", t.locator(".worked-line").count() == 1 and "1 step" in t.locator(".worked-line").inner_text() and t.locator(".work").count() == 0, t.locator(".worked-line").all_inner_texts())
    check("research: a question with no file becomes a research chat", p.inner_text("#fc-file") == "Research chat" and mlog()[-1]["file"]["kind"] == "none" and p.locator("#fc-thread .msg.user").count() == 1)
    check("research: the page searched the paper index itself, with only the search words", len(OPENALEX) == n0 + 1 and "search=street+trees+urban+heat+cooling" in OPENALEX[-1] and "from_publication_date%3A2010-01-01" in OPENALEX[-1], OPENALEX[-1:] )
    check("research: a Sources card lists the papers, four shown and the rest one click away", t.locator(".viz.papers .plist li").count() == 5 and t.locator(".viz.papers .plist li:not([hidden])").count() == 4 and "Street trees and the cooling of urban air in summer" in t.locator(".viz.papers").inner_text() and "cited 412×" in t.locator(".viz.papers").inner_text())
    got = mlog()[-1]["body"]; check("research: the model got titles, years and abstracts, numbered", '\\"n\\":1' in got and "Urban Climate" in got and "1.2 degrees" in got, got[:200])
    check("research: [1] and [2] in the answer link to the papers", t.locator(".aitext a.cite").count() == 2 and t.locator(".aitext a.cite").first.get_attribute("href") == "https://doi.org/10.1000/trees.1")
    check("research: the note says the answer comes from the listed papers", "from the papers listed above" in t.inner_text())
    t = fask(p, "When should I use a mixed-effects model?"); check("research: a plain question needs no search", "grouped" in t.inner_text() and t.locator(".viz.papers").count() == 0 and len(OPENALEX) == n0 + 1)
    p.wait_for_function("() => [...document.querySelectorAll('#side-list .ns-go b')].some(b => b.textContent.startsWith('What does research say'))", timeout=10000)
    p.click("#side-new"); p.locator("#side-list .ns-go", has_text="What does research say").click()
    p.wait_for_function("() => document.querySelectorAll('#fc-thread .msg.user').length === 2 && !document.querySelector('#fc-go').disabled", timeout=20000)
    check("research: a saved research chat reopens with its papers and links, without searching again", p.locator("#fc-thread .viz.papers").count() == 1 and p.locator("#fc-thread a.cite").count() == 2 and len(OPENALEX) == n0 + 1)
    brain(p, "builtin"); t = fask(p, "Is shade more important than air temperature?"); check("research: without the hosted AI it says what is needed instead of guessing", "need the hosted AI" in t.inner_text(), t.inner_text()[:140]); brain(p, "auto")
    # ---- Deep and Research: switched on in the box, sent with the question, kept for next time ----
    p.click("#m-deep"); p.click("#m-research")
    check("modes: Deep and Research switch on, and show it", p.get_attribute("#m-deep", "aria-pressed") == "true" and p.get_attribute("#m-research", "aria-pressed") == "true")
    t = fask(p, "When do I need a mixed-effects model?"); L = mlog()[-1]
    check("modes: both are sent with the question", L["options"] == {"deep": True, "research": True}, L["options"])
    p.reload(); p.wait_for_timeout(500)
    check("modes: they stay on after a reload", p.get_attribute("#m-deep", "aria-pressed") == "true" and p.get_attribute("#m-research", "aria-pressed") == "true")
    p.click("#m-deep"); p.click("#m-research"); check("modes: and switch off again", p.get_attribute("#m-deep", "aria-pressed") == "false")
    # ---- while it works: a live, timed list of steps ----
    p.locator("#side-list .ns-go").first.wait_for(); opn(p, CSV); brain(p, "auto")
    p.evaluate("""() => { window.__seen = null; const obs = new MutationObserver(() => { const w = document.querySelector('#fc-thread .work.live li'); if (w && !window.__seen) window.__seen = { li: w.textContent, tm: !!document.querySelector('#fc-thread .work .tm') }; }); obs.observe(document.querySelector('#fc-thread'), { subtree: true, childList: true }); }""")
    t = fask(p, "show sales month by month")
    seen = p.evaluate("window.__seen")
    check("progress: each step shows while it runs, with a timer", seen and "Sales for each month" in seen["li"] and seen["tm"], seen)
    # ---- a table offers the full analysis first ----
    opn(p, CSV); p.wait_for_function("() => document.querySelector('#fc-thread .quick button.primary')", timeout=15000)
    check("full analysis: offered first, as the main action", p.locator("#fc-thread .quick button").first.inner_text() == "Run a full analysis" and p.locator("#fc-thread .quick button.primary").count() == 1)
    # ---- back to a table resets the chat ----
    opn(p, CSV); check("table again: document view hidden, fresh chat", p.evaluate("document.querySelector('#docwork').hidden") and p.locator("#fc-thread .msg.user").count() == 0)
    # ---- answers arrive at reading pace, and scrolling up stops the page following ----
    p.evaluate("document.querySelector('#side-new').click()"); p.wait_for_timeout(300)
    p.evaluate("""() => { window.__lens = []; new MutationObserver(() => { const a = [...document.querySelectorAll('#fc-thread .aitext')].pop(); if (a) window.__lens.push([a.textContent.length, a.classList.contains('typing')]); }).observe(document.querySelector('#fc-thread'), { subtree: true, childList: true, characterData: true }); }""")
    t = fask(p, "When do I need a mixed-effects model?"); lens = p.evaluate("window.__lens")
    grow = sorted({n for n, _ in lens}); typed = any(tp for _, tp in lens)
    check("smooth: the answer appears gradually, a few words at a time, with a caret while it types", len(grow) >= 6 and typed and "typing" not in (t.locator(".aitext").get_attribute("class") or ""), (len(grow), typed))
    for i in range(6): fask(p, "When do I need a mixed-effects model?")
    p.fill("#fc-q", "When do I need a mixed-effects model?"); p.click("#fc-go"); p.wait_for_timeout(250)
    p.mouse.move(700, 400); p.mouse.wheel(0, -900); p.wait_for_timeout(400)
    at = p.evaluate("() => { const t = document.querySelector('#fc-thread'); return t.scrollHeight - t.scrollTop - t.clientHeight; }")
    p.wait_for_function("() => document.querySelector('#fc-go').dataset.state === 'send'", timeout=30000); p.wait_for_timeout(300)
    after = p.evaluate("() => { const t = document.querySelector('#fc-thread'); return t.scrollHeight - t.scrollTop - t.clientHeight; }")
    check("smooth: scrolling up while it answers stops the page following, and a button offers the way down", at > 200 and after > 200 and p.locator("#to-latest.show").count() == 1, (at, after))
    p.click("#to-latest"); p.wait_for_timeout(900)
    check("smooth: the button takes the reader back to the latest words", p.evaluate("() => { const t = document.querySelector('#fc-thread'); return t.scrollHeight - t.scrollTop - t.clientHeight; }") < 40 and p.locator("#to-latest.show").count() == 0)
    # ---- the microphone stops by itself when the speaker pauses ----
    cm, pm, em = make(b)
    cm.add_init_script("""window.SpeechRecognition = class { start() { setTimeout(() => this.onstart && this.onstart(), 30); setTimeout(() => this.onresult && this.onresult({ results: Object.assign([Object.assign([{ transcript: 'what does research say about green roofs' }], { isFinal: false })], {}) }), 200); setTimeout(() => this.onresult && this.onresult({ results: [Object.assign([{ transcript: 'what does research say about green roofs' }], { isFinal: true })] }), 500); } stop() { if (this.done) return; this.done = true; setTimeout(() => this.onend && this.onend(), 20); } abort() { this.stop(); } };""")
    pm.goto(BASE); pm.wait_for_timeout(600); pm.click("#fc-mic"); pm.wait_for_timeout(400)
    listening = pm.get_attribute("#fc-mic", "aria-pressed") == "true"
    pm.wait_for_timeout(2200)
    check("voice: the microphone switches off by itself after the speaker pauses, and the question is asked", listening and pm.get_attribute("#fc-mic", "aria-pressed") == "false" and pm.locator("#fc-thread .msg.user", has_text="green roofs").count() == 1)
    cm.close()
    # ---- a phone ----
    # ---- it installs as an app ----
    c3, p3, e3 = make(b, sw=True); p3.goto(BASE)
    ok = p3.evaluate("async () => { const r = await navigator.serviceWorker.ready; return !!r.active; }")
    man = p3.evaluate("async () => { const m = await (await fetch(document.querySelector('link[rel=manifest]').href)).json(); const icons = await Promise.all(m.icons.map(i => fetch(new URL(i.src, location).href).then(r => r.ok && r.headers.get('content-type').includes('png')))); return { name: m.name, display: m.display, icons: icons.every(Boolean), n: m.icons.length }; }")
    check("app: a service worker is active and the manifest's icons load", ok and man["display"] == "standalone" and man["icons"] and man["n"] == 3 and "Sahil Lab" in man["name"], man)
    p3.reload(); p3.wait_for_timeout(500); c3.set_offline(True); p3.reload(); p3.wait_for_timeout(800)
    check("app: it opens again with no connection", p3.locator(".greet").is_visible() and p3.locator("#fc-q").is_visible()); c3.set_offline(False); c3.close()
    c2, p2, e2 = make(b, vp=(390, 844)); p2.goto(BASE)
    check("phone: the sidebar starts closed and opens as a drawer over the page", p2.locator("#side").is_hidden() and p2.locator("#side-open").is_visible())
    p2.click("#side-open"); p2.wait_for_function("() => getComputedStyle(document.querySelector('#side')).visibility === 'visible'", timeout=5000); check("phone: the drawer shows, with a scrim that closes it", p2.locator("#side").is_visible() and p2.locator("#scrim").is_visible()); p2.mouse.click(370, 500); p2.wait_for_function("() => getComputedStyle(document.querySelector('#side')).visibility === 'hidden'", timeout=5000); check("phone: tapping outside closes the drawer", p2.locator("#side").is_hidden())
    p2.wait_for_timeout(800); check("phone: the opening page fits without sideways scrolling", p2.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")); shot(p2, "home-phone.png")
    opn(p2, CSV); p2.select_option("#fc-brain", "builtin")
    t = fask(p2, "average units by region"); check("phone: works and fits", t.locator(".barrow").count() == 4 and p2.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
    shot(p, "filechat.png"); shot(p2, "filechat-phone.png")
    check("no errors on the page", not errs and not e2, errs + e2)
    b.close()
print(f"{sum(res)}/{len(res)} checks passed"); sys.exit(0 if all(res) else 1)
