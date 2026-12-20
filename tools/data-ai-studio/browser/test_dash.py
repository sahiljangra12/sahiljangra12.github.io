"""The Dashboard tab: a first draft made from the columns, charts drawn with Vega-Lite, cross-filtering (click a bar and
every other card follows; chips undo it), the chart builder, filter boxes, and PNG and standalone-HTML export."""
import os, csv, tempfile, re
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

tmp = tempfile.mkdtemp(); F = os.path.join(tmp, "orders.csv")
rows = [(f"2025-{1 + i % 12:02d}-{1 + i % 27:02d}", ["East", "West", "North"][i % 3], ["web", "shop"][i % 2], 1 + i % 7, round(10 + i * 1.5, 2)) for i in range(180)]
with open(F, "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["date", "region", "channel", "units", "revenue"]); w.writerows(rows)
tot = sum(r[4] for r in rows); east = sum(r[4] for r in rows if r[1] == "East")
num = lambda s: float(re.sub(r"[^\d.\-]", "", s))
with sync_playwright() as pw:
    b = pw.chromium.launch(); c, p, errs = make(b, public=True)
    p.goto(BASE); p.set_input_files("#file", F); p.wait_for_function("() => T && T.name === 'orders.csv'", timeout=30000)
    p.click("#v-explore"); p.click('#ptabs button[data-t="pane-dash"]')
    p.wait_for_function("() => document.querySelectorAll('#db-grid .db-card svg').length >= 4", timeout=60000)
    types = p.evaluate("() => Dash.cards().map(c => c.type)")
    check("a first dashboard is drafted from the columns", types.count("kpi") >= 2 and "bar" in types and ("line" in types or "area" in types) and "hist" in types, types)
    kpi = p.inner_text(".db-kpis .db-card >> nth=1 >> .db-kpi")
    check("the total on a number card is right", abs(num(kpi) - tot) < 1, (kpi, tot))

    # cross-filter: click East in the region bar chart
    card = p.evaluate("() => Dash.cards().find(c => (c.type === 'bar' || c.type === 'pie') && c.x === 'region').id")
    bar = p.locator(f'.db-card[data-id="{card}"] svg path[aria-label*="East"]').first
    if bar.count(): bar.click()
    else: p.evaluate("id => Dash.crossFilter(id, 'region', 'East')", card)
    p.wait_for_function("() => Dash.filters().length === 1", timeout=20000); p.wait_for_timeout(600)
    check("clicking a bar adds a filter chip", "region: East" in p.inner_text("#db-chips") and "60 of 180 rows" in p.inner_text("#db-count"), p.inner_text("#db-chips"))
    kpi = p.inner_text(".db-kpis .db-card >> nth=1 >> .db-kpi")
    check("every other card follows the filter", abs(num(kpi) - east) < 1, (kpi, east))
    p.click("#db-chips .db-chip"); p.wait_for_function("() => Dash.filters().length === 0"); p.wait_for_timeout(400)
    check("the chip removes the filter", abs(num(p.inner_text(".db-kpis .db-card >> nth=1 >> .db-kpi")) - tot) < 1)

    # a filter box
    p.select_option("#db-ffield", "channel"); p.select_option("#db-fval", "web"); p.wait_for_function("() => Dash.filters().length === 1")
    check("a filter box filters the whole dashboard", "90 of 180 rows" in p.inner_text("#db-count"), p.inner_text("#db-count"))
    p.click("#db-chips .db-chip")

    # the builder
    n = p.locator("#db-grid .db-card").count()
    p.click("#db-add"); p.select_option("#db-type", "pie"); p.select_option("#db-x", "channel"); p.select_option("#db-y", "units"); p.select_option("#db-agg", "sum")
    p.wait_for_function("() => document.querySelector('#db-preview svg')", timeout=20000)
    p.fill("#db-title", "Units by channel"); p.click("#db-form button[type=submit]")
    p.wait_for_function("n => document.querySelectorAll('#db-grid .db-card').length === n + 1", arg=n, timeout=20000)
    check("the builder pins a new chart with its title", "Units by channel" in p.inner_text("#db-grid"))
    p.click("#db-grid > .db-card:last-child button[title='Remove']")
    check("a card can be removed", p.locator("#db-grid .db-card").count() == n)

    # leaving
    with p.expect_download() as dl: p.click("#db-html")
    html = open(dl.value.path()).read()
    check("HTML export: a standalone page with the charts' data", "vegaEmbed" in html and '"region"' in html and "orders.csv" in html and html.count('class="card') >= 5, len(html))
    with p.expect_download() as dl: p.click("#db-png")
    check("PNG export", os.path.getsize(dl.value.path()) > 20000, os.path.getsize(dl.value.path()))

    # the DuckDB road (off unless asked for): its numbers must be the same as the page's own
    same = p.evaluate("""async () => {
      const norm = D => JSON.stringify({ n: D.n, kpi: D.kpi == null ? null : +D.kpi.toFixed(6), all: D.all == null ? null : +D.all.toFixed(6), hist: D.hist ? D.hist.length : null,
        groups: D.groups ? D.groups.map(g => [String(g.x), g.s, +g.value.toFixed(6)]).sort((a, b) => (a[0] + a[1] < b[0] + b[1] ? -1 : 1)) : null, unit: D.unit || null });
      const out = [];
      for (const pass of [0, 1]) {
        if (pass) Dash.crossFilter(Dash.cards().find(c => (c.type === 'bar' || c.type === 'pie') && c.x === 'region').id, 'region', 'West');
        for (const c of Dash.cards()) { if (c.type === 'scatter') continue; window.STUDIO_DASH_SQL = 0; const a = norm(await Dash.data(c)); window.STUDIO_DASH_SQL = 1; const b = norm(await Dash.data(c)); if (a !== b) out.push([c.type, c.x, c.agg, a.slice(0, 200), b.slice(0, 200)]); }
      }
      window.STUDIO_DASH_SQL = 1; const sc = await Dash.data(Dash.cards().find(c => c.type === 'scatter')); window.STUDIO_DASH_SQL = undefined;
      Dash.crossFilter(Dash.cards().find(c => (c.type === 'bar' || c.type === 'pie') && c.x === 'region').id, 'region', 'West');
      return { diff: out, scatter: sc.scatter.length, fastUsed: sc.fast === true };
    }""")
    check("DuckDB gives the same dashboard numbers as the page, with and without a filter", same["diff"] == [] and same["fastUsed"] and same["scatter"] > 0, same)

    # kept in this browser for this table
    p.reload(); p.set_input_files("#file", F); p.wait_for_function("() => T && T.name === 'orders.csv'", timeout=30000)
    p.click("#v-explore"); p.click('#ptabs button[data-t="pane-dash"]'); p.wait_for_function("() => Dash.cards().length > 0")
    got = p.evaluate("() => Dash.cards().map(c => c.type)"); check("the dashboard is remembered for this table", got == types, (got, p.evaluate("() => Object.keys(localStorage).filter(k => k.startsWith('studio-dash'))")))
    # ---- chart options: date grouping, top N, side-by-side series, colour, value labels
    cols = p.evaluate("() => T.cols.map(c => [c.name, c.kind])"); D = next(n for n, k in cols if k == "date"); N = [n for n, k in cols if k == "num"][-1]; C = [n for n, k in cols if k == "cat"]
    q = p.evaluate("async ([D, N]) => (await Dash.data({ type: 'bar', x: D, y: N, agg: 'sum', unit: 'quarter' })).groups.length", [D, N])
    m = p.evaluate("async ([D, N]) => (await Dash.data({ type: 'bar', x: D, y: N, agg: 'sum', unit: 'month' })).groups.length", [D, N])
    check("dates can be grouped by quarter or month", q == 4 and m == 12, (q, m))
    top = p.evaluate("async ([C, N]) => (await Dash.data({ type: 'bar', x: C, y: N, agg: 'sum', top: 2 })).groups.map(g => g.x)", [C[0], N])
    check("Top 2 keeps the two largest groups, with no Other bar", len(top) == 2 and "Other" not in top, top)
    p.evaluate("([C, C2, N, D]) => { Dash.clear(); Dash.add({ type: 'bar', x: C, y: N, agg: 'sum', color: C2, stack: 'group' }); Dash.add({ type: 'bar', x: C, y: N, agg: 'mean', hue: 3, labels: true, sort: 'asc' }); Dash.add({ type: 'area', x: D, y: N, agg: 'sum', color: C2, stack: 'percent' }); }", [C[0], C[1], N, D])
    p.wait_for_function("() => document.querySelectorAll('#db-grid .db-card svg.marks').length === 3", timeout=20000)
    info = p.evaluate("""() => { const cards = [...document.querySelectorAll('#db-grid .db-card')], s3 = getComputedStyle(document.documentElement).getPropertyValue('--s3').trim().toLowerCase();
      const fills = c => [...c.querySelectorAll('.mark-rect path, .mark-area path')].map(x => (x.getAttribute('fill') || '').toLowerCase());
      return { titles: cards.map(c => c.getAttribute('aria-label')), legend: cards[0].querySelectorAll('.role-legend-symbol path').length, hue: fills(cards[1]).every(f => f === s3) && fills(cards[1]).length > 0, labels: cards[1].querySelectorAll('.mark-text.role-mark text').length, pct: cards[2].textContent.includes('100%') }; }""")
    check("series sit side by side with a colour legend, and titles are in plain words", info["legend"] == 2 and info["titles"][0].startswith("Total ") and info["titles"][1].startswith("Average "), info)
    check("a chosen colour and value labels are drawn; an area chart can show shares of 100%", info["hue"] and info["labels"] >= 3 and info["pct"], info)
    p.locator("#db-grid .db-card").nth(1).locator("button[title*='Edit'], button[aria-label*='Edit']").first.click(); p.wait_for_selector("#db-builder[open]")
    check("the builder opens with the card's options", p.input_value("#db-hue") == "3" and p.is_checked("#db-labels") and p.input_value("#db-sort") == "asc" and p.locator("#db-more").get_attribute("open") is not None)
    p.click("#db-cancel")
    check("no page errors", not errs, errs[:3])
    # ---- on a phone: the builder fits the screen with its buttons in reach, and figures sit two to a row
    c2, p2, errs2 = make(b, public=True, vp=(390, 760)); p2.goto(BASE); p2.set_input_files("#file", F); p2.wait_for_function("() => typeof T !== 'undefined' && T && T.cols && T.cols.length", timeout=30000)
    p2.click("#v-explore"); p2.evaluate("document.querySelector('#ptabs button[data-t=\"pane-dash\"]').click()"); p2.wait_for_function("() => Dash.cards().length > 0 && document.querySelector('#db-grid .db-card')", timeout=20000); p2.wait_for_timeout(600)
    k = p2.evaluate("() => [...document.querySelectorAll('.db-kpis .db-card')].map(c => Math.round(c.getBoundingClientRect().top))")
    check("phone: figure cards sit two to a row", len(k) < 2 or k[0] == k[1], k)
    p2.click("#db-add"); p2.wait_for_selector("#db-builder[open]"); p2.evaluate("document.querySelector('#db-more').open = true"); p2.wait_for_timeout(400)
    g = p2.evaluate("() => { const d = document.querySelector('#db-builder').getBoundingClientRect(), s = document.querySelector('#db-builder button[type=submit]').getBoundingClientRect(); return { top: d.top, bottom: d.bottom, right: d.right, h: innerHeight, w: innerWidth, sb: s.bottom, st: s.top, wide: document.documentElement.scrollWidth }; }")
    check("phone: the chart builder fits the screen and its Pin button is in reach with every option open", g["top"] >= 0 and g["bottom"] <= g["h"] + 1 and g["right"] <= g["w"] + 1 and g["st"] >= 0 and g["sb"] <= g["h"] + 1 and g["wide"] <= g["w"] + 1, g)
    check("phone: no page errors", not errs2, errs2[:3]); c2.close()
    b.close()
import sys; print(f"{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
