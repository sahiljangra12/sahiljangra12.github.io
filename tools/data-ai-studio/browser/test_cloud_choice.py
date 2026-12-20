"""When a question about a table needs an AI model, the studio picks cloud AI by itself after the built-in reader cannot
answer, sending only column summaries and saying so. With the setting turned off under Privacy & help, nothing is sent and
the answer offers cloud AI as a choice (this time, or always). Questions the reader can answer never go to the cloud. Run by run.sh (the site on 8766)."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

CSV = ("region,units,sales,secret_note\n" + "".join(f"{['North','South','East','West'][i % 4]},{4 + i % 6},{60 + i * 7},note {i} for row-private-{i}\n" for i in range(40))).encode()
calls = []
def cloud(r):
    if r.request.method == "GET":
        return r.fulfill(json=dict(ok=True, ai=True, file_chat=True, left=dict(day=5, month=5)), headers={"access-control-allow-origin": "*"})
    calls.append(r.request.post_data_json)
    r.fulfill(json=dict(ok=True, provider="Claude", content=[{"type": "text", "text": "Sales are driven mostly by units: a cloud answer."}]), headers={"access-control-allow-origin": "*"})

def fask(p, q):
    n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", q); p.click("#fc-go")
    p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=60000)
    return p.locator("#fc-thread .msg.ai").nth(p.locator("#fc-thread .msg.ai").count() - 1)
def last(p): return p.locator("#fc-thread .msg.ai").nth(p.locator("#fc-thread .msg.ai").count() - 1)
def wait_new(p, n):
    p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=60000)

with sync_playwright() as pw:
    b = pw.chromium.launch()
    c, p, errs = make(b, public=True); c.route("https://open-data-ai.netlify.app/api/data-ai", cloud)
    p.goto(BASE)
    p.set_input_files("#file", {"name": "shops.csv", "mimeType": "text/csv", "buffer": CSV})
    p.wait_for_function("() => document.querySelectorAll('#fc-thread .msg').length === 1", timeout=30000)
    a = fask(p, "What should a manager take away from this data?")
    check("by default: an open question goes to cloud AI by itself, with no permission box", "a cloud answer" in a.inner_text() and a.locator(".cloudask").count() == 0 and len(calls) >= 1, a.inner_text()[:300])
    sent = json.dumps(calls[0])
    check("only summaries are sent, never the rows", "row-private" not in sent and "units" in sent, sent[:300])
    check("the answer says who answered and what was sent", any(w in a.inner_text().lower() for w in ("cloud", "claude", "summar")), a.inner_text()[-260:])
    k = len(calls); a = fask(p, "What is the average sales by region?")
    check("questions the reader can answer never go to the cloud", len(calls) == k and "North" in a.inner_text() and "cloud answer" not in a.inner_text(), a.inner_text()[:200])
    if not p.locator("#privacy-open").is_visible(): p.click("#side-open")
    p.click("#privacy-open")
    check("the setting is shown under Privacy & help, on by default", p.is_checked("#cloud-auto"))
    p.uncheck("#cloud-auto"); p.keyboard.press("Escape")
    check("it can be turned off", p.evaluate("localStorage.getItem('studio-cloud-auto')") == "off")
    if p.locator("#side-close").is_visible(): p.click("#side-close")
    k = len(calls); a = fask(p, "Write a short story about this data")
    check("turned off: nothing is sent, and the answer offers cloud AI as a choice", a.locator(".cloudask button").count() == 2 and len(calls) == k, a.inner_text()[:200])
    n = p.locator("#fc-thread .msg.ai").count(); a.locator(".cloudask button.primary").click(); wait_new(p, n)
    check("this time: answered by cloud AI, and the setting stays off", "a cloud answer" in last(p).inner_text() and len(calls) > k and p.evaluate("localStorage.getItem('studio-cloud-auto')") == "off", last(p).inner_text()[:200])
    a = fask(p, "What story does this data tell?")
    n = p.locator("#fc-thread .msg.ai").count(); k = len(calls); a.locator(".cloudask button", has_text="Always").click(); wait_new(p, n)
    check("always: answered, and the choice is kept", "a cloud answer" in last(p).inner_text() and p.evaluate("localStorage.getItem('studio-cloud-auto')") == "on" and len(calls) > k)
    check("no page errors", not errs, errs[:3])
    c.close(); b.close()
print(f"{sum(res)} of {len(res)} passed")
raise SystemExit(0 if all(res) else 1)
