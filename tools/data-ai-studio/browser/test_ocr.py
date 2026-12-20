"""OCR on this device (assets/ocr.js, vendor/tesseract) in the public configuration: no hosted AI.

A screenshot of a paragraph, a picture of a table and a scanned PDF (pages as pictures, no text layer) are made here, opened
in the studio, and read with Tesseract in the browser. Checks the text is right, a table becomes real data, the scan is
read page by page, and no request leaves the site. Run by run.sh (the site on 8766)."""
import os, sys, tempfile, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont
from lib import BASE

res = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f" | {str(detail)[:300]}")); res.append(bool(ok))

tmp = tempfile.mkdtemp()
def font(size):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if os.path.exists(f): return ImageFont.truetype(f, size)
    return ImageFont.load_default(size)          # Pillow 10.1+ scales its built-in font

# a screenshot of a paragraph
PARA = ["Baltimore planted 4,200 street trees in 2025.", "Summer heat fell most in Sandtown and Oliver.", "The program costs $1.8 million a year."]
im = Image.new("RGB", (900, 220), "white"); d = ImageDraw.Draw(im)
for i, t in enumerate(PARA): d.text((30, 30 + i * 55), t, fill="black", font=font(30))
SHOT = os.path.join(tmp, "notes screenshot.png"); im.save(SHOT)

# a picture of a table
ROWS = [["Region", "Sales", "Units"], ["North", "1200", "40"], ["South", "950", "31"], ["East", "1430", "52"], ["West", "780", "26"], ["Central", "1105", "38"]]
im = Image.new("RGB", (900, 420), "white"); d = ImageDraw.Draw(im); X = [40, 380, 640]
for r, row in enumerate(ROWS):
    for c, t in enumerate(row): d.text((X[c], 30 + r * 62), t, fill="black", font=font(32))
    d.line((30, 78 + r * 62, 860, 78 + r * 62), fill=(200, 200, 200), width=1)
TABLE = os.path.join(tmp, "sales table photo.jpg"); im.save(TABLE, quality=92)

# a scanned PDF: two pages that are only pictures
pages = []
for k, lines in enumerate([["Annual report 2026", "Clinic waiting times fell by 12 minutes."], ["Page two", "Satisfaction rose to 8.4 out of 10."]]):
    pg = Image.new("RGB", (1240, 1754), "white"); d = ImageDraw.Draw(pg)
    for i, t in enumerate(lines): d.text((120, 200 + i * 90), t, fill="black", font=font(44))
    pages.append(pg)
SCAN = os.path.join(tmp, "scanned report.pdf"); pages[0].save(SCAN, save_all=True, append_images=pages[1:], resolution=150)

# other languages: a Hindi notice (read by default where the browser is set to Hindi) and a Spanish one (picked by hand)
DEVA = ImageFont.truetype(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "noto-sans-devanagari-devanagari-400-normal.woff"), 40)
im = Image.new("RGB", (900, 240), "white"); d = ImageDraw.Draw(im)
d.text((30, 30), "दिल्ली में कल बारिश हुई", fill="black", font=DEVA); d.text((30, 110), "किसानों की आय बढ़ी", fill="black", font=DEVA)
HINDI = os.path.join(tmp, "notice hindi.png"); im.save(HINDI)
im = Image.new("RGB", (900, 200), "white"); d = ImageDraw.Draw(im)
d.text((30, 30), "El año pasado la región creció mucho.", fill="black", font=font(32)); d.text((30, 100), "Señales de mejora en la educación.", fill="black", font=font(32))
SPANISH = os.path.join(tmp, "nota espanol.png"); im.save(SPANISH)

