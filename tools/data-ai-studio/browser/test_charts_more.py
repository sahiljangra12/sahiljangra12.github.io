"""New chart kinds: dashboard maps (country and US-state names or codes, matched to shapes, unmatched ones listed) and
Sankey flows (two columns, link widths from the data, click to filter), a chart saved as PDF from an answer, and the
console's ROC curve (lroc) and forest plot (coefplot)."""
import os, csv, tempfile, re
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res
tmp = tempfile.mkdtemp(); F = os.path.join(tmp, "trade.csv")
countries = ["India", "United States", "Brazil", "DEU", "fr", "Japan", "Atlantis"]; states = ["Maryland", "TX", "California"]
rows = []
for i in range(210):
    rows.append((countries[i % 7], states[i % 3], ["road", "rail", "sea"][i % 3], ["food", "steel"][i % 2], 10 + (i % 9) * 5, i % 2))
with open(F, "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["country", "state", "mode", "goods", "tons", "late"]); w.writerows(rows)
with sync_playwright() as pw:
    b = pw.chromium.launch(); c, p, errs = make(b, public=True)
    p.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}")   # on-device work only; the AI overview is tested in test_about
    outside = []; p.on("request", lambda r: outside.append(r.url) if not r.url.startswith(BASE) and not r.url.startswith(("data:", "blob:")) else None)
    p.goto(BASE); p.set_input_files("#file", F); p.wait_for_function("() => T && T.name === 'trade.csv'", timeout=30000)
    p.click("#v-explore"); p.click('#ptabs button[data-t="pane-dash"]'); p.wait_for_function("() => document.querySelectorAll('#db-grid .db-card svg').length >= 2", timeout=60000)
    check("a country column gets a map in the first draft", "map" in p.evaluate("() => Dash.cards().map(c => c.type)"))
    def build(ty, x, y=None, color=None, title=""):
        n = p.locator("#db-grid .db-card").count()
        p.click("#db-add"); p.select_option("#db-type", ty); p.select_option("#db-x", x)
        if y: p.select_option("#db-y", y); p.select_option("#db-agg", "sum")
        if color: p.select_option("#db-color", color)
        p.wait_for_function("() => document.querySelector('#db-preview svg') || document.querySelector('#db-preview .hint')", timeout=30000)
        p.fill("#db-title", title); p.click("#db-form button[type=submit]")
        p.wait_for_function("n => document.querySelectorAll('#db-grid .db-card').length === n + 1", arg=n, timeout=20000); p.wait_for_timeout(900)
        return p.locator("#db-grid > .db-card").last
    m = build("map", "country", "tons", title="Tons by country")
    m.screenshot(path=os.path.join(os.environ.get("SHOTS", tmp), "map-countries.png"))
    check("country map: drawn with a legend for the measure", m.locator("svg").count() >= 1 and "Total tons" in m.inner_text())
    note = m.inner_text()
    check("country map: names, ISO3 and ISO2 codes are placed; the unknown one is listed", "1 value could not be placed: Atlantis" in note, note[-200:])
    s = build("map", "state", "tons", title="Tons by state")
    check("US-state map: names and two-letter codes, no unplaced values", s.locator("svg").count() >= 1 and "could not be placed" not in s.inner_text())
    k = build("sankey", "mode", "tons", "goods", title="Flows from mode to goods")
    flows = k.locator("svg.db-sankey path.db-flow")
    check("sankey: one band per pair", flows.count() == 6, flows.count())
    titles = [flows.nth(i).locator("title").text_content() for i in range(flows.count())]
    want = sum(r[4] for r in rows if r[2] == "road" and r[3] == "food")
    check("sankey: band values come from the data", any(t.startswith("road → food: ") and t.split(": ")[1].startswith(f"{want:,}".split(".")[0]) for t in titles), titles[:3])
    k.screenshot(path=os.path.join(os.environ.get("SHOTS", tmp), "sankey.png"))
    flows.first.dispatch_event("click"); p.wait_for_function("() => Dash.filters().length === 2", timeout=10000)
    check("sankey: clicking a band filters both columns", len(p.evaluate("() => Dash.filters()")) == 2)
    p.click("#db-chips .db-chip"); p.click("#db-chips .db-chip")
    # chart as PDF from an answer
    p.click("#v-chat")
    n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", "Total tons by mode"); p.click("#fc-go")
    p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=60000); p.wait_for_timeout(1500)
    with p.expect_download(timeout=60000) as dl: p.locator("#fc-thread .saves button:text-is('PDF')").last.click()
    path = os.path.join(tmp, dl.value.suggested_filename); dl.value.save_as(path); head = open(path, "rb").read()
    import subprocess
    info = subprocess.run(["pdfinfo", path], capture_output=True, text=True).stdout
    check("chart PDF: a valid one-page PDF", head.startswith(b"%PDF-1.4") and re.search(r"Pages:\s+1\b", info) is not None, info[:200])
    # console: lroc and coefplot
    p.click("#v-explore"); p.click('#ptabs button[data-t="pane-code"]'); p.wait_for_selector("#cd-box")
    k0 = p.locator("#cd-log .cd-entry").count(); p.fill("#cd-box", "logit late tons i.mode\nlroc\ncoefplot"); p.click("#cd-run")
    p.wait_for_function("k => document.querySelectorAll('#cd-log .cd-entry').length > k && !document.querySelector('#cd-run').disabled", arg=k0, timeout=300000); p.wait_for_timeout(1500)
    e = p.locator("#cd-log .cd-entry").last; out = e.inner_text()
    check("lroc: area under the ROC curve, and the curve drawn", re.search(r"Area under ROC curve\s+=\s+0?\.\d{4}", out) is not None and e.locator("svg").count() >= 2, out[-300:])
    check("coefplot: a forest plot of the estimates", "estimates plotted with 95% confidence intervals" in out)
    check("nothing left the site", not outside, outside[:3])
    check("no errors on the page", not errs, errs[:3])
    b.close()
print(f"{sum(res)}/{len(res)} passed")
import sys; sys.exit(0 if all(res) else 1)
