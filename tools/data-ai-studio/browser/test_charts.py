"""Charts drawn with Vega-Lite (assets/vl.js): each kind upgrades from the quick drawing, shows a readout on hover, saves as
PNG and SVG (bar charts too), follows the light and dark switch, and the quick drawing stays when Vega-Lite cannot load.
Run by run.sh (the site on 8766)."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res, shot

tmp = tempfile.mkdtemp(); CSV = os.path.join(tmp, "shops.csv")
open(CSV, "w").write("date,region,units,sales\n" + "\n".join(f"2024-{1 + i % 12:02d}-{1 + i % 27:02d},{['North', 'South', 'East', 'West'][i % 4]},{1 + i % 9},{40 + (i % 9) * 11 + (i % 4) * 3}" for i in range(160)) + "\n")

def opn(p):
    p.set_input_files("#file", CSV)
    p.wait_for_function("() => document.querySelector('#fc-file').textContent === 'shops.csv' && document.querySelectorAll('#fc-thread .msg').length === 1", timeout=30000)
def fask(p, q):
    n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", q); p.click("#fc-go")
    p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=60000)
    return p.locator("#fc-thread .msg.ai").last
def upgraded(p, a):
    p.wait_for_function("el => el.querySelector('.viz .vl svg')", arg=a.element_handle(), timeout=15000)
    return a.locator(".viz .vl svg").count() == 1 and a.locator(".viz svg").count() == 1

with sync_playwright() as pw:
    b = pw.chromium.launch()
    c, p, errs = make(b, dark=True, public=True); p.goto(BASE); opn(p)
    kinds = {}
    for name, q, mark in [("line", "How has sales changed over date?", "g.mark-line path"), ("bars", "Average sales by region", "g.mark-rect path"),
                          ("scatter", "Is sales related to units?", "g.mark-symbol path"), ("histogram", "Show the distribution of sales", "g.mark-rect path")]:
        fask(p, q); a = p.locator("#fc-thread .msg.ai").nth(p.locator("#fc-thread .msg.ai").count() - 1); ok = upgraded(p, a); kinds[name] = a
        check(f"{name}: drawn with Vega-Lite, one picture, with its marks", ok and a.locator(".viz .vl svg " + mark).count() >= 1, (a.locator('.viz svg').count(), a.inner_text()[:120]))
    check("bars: one bar per region", kinds["bars"].locator(".vl svg g.mark-rect path").count() == 4)
    # a readout on hover
    svg = kinds["line"].locator(".vl svg"); svg.scroll_into_view_if_needed(); bb = svg.bounding_box()
    p.mouse.move(bb["x"] + bb["width"] * 0.5, bb["y"] + bb["height"] * 0.5); p.wait_for_timeout(300)
    tip = p.evaluate("(() => { const t = document.querySelector('#vg-tooltip-element'); return t && t.classList.contains('visible') ? t.innerText : '' })()")
    check("hover: a readout with the date and the value", "Date" in tip and "sales" in tip, tip)
    # saving, bar charts included
    for name in ["bars", "line"]:
        a = kinds[name]
        with p.expect_download() as dl: a.locator(".saves button", has_text="SVG").first.click()
        svgtext = open(dl.value.path()).read()
        with p.expect_download() as dl2: a.locator(".saves button", has_text="PNG").first.click()
        png = open(dl2.value.path(), "rb").read(8)
        check(f"{name}: saves as SVG with its colours written in, and as PNG", svgtext.startswith("<svg") and "var(--" not in svgtext and ("fill:" in svgtext or "stroke:" in svgtext) and png.startswith(b"\x89PNG"), svgtext[:120])
    # light and dark
    before = kinds["bars"].locator(".vl svg g.mark-rect path").first.get_attribute("fill")
    p.click("#theme-toggle") if p.locator("#theme-toggle").count() else p.evaluate("document.documentElement.dataset.theme = 'light'")
    p.wait_for_function("f => { const e = document.querySelectorAll('#fc-thread .msg.ai .viz .vl svg g.mark-rect path')[0]; return e && e.getAttribute('fill') !== f }", arg=before, timeout=10000)
    after = kinds["bars"].locator(".vl svg g.mark-rect path").first.get_attribute("fill")
    check("theme: the charts redraw in the new theme's colours", before != after and kinds["bars"].locator(".viz svg").count() == 1, (before, after))
    shot(p, "charts-light.png")
    # Explore's analyses use the same charts
    p.click("#v-explore"); p.click('#ptabs button[data-t="analyse"]')
    p.evaluate("[...document.querySelectorAll('#suggest button')].find(b => /over time/.test(b.textContent)).click()")
    p.wait_for_function("() => document.querySelector('#results .vl svg')", timeout=15000)
    check("Explore: analysis charts are Vega-Lite too", p.locator("#results .vl svg").count() >= 1, p.locator("#results").inner_text()[:150])
    check("no page errors", not errs, errs[:3]); c.close()

    # ---- when Vega-Lite cannot load, the quick charts stay
    c, p, errs = make(b, public=True); c.route("**/vendor/vega/**", lambda r: r.abort()); p.goto(BASE); opn(p)
    a = fask(p, "Average sales by region"); p.wait_for_timeout(1500)
    check("no Vega-Lite: the quick bar chart stays", a.locator(".viz .barrow").count() == 4 and a.locator(".vl").count() == 0)
    a = fask(p, "How has sales changed over date?"); p.wait_for_timeout(800)
    check("no Vega-Lite: the quick line chart stays", a.locator(".viz svg").count() == 1)
    check("no page errors (no Vega-Lite)", not [e for e in errs if "vega" not in e.lower()], errs[:3])
    c.close(); b.close()
print(f"{sum(res)} of {len(res)} passed")
raise SystemExit(0 if all(res) else 1)
