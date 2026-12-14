"""Helpers for the browser checks. The site is served on 8766 and a stand-in Data AI service on 8767 (see run.sh)."""
import os, json, urllib.request
from playwright.sync_api import sync_playwright
BASE = "http://localhost:8766/"; FN = "http://localhost:8767"
SHOTS = os.environ.get("SHOTS", "")
def shot(p, name):
    if SHOTS: os.makedirs(SHOTS, exist_ok=True); p.screenshot(path=os.path.join(SHOTS, name))
def mlog(): return json.loads(urllib.request.urlopen(FN + "/__log").read().decode())
res = []
def check(name, ok, detail=""):
    res.append(bool(ok)); print(("ok   " if ok else "FAIL ") + name + ((" | " + str(detail)[:230]) if detail else ""))
def make(browser, vp=(1280, 900), dark=False, light=False):   # the studio opens dark (deep space) unless the visitor chose light
    c = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, service_workers="block")
    if dark or light: c.add_init_script("try{localStorage.setItem('studio-theme','%s')}catch(e){}" % ("light" if light else "dark"))
    def core(route):
        r = route.fetch(); route.fulfill(response=r, body=r.text().replace("https://open-data-ai.netlify.app/api/data-ai", FN + "/api/data-ai"))
    c.route("**/assets/core.js", core)
    p = c.new_page(); errs = []
    p.on("console", lambda m: errs.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    p.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
    return c, p, errs
