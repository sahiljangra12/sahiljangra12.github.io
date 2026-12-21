"""SQL on the device (DuckDB in the browser): the Explore tab, an added file joined to the table, the read-only guard,
SQL typed into the chat, and that nothing leaves the site. Also the built-in reader's answer to trend wordings."""
import os, tempfile, csv
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res, shot

tmp = tempfile.mkdtemp()
SALES = os.path.join(tmp, "sales.csv")
with open(SALES, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["date", "region", "units", "revenue"])
    for i in range(120):
        w.writerow([f"2025-{1 + i % 12:02d}-{1 + i % 27:02d}", ["East", "West", "North"][i % 3], 1 + i % 7, round(10 + i * 1.5, 2)])
TARGETS = os.path.join(tmp, "targets.csv")
open(TARGETS, "w").write("region,target\nEast,2000\nWest,1500\nNorth,1800\n")
want_total = {r: 0.0 for r in ["East", "West", "North"]}
for i in range(120): want_total[["East", "West", "North"][i % 3]] += round(10 + i * 1.5, 2)

def opn(p, path):
    p.set_input_files("#file", path)
    p.wait_for_function("n => document.querySelector('#fc-file').textContent === n && document.querySelectorAll('#fc-thread .msg').length === 1", arg=os.path.basename(path), timeout=30000)
def fask(p, q):
    n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", q); p.click("#fc-go")
    p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=90000)
    return p.locator("#fc-thread .msg.ai").last
def run_sql(p, sql):
    p.fill("#sql-text", sql); p.click("#sql-run")
    p.wait_for_function("() => !document.querySelector('#sql-run').disabled", timeout=90000)

with sync_playwright() as pw:
    b = pw.chromium.launch()
    c, p, errs = make(b, public=True)
    outside = []
    p.on("request", lambda r: outside.append(r.url) if not r.url.startswith(BASE) and not r.url.startswith("data:") and not r.url.startswith("blob:") else None)
    p.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}")
    p.goto(BASE); opn(p, SALES)

    # ---- the trend wording the studio itself suggests ----
    a = fask(p, "How has revenue changed over date?")
    check("trend: 'changed over' draws a line and reports the trend", a.locator("svg, canvas").count() > 0 and "went from" in a.inner_text() and "trend is" in a.inner_text(), a.inner_text())
    a = fask(p, "Has revenue increased over time?")
    check("trend: 'increased' is a trend question too", "went from" in a.inner_text(), a.inner_text())
    check("follow-ups never repeat the question just asked", all(x.strip().lower() != "has revenue increased over time?" for x in a.locator(".chips button, .chip").all_inner_texts()))

    # ---- the SQL tab ----
    p.click("#v-explore"); p.click('#ptabs button[data-t="pane-sql"]')
    check("sql tab: shows the table as data, examples and an editor", p.locator("#pane-sql").is_visible() and "data" in p.inner_text("#sql-tables") and "120 rows" in p.inner_text("#sql-tables") and p.locator(".sql-ex").count() >= 3)
    run_sql(p, "SELECT region, round(sum(revenue), 2) AS total FROM data GROUP BY region ORDER BY region")
    rows = p.locator("#sql-out tbody tr").all_inner_texts()
    got = {r.split("\t")[0]: float(r.split("\t")[1].replace(",", "")) for r in rows}
    check("sql: a grouped total matches the file", got == {k: round(v, 2) for k, v in want_total.items()}, (got, want_total))
    run_sql(p, "SELECT typeof(date) AS t, typeof(units) AS u FROM data LIMIT 1")
    check("sql: dates are dates and whole numbers are integers", p.locator("#sql-out tbody td").all_inner_texts() == ["TIMESTAMP", "BIGINT"], p.locator("#sql-out tbody td").all_inner_texts())
    run_sql(p, "SELECT date_trunc('month', date) AS m, count(*) AS n FROM data GROUP BY 1 ORDER BY 1")
    check("sql: months group by date", p.locator("#sql-out tbody tr").count() == 12 and "2025-01-01" in p.inner_text("#sql-out tbody tr >> nth=0"))
    p.click(".sql-ex >> nth=0"); p.wait_for_function("() => !document.querySelector('#sql-run').disabled && document.querySelector('#sql-out table')", timeout=60000)
    check("sql: an example query runs (SUMMARIZE)", "column_name" in p.inner_text("#sql-out thead"))

    # ---- another file, joined ----
    p.set_input_files("#sql-tables input[type=file]", TARGETS)
    p.wait_for_function("() => /targets/.test(document.querySelector('#sql-tables').textContent)", timeout=30000)
    run_sql(p, "SELECT d.region, round(sum(d.revenue) / t.target * 100, 1) AS pct FROM data d JOIN targets t USING (region) GROUP BY d.region, t.target ORDER BY d.region")
    rows = p.locator("#sql-out tbody tr").all_inner_texts()
    tg = {"East": 2000, "West": 1500, "North": 1800}
    want = {k: round(want_total[k] / tg[k] * 100, 1) for k in tg}
    got = {r.split("\t")[0]: float(r.split("\t")[1].replace(",", "")) for r in rows}
    check("sql: an added CSV joins to the table", got == want, (got, want))

    # ---- read only ----
    for bad in ["DROP TABLE data", "SELECT 1; DROP TABLE data", "INSERT INTO data VALUES (1)", "COPY data TO 'x.csv'", "SELECT * FROM read_csv('https://example.com/x.csv')"]:
        run_sql(p, bad)
        check(f"sql: refused: {bad[:34]}", "bad" in (p.get_attribute("#sql-note", "class") or ""), p.inner_text("#sql-note"))
    run_sql(p, "SELECT count(*) AS n FROM data")
    check("sql: the table is unchanged after the refusals", p.inner_text("#sql-out tbody td") == "120")
    run_sql(p, "SELECT * FROM nowhere")
    check("sql: a mistake is explained, not thrown", "nowhere" in p.inner_text("#sql-note") and "bad" in p.get_attribute("#sql-note", "class"))
    run_sql(p, "SELECT * FROM data")
    p.click(".sql-act:has-text('Open as table')")
    p.wait_for_function("() => /SQL result/.test(document.querySelector('#fc-file').textContent)", timeout=30000)
    check("sql: a result opens as a new table", "120 rows" in p.inner_text("#fc-meta"), p.inner_text("#fc-meta"))
    shot(p, "sql-tab.png")

    # ---- SQL in the chat ----
    p.click("#v-chat"); opn(p, SALES)
    a = fask(p, "sql: SELECT region, count(*) AS n FROM data GROUP BY region ORDER BY n DESC")
    check("chat: sql: runs and shows a table", a.locator("table").count() == 1 and "3 rows" in a.inner_text() and "DuckDB" in a.inner_text(), a.inner_text())
    a = fask(p, "SELECT max(revenue) AS top FROM data")
    check("chat: a bare SELECT runs too", "188.5" in a.inner_text(), a.inner_text())
    a = fask(p, "What is the average revenue?")
    check("chat: plain questions still go to the reader", "DuckDB" not in a.inner_text() and a.locator("table").count() == 0)

    check("nothing left the site (DuckDB runs on this device)", not outside, outside[:5])
    check("no page errors", not errs, errs[:3])
    c.close(); b.close()
print(f"{sum(res)} of {len(res)} passed")
raise SystemExit(0 if all(res) else 1)
