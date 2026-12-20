"""Everyday questions answered without a model: local time anywhere, the weather, sums with thousands separators and
"explain X in two sentences". Live facts come from Open-Meteo (mocked here); nothing is sent to an AI."""
import os, sys, json
sys.path.insert(0, os.path.dirname(__file__))
from lib import BASE, check, make, res
from playwright.sync_api import sync_playwright
PLACES = {"pune": [{"name": "Pune", "admin1": "Maharashtra", "country": "India", "country_code": "IN", "latitude": 18.52, "longitude": 73.86, "timezone": "Asia/Kolkata"}],
          "baltimore": [{"name": "Baltimore", "admin1": "Maryland", "country": "United States", "country_code": "US", "latitude": 39.29, "longitude": -76.61, "timezone": "America/New_York"}],
          "springfield": [{"name": "Springfield", "admin1": "Illinois", "country": "United States", "country_code": "US", "latitude": 39.8, "longitude": -89.6, "timezone": "America/Chicago"}]}
def geo(route):
    name = route.request.url.split("name=")[1].split("&")[0].lower().replace("%20", " ")
    route.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps({"results": PLACES.get(name, [])}))
def ask(p, q):
    n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", q); p.click("#fc-go")
    p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=40000)
    return p.locator("#fc-thread .msg.ai").last.inner_text().split("\n", 1)[-1].strip()
with sync_playwright() as pw:
    b = pw.chromium.launch(); c, p, errs = make(b, public=True)
    c.route("https://geocoding-api.open-meteo.com/**", geo)
    cloud = []; c.route("https://open-data-ai.netlify.app/**", lambda r: (cloud.append(r.request.url), r.abort()))
    p.goto(BASE); p.wait_for_load_state("networkidle")
    want = p.evaluate("() => new Date().toLocaleTimeString('en-US', {timeZone: 'Asia/Kolkata', hour: 'numeric', minute: '2-digit'})")
    t = ask(p, "What time is it in Pune, India?")
    check("time: a named city's local time, from its time zone", want in t and "Asia/Kolkata" in t and "UTC+05:30" in t, t[:200])
    t = ask(p, "whats the time in baltimore")
    check("time: written loosely still works, US city", "America/New_York" in t and "Baltimore, Maryland" in t, t[:200])
    t = ask(p, "time in Springfield, India")
    check("time: a named country is respected, never a namesake elsewhere", "couldn't find" in t and "Illinois" not in t, t[:200])
    t = ask(p, "What is the weather in Baltimore tomorrow?")
    check("weather: live, °F first for a US city, tomorrow's forecast", "Tomorrow:" in t and "°F (" in t and "Open-Meteo" in t, t[:220])
    t = ask(p, "what is 17% of 2,340?")
    check("sum: thousands separators are read", t.strip().startswith("397.8"), t[:80])
    t = ask(p, "Explain regression in two sentences.")
    check("concept: 'in two sentences' is understood", t.startswith("Regression estimates"), t[:120])
    check("none of these asked a cloud model", not cloud, cloud[:2])
    check("no errors on the page", not errs, errs[:3])
    b.close()
print(f"{sum(res)}/{len(res)} checks passed"); sys.exit(0 if all(res) else 1)
