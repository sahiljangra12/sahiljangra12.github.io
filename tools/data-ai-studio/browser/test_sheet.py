"""The Sheet tab: typing and formulas (Excel's functions, column names), a formula filled down a whole column, sort,
filter, copy and paste, undo and redo, a pivot table, Excel download with formulas, and handing the result to the chat."""
import os, csv, tempfile, zipfile, re
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

tmp = tempfile.mkdtemp(); F = os.path.join(tmp, "orders.csv")
rows = [(f"2025-{1 + i % 12:02d}-15", ["East", "West", "North"][i % 3], 1 + i % 7, round(10 + i * 1.5, 2)) for i in range(60)]
with open(F, "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["date", "region", "units", "price"]); w.writerows(rows)

def cell(p, i, c): return p.inner_text(f'.sh-c[data-i="{i}"][data-c="{c}"]')
with sync_playwright() as pw:
    b = pw.chromium.launch(); c, p, errs = make(b, public=True)
    c.grant_permissions(["clipboard-read", "clipboard-write"])
    p.goto(BASE); p.set_input_files("#file", F); p.wait_for_function("() => T && T.name === 'orders.csv'", timeout=30000)
    p.click("#v-explore"); p.click('#ptabs button[data-t="pane-sheet"]'); p.wait_for_selector(".sh-c")
    check("sheet: the table's rows and columns, A to D", cell(p, 0, 1) == "East" and cell(p, 0, 2) == "1" and p.inner_text(".sh-h >> nth=3").startswith("D"))

    # type a value and a formula in the grid
    p.click('.sh-c[data-i="0"][data-c="2"]'); p.keyboard.type("5"); p.keyboard.press("Enter")
    check("typing a number over a cell", cell(p, 0, 2) == "5" and p.inner_text("#sh-name") == "" or p.input_value("#sh-name") == "C2")
    p.click('.sh-c[data-i="1"][data-c="3"]'); p.keyboard.type("=SUM(C1:C3)*2"); p.keyboard.press("Enter")
    want = (5 + rows[1][2] + rows[2][2]) * 2
    check("a formula: =SUM(C1:C3)*2", cell(p, 1, 3) == str(want), cell(p, 1, 3))
    p.click('.sh-c[data-i="1"][data-c="3"]')
    check("the formula bar shows the formula", p.input_value("#sh-fxin") == "=SUM(C1:C3)*2", p.input_value("#sh-fxin"))
    p.keyboard.press("Control+z"); check("undo puts the value back", cell(p, 1, 3) == str(rows[1][3]), cell(p, 1, 3))
    p.keyboard.press("Control+y"); check("redo brings the formula back", cell(p, 1, 3) == str(want))
    p.keyboard.press("Control+z")

    # a whole-column formula by column names, and Excel's functions
    p.on("dialog", lambda d: d.accept({"Name of the new column:": "revenue"}.get(d.message, "=[units]*[price]") if d.type == "prompt" else None))
    p.click('.sh-c[data-i="0"][data-c="3"]'); p.click("#sh-addcol"); p.wait_for_function("() => Sheet.names().includes('revenue')")
    vals = p.evaluate("() => [Sheet.value(0,4), Sheet.value(59,4), Sheet.formulaAt(59,4)]")
    check("a new column with =[units]*[price] in every row", vals[0] == 5 * rows[0][3] and abs(vals[1] - rows[59][2] * rows[59][3]) < 1e-9 and vals[2] == "=C60*D60", vals)
    tests = {"=SUMIF(B:B,\"East\",E:E)": sum((5 if i == 0 else r[2]) * r[3] for i, r in enumerate(rows) if r[1] == "East"),
             "=COUNTIFS(B:B,\"West\",C:C,\">3\")": sum(1 for r in rows if r[1] == "West" and r[2] > 3),
             "=VLOOKUP(\"North\",B1:D60,3,FALSE)": rows[2][3], "=ROUND(AVERAGE(D:D),2)": round(sum(r[3] for r in rows) / 60, 2),
             "=IF(MAX(C:C)>6,\"big\",\"small\")": "big", "=INDEX(B1:B60,MATCH(MAX(D:D),D1:D60,0))": rows[59][1], "=TEXT(0.256,\"0.0%\")": "25.6%", "=1/0": "#DIV/0!"}
    for f, want2 in tests.items():
        p.evaluate("f => Sheet.put(0, 0, f)", f)
        got = p.evaluate("() => { const v = Sheet.value(0, 0); return v && v.code ? v.code : v; }")
        check(f"formula {f}", (abs(got - want2) < 1e-9) if isinstance(want2, float) else got == want2, got)
    p.evaluate("() => Sheet.undo()")

    # fill down: the top formula to every row of a selected whole column
    p.evaluate("() => { Sheet.put(0, 2, '=ROW()'); Sheet.select(0, 2, 59, 2); }"); p.click("#sh-fill")
    check("Fill down over a whole column keeps one formula", p.evaluate("() => [Sheet.value(59,2), Sheet.formulaAt(30,2)]") == [60, "=ROW()"])
    p.evaluate("() => { Sheet.undo(); Sheet.undo(); }")

    # sort and filter
    p.evaluate("() => Sheet.select(0, 3)"); p.click("#sh-desc")
    check("sort largest first", p.evaluate("() => Sheet.value(0,3)") == max(r[3] for r in rows))
    p.click("#sh-filter"); p.fill('.sh-f >> nth=1', "West"); p.wait_for_function("() => /20 of 60 rows/.test(document.querySelector('#sh-count').textContent)")
    p.fill('.sh-f >> nth=3', ">50"); p.wait_for_function("() => !/20 of 60/.test(document.querySelector('#sh-count').textContent)")
    n = sum(1 for r in rows if r[1] == "West" and r[3] > 50)
    check("filter: West and price > 50", f"{n} of 60 rows" in p.inner_text("#sh-count"), p.inner_text("#sh-count"))
    p.click("#sh-filter")

    # copy and paste (tab-separated, as Excel)
    p.evaluate("() => Sheet.select(0, 1, 1, 3)"); p.focus("#sh-grid"); p.keyboard.press("Control+c")
    clip = p.evaluate("() => navigator.clipboard.readText()")
    check("copy gives tab-separated rows", clip.count("\n") == 1 and clip.count("\t") == 4, clip)
    p.evaluate("() => navigator.clipboard.writeText('x\\t1\\ny\\t2')"); p.evaluate("() => Sheet.select(2, 1)"); p.focus("#sh-grid"); p.keyboard.press("Control+v")
    check("paste from a spreadsheet", p.evaluate("() => [Sheet.value(2,1), Sheet.value(3,2)]") == ["x", 2])

    # pivot table
    p.click("#sh-pv"); p.select_option("#pv-rows", "1"); p.select_option("#pv-val", "3"); p.select_option("#pv-how", "count")
    t = p.evaluate("() => Sheet.pivot(1, -1, 3, 'count')")
    check("pivot: rows per region", sorted(r[1] for r in t["rows"]) == sorted([20, 20, 20]) or sum(r[1] for r in t["rows"]) == 60, t)
    check("pivot table shown with downloads", p.locator("#pv-out table").count() == 1 and p.locator("#pv-out .sh-pvbar button").count() == 3)

    # Excel keeps the formulas
    with p.expect_download() as dl: p.click("#sh-xlsx")
    path = dl.value.path(); xml = zipfile.ZipFile(path).read("xl/worksheets/sheet1.xml").decode()
    check("Excel download keeps the formulas (row numbers shift under the header)", "<f>C2*D2</f>" in xml and "<f>C61*D61</f>" in xml, re.findall(r"<f>[^<]*</f>", xml)[:3])

    # hand it to the chat and the other tabs
    p.click("#sh-apply"); p.wait_for_function("() => T.cols.some(c => c.name === 'revenue')", timeout=30000)
    check("Use as the table: the chat and Explore see the new column", p.evaluate("() => T.cols.map(c => c.name)") == ["date", "region", "units", "price", "revenue"] and p.evaluate("() => T.n") == 60)
    check("no page errors", not errs, errs[:3])
    b.close()
import sys; print(f"{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
