"""The studio learns on the device, and nothing is sent: a word taught once is read as its column from then on (and on
the next visit), a question it cannot read offers to be taught, thumbs up brings a question back as a suggestion, thumbs
down does not, and all of it is listed under Memory and can be erased."""
import os, json
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "docs", "data-ai-studio", "data", "sample-shop-sales.csv")
DONE = "n => document.querySelectorAll('#fc-thread .msg.ai').length > n && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'"
def ask(p, q):
    n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", q); p.click("#fc-go"); p.wait_for_function(DONE, arg=n, timeout=90000)
    return p.locator("#fc-thread .msg.ai").last.inner_text()
def opened(p):
    p.goto(BASE); p.set_input_files("#file", CSV)
    p.wait_for_function("() => typeof T !== 'undefined' && T && T.cols && T.cols.length && document.querySelectorAll('#fc-thread .msg.ai').length >= 1", timeout=30000)

with sync_playwright() as pw:
    b = pw.chromium.launch(); c, p, errs = make(b, public=True)
    sent = []; p.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}"); p.on("request", lambda r: sent.append(r.url) if not r.url.startswith(BASE.split("/data")[0]) and not r.url.startswith("data:") and not r.url.startswith("blob:") else None)
    opened(p)
    cols = p.evaluate("T.cols.map(c => c.name)"); print("columns:", cols)
    num, grp = "revenue", "region"
    WORD = "zorbs"
    plain = ask(p, f"Average {num} by {grp}")
    check("a normal question is answered, with thumbs under it", p.locator("#fc-thread .msg.ai").last.locator(".mact .thumb").count() == 2, plain[:120])
    before = ask(p, f"average {WORD} by {grp}")
    check("an unknown word is not silently read as a column", f"as {num}" not in before)
    check("rewrite leaves an untaught question alone", p.evaluate(f"Learn.rewrite('average {WORD} by {grp}', T).q") == f"average {WORD} by {grp}")
    check("the unknown word is found", p.evaluate(f"Learn.unknown('average {WORD} by {grp}', T)") == [WORD], str(p.evaluate(f"Learn.unknown('average {WORD} by {grp}', T)")))
    check("column words and question words are not 'unknown'", p.evaluate(f"Learn.unknown('what is the average {num} by {grp} per month', T)") == [])
    # thumbs down on the answer opens the teach box
    last = p.locator("#fc-thread .msg.ai").last
    if last.locator(".teach").count() == 0: last.locator(".mact .thumb").nth(1).click()
    p.wait_for_selector("#fc-thread .msg.ai:last-child .teach select, #fc-thread .msg.ai:last-child .teach button", timeout=30000)
    t = p.locator("#fc-thread .msg.ai").last.locator(".teach")
    if t.locator("select").count() == 0: t.get_by_text("No", exact=True).click()                    # a guess was offered: decline, pick by hand
    check("the teach box offers the word and the columns", t.locator("select").nth(0).input_value() == WORD and t.locator("select").nth(1).locator("option").count() == len(cols))
    n = p.locator("#fc-thread .msg.ai").count(); t.locator("select").nth(1).select_option(num); t.get_by_text("Remember this").click()
    p.wait_for_function(DONE, arg=n, timeout=90000)
    after = p.locator("#fc-thread .msg.ai").last.inner_text()
    check("once taught, the question is asked again and answered with the column", f'"{WORD}" as {num}' in after and "as you taught me" in after, after[-200:])
    check("the question bubble still shows the person's own words", WORD in p.locator("#fc-thread .msg.user").last.inner_text())
    nums = lambda s: [x for x in __import__("re").findall(r"\d+\.\d+", s.split("Save")[-1])]          # the figures in the written answer
    check("the taught answer has the same figures as naming the column", set(nums(plain)) <= set(nums(after)) and len(nums(plain)) > 1, f"{nums(plain)[:6]} / {nums(after)[:6]}")
    check("a taught word is not applied when the column is already named", p.evaluate(f"Learn.rewrite('{WORD} and {num}', T).used.length") == 0)
    check("plural and capitals are read too", p.evaluate(f"Learn.rewrite('Total Zorbs', T).q") == f"Total {num}")
    # doing what was asked: amounts are totalled, two groupings are both used, "month by month" is by month
    import csv as _csv; R = list(_csv.DictReader(open(CSV))); east = sum(float(r["revenue"]) for r in R if r["region"] == "East")
    t = ask(p, "revenue by region")
    check("an amount with no 'average' is totalled", "Total revenue by region" in t and f"{round(east):,}" in t, t[-200:])
    t = ask(p, "average unit_price by region")
    check("a price is averaged, not totalled", "Average unit_price by region" in t, t[-160:])
    t = ask(p, "revenue by category and channel"); p.wait_for_selector("#fc-thread .msg.ai:last-child .role-legend-symbol", timeout=20000)
    check("two groupings are both used, with a colour legend", "by category and channel" in t and p.locator("#fc-thread .msg.ai").last.locator(".role-legend-symbol path").count() == 2, t[-200:])
    t = ask(p, "Show revenue month by month")
    check("'month by month' is charted by month, as a total, with its axis named", "Total revenue by month" in t, t[:120])
    p.wait_for_selector("#fc-thread .msg.ai:last-child .role-axis-title", timeout=20000)
    check("the value axis carries a title", "Total revenue" in p.locator("#fc-thread .msg.ai").last.locator(".role-axis-title").first.text_content())
    # a guess by meaning, with the on-device search model
    g = p.evaluate("Learn.guess('average income by region', T)")
    check("an everyday word is matched to a column by meaning", g and g["phrase"] == "income" and g["column"] == "revenue", str(g))
    g2 = p.evaluate("Learn.guess('average zebra by region', T)")
    check("an unrelated word gets no guess", g2 is None, str(g2))
    # answered, but a word was missed: the studio asks on its own, and the answer changes once taught
    miss = ask(p, "average income by region")
    p.wait_for_selector("#fc-thread .msg.ai:last-child .teach button", timeout=30000)
    t = p.locator("#fc-thread .msg.ai").last.locator(".teach")
    check("a missed word is asked about under the answer", 'By "income", did you mean the column revenue?' in t.inner_text(), t.inner_text())
    n = p.locator("#fc-thread .msg.ai").count(); t.get_by_text("Yes, remember that").click(); p.wait_for_function(DONE, arg=n, timeout=90000)
    fixed = p.locator("#fc-thread .msg.ai").last.inner_text()
    check("after a yes, the answer is the average of that column", '"income" as revenue' in fixed and "25.49" in fixed, fixed[-200:])
    q = ask(p, "Average revenue by region"); p.wait_for_timeout(2500)
    check("a question with no missed word gets no teach box", p.locator("#fc-thread .msg.ai").last.locator(".teach").count() == 0)
    # thumbs
    ask(p, f"average {WORD} by {grp}")
    last = p.locator("#fc-thread .msg.ai").last; last.locator(".mact .thumb").nth(0).click()
    check("thumbs up is marked and thanked", last.locator(".mact .thumb").nth(0).get_attribute("aria-pressed") == "true" and "suggest" in last.locator(".thumbnote").inner_text())
    bad = ask(p, f"Total {num} by {grp}"); ask(p, f"Total {num} by {grp}")
    p.locator("#fc-thread .msg.ai").last.locator(".mact .thumb").nth(1).click()
    sug = p.evaluate("Learn.suggest(T, 5)")
    check("a liked question is suggested, a disliked one is not", f"average {WORD} by {grp}" in sug and f"Total {num} by {grp}" not in sug, str(sug))
    # next visit
    opened(p)
    hello = p.locator("#fc-thread").inner_text()
    check("on the next visit the liked question is offered", f"average {WORD} by {grp}" in hello, hello[-300:])
    again = ask(p, f"total {WORD}")
    check("on the next visit the taught word is still understood", f'"{WORD}" as {num}' in again, again[-160:])
    p.click("#mem-open"); p.wait_for_selector("#mem-dlg[open]")
    box = p.inner_text("#learn-box")
    check("Memory lists what was learned and says it stays here", f'"{WORD}" means the column {num}' in box and "never sent anywhere" in box, box[:200])
    p.click("#learn-clear")
    check("it can be erased", p.evaluate("Learn.summary().words.length + Learn.summary().questions") == 0 and "Nothing yet" in p.inner_text("#learn-box") and p.evaluate(f"Learn.rewrite('total {WORD}', T).q") == f"total {WORD}")
    stored = json.loads(p.evaluate("localStorage.getItem('studio-learn-v1')"))
    check("only the cleared record is left in storage", stored["alias"] == {} and stored["asked"] == {})
    check("nothing was sent off the device", not sent, str(sent[:3]))
    check("no page errors", not errs, str(errs[:3]))
    b.close()
import sys; print(f"{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