with sync_playwright() as pw:
    b = pw.chromium.launch()
    c = b.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
    c.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}")   # cloud use off: everything here must work on the device alone
    outside, errs = [], []
    c.route("**/*", lambda r: r.continue_() if r.request.url.startswith(BASE) or r.request.url.startswith("blob:") or r.request.url.startswith("data:") else (outside.append(r.request.url), r.abort()))
    p = c.new_page(); p.set_default_timeout(120000)
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(BASE); p.click("#profile-skip")
    p.wait_for_function("() => !!document.querySelector('#file') && typeof OCR !== 'undefined'")

    def opened(path):
        p.set_input_files("#file", path)
        p.wait_for_function("n => document.querySelector('#fc-file') && document.querySelector('#fc-file').textContent === n && document.querySelector('#filechat').classList.contains('has-file')", arg=os.path.basename(path), timeout=180000)
        return p.locator("#fc-thread .msg.ai").first.inner_text()

    def ask(q):
        n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", q); p.click("#fc-go")
        p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'", arg=n)
        return p.locator("#fc-thread .msg.ai").last.inner_text()

    hello = opened(SHOT)
    check("screenshot: its text is read on this device, with how sure the reader is", "I read the text in" in hello and "% sure" in hello, hello)
    check("screenshot: the picture is shown with the greeting", p.locator("#fc-thread .msg.ai").first.locator("img.thumb").count() == 1)
    t = ask("Show all the text")
    check("screenshot: 'Show all the text' gives every line, as written", all(x in t for x in ("4,200 street trees", "Sandtown and Oliver", "$1.8 million")), t)
    t = ask("What does it say about heat?")
    check("screenshot: a question finds the passage", "Sandtown" in t, t)
    check("screenshot: not mistaken for a table", p.locator(".picture-tools button.primary").count() == 0)
    check("screenshot: the note says the text came from the picture", "found in your picture" in t, t)
    clipped = p.evaluate("""() => [...document.querySelectorAll('#fc-file, #fc-meta, #fc-state')].filter(e => e.scrollWidth > e.clientWidth + 1 || e.getBoundingClientRect().right > e.parentElement.getBoundingClientRect().right + 1).map(e => e.id)""")
    check("screenshot: the file bar's text is not cut off (other than a long file name)", [x for x in clipped if x != "fc-file"] == [], clipped)
    shot_dir = os.environ.get("SHOTS"); shot_dir and p.screenshot(path=os.path.join(shot_dir, "ocr-screenshot.png"))

    hello = opened(TABLE)
    btn = p.locator(".picture-tools button.primary")
    check("table photo: recognised as a table, offered as data", btn.count() == 1 and "5 rows" in btn.inner_text() and "3 columns" in btn.inner_text(), btn.all_inner_texts() if btn.count() else hello)
    p.wait_for_timeout(900); shot_dir and p.screenshot(path=os.path.join(shot_dir, "ocr-table.png"))
    btn.click()
    p.wait_for_function("() => document.querySelector('#fc-file') && /table\\.csv$/.test(document.querySelector('#fc-file').textContent)", timeout=30000)
    meta = p.inner_text("#fc-meta")
    check("table photo: opens as a table of 5 rows and 3 columns", "5 rows" in meta and "3 columns" in meta, meta)
    t = ask("What is the total Sales?")
    check("table photo: its numbers are real numbers (total sales 5465)", "5465" in t.replace(",", ""), t)
    t = ask("Which Region has the highest average Sales?")
    check("table photo: grouped figures work (East is highest)", "East" in t, t)

    hello = opened(SCAN)
    check("scanned PDF: read page by page instead of refused", "Scanned PDF" in p.inner_text("#fc-meta") and "2 pages" in p.inner_text("#fc-meta"), p.inner_text("#fc-meta"))
    t = ask("Show all the text")
    check("scanned PDF: both pages' text", "12 minutes" in t and "8.4" in t, t)

    # Spanish: read in English first, then again in Spanish from the picture's tools
    opened(SPANISH)
    p.locator(".picture-tools button", has_text="Read in another language").click()
    pick = p.locator(".lang-pick button")
    check("languages: 15 to choose from, offered under the picture", pick.count() == 15 and "Spanish" in pick.all_inner_texts(), pick.all_inner_texts())
    p.locator(".lang-pick button", has_text="Spanish").click()
    p.wait_for_function("() => /English and Spanish/.test(document.querySelector('#fc-thread .msg.ai')?.textContent || '')", timeout=120000)
    t = ask("Show all the text")
    check("languages: Spanish read with its accents", "año" in t and "región" in t and "Señales" in t and "educación" in t, t)
    shot_dir and p.screenshot(path=os.path.join(shot_dir, "ocr-spanish.png"))

    check("nothing left the site (OCR runs on this device)", not outside, outside[:5])
    check("no page errors", not errs, errs[:3])

    # Hindi: a visitor whose browser is set to Hindi gets Hindi read without asking, on a phone. Drawing Hindi needs the raqm
    # text-layout library; where Pillow lacks it the test picture would be wrong, so these checks are skipped there.
    from PIL import features
    if not features.check("raqm"):
        print("skip Hindi: this Pillow cannot lay out Hindi text (no raqm)"); b.close()
        print(f"\n{sum(res)} of {len(res)} passed"); sys.exit(0 if all(res) else 1)
    c2 = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block", locale="hi-IN")
    c2.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}")
    c2.route("**/*", lambda r: r.continue_() if r.request.url.startswith((BASE, "blob:", "data:")) else (outside.append(r.request.url), r.abort()))
    p = c2.new_page(); p.set_default_timeout(120000); p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(BASE); p.click("#profile-skip"); p.wait_for_function("() => !!document.querySelector('#file') && typeof OCR !== 'undefined'")
    check("languages: a Hindi browser reads English and Hindi by default", p.evaluate("OCR.defaults()") == "eng+hin", p.evaluate("OCR.defaults()"))
    hello = opened(HINDI)
    check("languages: the greeting says which languages were read", "English and Hindi" in hello, hello)
    t = ask("Show all the text")
    check("languages: Hindi words read correctly", "दिल्ली" in t and "बारिश" in t and "किसानों" in t and "\u200d" not in t, t)
    t = ask("दिल्ली")
    check("languages: a Hindi word typed by hand finds its passage", "बारिश" in t, t)
    p.locator("#fc-thread .picture-tools button", has_text="Read in another language").first.click()
    over = p.evaluate("""() => [...document.querySelectorAll('.lang-pick button, .picture-tools button')].filter(e => { const r = e.getBoundingClientRect(); return r.right > innerWidth + 1 || r.left < -1; }).map(e => e.textContent)""")
    check("languages: on a phone, every button stays on the screen", not over, over)
    shot_dir and p.screenshot(path=os.path.join(shot_dir, "ocr-hindi-phone.png"))
    check("nothing left the site (other languages too)", not outside, outside[:5])
    check("no page errors (other languages)", not errs, errs[:3])
    b.close()

print(f"\n{sum(res)} of {len(res)} passed")
sys.exit(0 if all(res) else 1)
