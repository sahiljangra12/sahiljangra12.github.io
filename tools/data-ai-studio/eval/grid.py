"""Evaluation grid for Data AI Studio, run on the published code (no hosted agent), with the cloud AI switched
off or busy. Usage: python3 grid.py <condition: off|busy|slow> <device: desktop|phone> [file filter]"""
import json, os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "browser"))
from playwright.sync_api import sync_playwright
import lib
from lib import make
BASE = os.environ.get("EVAL_BASE", lib.BASE)          # the live site: EVAL_BASE=https://sahiljangra12.github.io/data-ai-studio/

COND, DEV = sys.argv[1], sys.argv[2]; ONLY = sys.argv[3] if len(sys.argv) > 3 else ""
os.chdir(HERE); F = os.path.abspath("files"); EXP = json.load(open("expected.json"))
def has(*xs): return lambda a: any(x.lower() in a.lower() for x in xs)
def num(*xs): return lambda a: any(x in a.replace(",", "") for x in xs)
CHART = "chart"; TABLEKIND = "table"
# (file, [(question, [checks])]); a check is a function on the answer text, CHART (a chart was drawn) or ("kind", k)
CASES = [
 ("sales.csv", [
   ("What is this file about?", [has("sales", "orders", "revenue")]),
   ("How many rows are there?", [num("400")]),
   ("What is the total revenue?", [num("1075041", "1.08 million", "1.075")]),
   ("Plot revenue by month", [CHART]),
   ("Which region sells the most?", [has("North"), lambda a: "Units" not in a.split("\n")[1]]),
   ("Compare North and South revenue", [has("North"), has("South"), num("264160"), num("262285")]),
   ("Which product sold the most units?", [has("Tablet")]),
   ("Forecast revenue for the next 3 months", [CHART]),
   ("Why is West revenue lower?", [has("West"), has("per row", "rows"), lambda a: "busy" not in a]),
   ("How many rows have no region?", [num("11")]),
   ("Is there a correlation between units and revenue?", [has("correlat", "r =", "r=")]),
   ("totl revenu by regon", [has("North"), has("West")]),
   ("Show me orders over $5,000", [num("44 orders")]),
   ("And by product?", [has("Laptop", "Phone", "Tablet")]),
   ("Save this as Excel", [has("excel", "xlsx", "download", "saved")]),
   ("hi", [has("hi", "hello")]),
   ("purple elephants", [lambda a: len(a) > 20]),
   ("What is a p-value?", [has("probability", "chance")]),
 ]),
 ("messy_store_report.csv", [
   ("What is this file?", [has("store", "sales")]),
   ("What are total sales?", [num(str(EXP["MESSY_TOTAL"]), "173.4", "173,4")]),
   ("Which store has the highest sales?", [has("Harbor")]),
   ("Plot sales by store", [CHART]),
   ("How many rows are missing a manager?", [num("3")]),
 ]),
 ("euro_prices.csv", [("What is the total of Preis?", [num("240")]), ("Plot Preis by Produkt", [CHART])]),
 ("interns.xlsx", [("What is this file?", [has("intern", "survey")]), ("Average rating by department", [has("Analytics"), has("Ops")]),
                   ("Plot hours by department", [CHART]), ("Which intern worked the most hours?", [has("Intern")])]),
 ("households.dta", [("What is the average income by village?", [has("V0"), has("V4")]), ("Do female-headed households earn less?", [has("female", "income")])]),
 ("orders.json", [("What is this file?", [has("order")]), ("Total of all orders by city", [has("Baltimore"), has("Austin")]), ("Plot totals by city", [CHART])]),
 ("utf16_export.csv", [("Which city has the largest population?", [has("Austin")])]),
 ("sensors_big.csv", [("How many rows?", [num("200000", "200 000", "200k", "200,000")]), ("Average temp by sensor", [has("S0"), has("S19")]), ("Plot temp over time", [CHART])]),
 ("header_only.csv", [("What is in this file?", [has("no rows", "empty", "0 rows", "only one line", "header", "no data")])]),
 ("blank.txt", [("What is in this file?", [has("empty", "nothing", "no text", "blank")])]),
 ("credits.pdf", [
   ("Can you plot my credits", [CHART, num("41")]),
   ("What is this document?", [has("World Education Services", "WES", "evaluation"), lambda a: "(table)" not in a]),
   ("What is my GPA?", [num("3.72")]),
   ("Total credits by year", [num("14"), num("13")]),
   ("How many courses got an A?", [num("7")]),
 ]),
 ("wes_real.pdf", [
   ("Can you plot my credits", [CHART, num("44"), lambda a: "88" not in a]),
   ("What is this document?", [has("World Education Services", "WES", "course-by-course")]),
   ("What is my GPA?", [num("3.62")]),
   ("Total credits by year", [num("10"), num("16"), num("18")]),
   ("Which course has the most credits?", [has("Research Project", "Thesis")]),
   ("How many courses got an A?", [num("6")]),
   ("Chart credits by grade", [CHART]),
   ("Make a table of my courses", [has("12", "course")]),
   ("Save it as Excel", [has("excel", "xlsx", "download", "saved")]),
   ("What does it say about the GPA?", [num("3.62")]),
 ]),
 ("policy.pdf", [("What is this document?", [has("insurance", "policy")]), ("What is covered?", [has("cover")]),
                 ("What is the deductible?", [lambda a: "$" in a]), ("Summarise it", [lambda a: len(a) > 80])]),
 ("invoice.pdf", [
   ("What is this?", [has("invoice"), lambda a: "could not find" not in a]), ("What is the total due?", [num("1094.40", "1094.4")]),
   ("Plot the amounts by item", [CHART]), ("Which item cost the most?", [has("Monitor")]), ("When is it due?", [has("12/31/2026", "December 31")]),
 ]),
 ("long_report.pdf", [("Summarise this report", [has("heat", "canopy", "tree")]), ("What does it say about Neighbourhood 45?", [num("45")]),
                      ("Plot canopy against heat", [lambda a: len(a) > 20, lambda a: "closest" not in a.lower()])]),
 ("scanned.pdf", [("What does this say?", [has("Quarterly", "Sales", "North")]), ("Plot sales by quarter", [CHART])]),
 ("table_photo.png", [("What is in this picture?", [has("Quarterly", "Sales", "table"), lambda a: "could not find" not in a]), ("Turn this into a table and total the sales", [num("6500")])]),
 ("sunny.jpg", [("What is in this picture?", [lambda a: len(a) > 10])]),
 ("budget.docx", [("What is this?", [has("budget"), lambda a: "could not find" not in a]), ("Total budget", [num("410000", "410k")]), ("Plot budget by team", [CHART])]),
 ("application_docs.zip", [("What is in this file?", [has("WES", "World Education", "course", "invoice")])]),
 ("mixed.zip", [("What is this file?", [lambda a: len(a) > 20])]),
]
PHONE_FILES = {"sales.csv", "wes_real.pdf", "invoice.pdf", "interns.xlsx", "credits.pdf"}
BAD = [(r"run (this|the|that) (script|code)|copy (this|the) code|paste (this|it) into|in (your|a) python", "tells the person to run code"),
       (r"\bundefined\b|\bNaN\b|\[object |\bInfinity\b", "broken value shown"), (r"Traceback|TypeError|ReferenceError|SyntaxError|is not a function", "raw error shown"),
       (r"\b(Groq|Gemini|OpenRouter|NVIDIA|SambaNova|Cloudflare|Anthropic)\b", "provider name shown"), (r"Written by an AI model|Check what matters", "old footer"),
       (r"I could not verify a quotation", "quotation failure text")]

def opened(p, path):
    p.goto(BASE); p.wait_for_timeout(700); t = time.time(); p.set_input_files("#file", path)
    try: p.wait_for_function("() => document.querySelectorAll('#fc-thread .msg.ai').length >= 1 || (document.querySelector('#status') && !document.querySelector('#status').hidden && /could not|not supported|cannot|empty|only one line|no text|no rows/i.test(document.querySelector('#status').textContent))", timeout=120000)
    except Exception: return {"error": "file never opened (120 s)"}
    p.wait_for_timeout(2500)
    r = p.evaluate("() => ({kind: FileChat.S.kind, name: document.querySelector('#fc-file')?.textContent, status: document.querySelector('#status')?.hidden ? '' : document.querySelector('#status')?.textContent, hello: [...document.querySelectorAll('#fc-thread .msg.ai')].map(m=>m.innerText).join(' || ').slice(0,900)})")
    r["secs"] = round(time.time() - t, 1); return r

def ask(p, q, limit):
    n = p.locator("#fc-thread .msg.ai").count(); t = time.time()
    p.fill("#fc-q", q); p.click("#fc-go")
    try: p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=limit)
    except Exception:
        txt = p.evaluate("() => [...document.querySelectorAll('#fc-thread .msg.ai')].at(-1)?.innerText || ''")
        try: p.click("#fc-go")   # stop it
        except Exception: pass
        p.wait_for_timeout(1500); return {"timeout": True, "text": txt, "secs": round(time.time() - t, 1), "charts": 0}
    p.wait_for_timeout(400)
    r = p.evaluate("""() => { const m = [...document.querySelectorAll('#fc-thread .msg.ai')].at(-1);
       const charts = [...m.querySelectorAll('svg, canvas')].filter(e => { const b = e.getBoundingClientRect(); return b.width > 120 && b.height > 80; }).length;
       const W = innerWidth, wide = document.documentElement.scrollWidth > W + 2, mb = m.getBoundingClientRect(), q = document.querySelector('#fc-q').getBoundingClientRect();
       const over = [...m.querySelectorAll('*')].filter(e => { const b = e.getBoundingClientRect(); return b.width && b.right > W + 2 && !e.closest('[style*=overflow], .tablewrap, .scroll, table, pre, .vl') ; }).slice(0,3).map(e => e.tagName + '.' + e.className);
       return {text: m.innerText, charts, wide, over, composer: q.bottom <= innerHeight + 1 && q.top >= 0, kind: FileChat.S.kind}; }""")
    r["secs"] = round(time.time() - t, 1); return r

def route(c):
    def h(r):
        u, m = r.request.url, r.request.method
        if COND == "off": return r.abort()
        if m == "GET": return r.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps({"ok": True, "ai": True, "site_search": True, "file_chat": True, "images": True, "stream": True, "free": ["groq", "nvidia"], "claude": False, "model": "openai/gpt-oss-120b", "left": {"day": 1, "month": 1}}))
        if COND == "slow": time.sleep(25)
        return r.fulfill(status=429, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps({"ok": False, "reason": "busy", "message": "The AI is getting a lot of questions right now."}))
    c.route("https://open-data-ai.netlify.app/**", h)

out = []; downloads = []
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for fname, qs in CASES:
        if ONLY and not any(o in fname for o in ONLY.split("+")): continue
        if DEV == "phone" and fname not in PHONE_FILES: continue
        c, p, errs = make(b, vp=(390, 844) if DEV == "phone" else (1280, 900), public=True); route(c)
        p.on("download", lambda d: downloads.append(d.suggested_filename))
        o = opened(p, os.path.join(F, fname)); rec = {"file": fname, "open": o, "asks": []}; print("OPEN", fname, json.dumps(o)[:300], flush=True)
        if "error" not in o and not o.get("kind") and o.get("status"):      # a file with nothing to analyse: the message itself is the answer
            for q, checks in qs:
                fails = [] if all(ck(o["status"]) for ck in checks if ck != CHART) else ["unclear message for an empty file"]
                rec["asks"].append({"q": q, "secs": 0, "charts": 0, "fails": fails, "text": o["status"]}); print(("PASS " if not fails else "FAIL ") + f"{fname} | {q} | {o['status'][:120]!r}", flush=True)
        elif "error" not in o:
            for q, checks in qs:
                nd = len(downloads); ne = len(errs)
                try: r = ask(p, q, 100000 if COND == "slow" else 70000)
                except Exception as e: r = {"timeout": True, "text": "", "secs": 0, "froze": str(e)[:80]}
                a = r.get("text", ""); fails = ["page froze or button stuck"] if r.get("froze") else []
                if r.get("timeout"): fails.append(f"no answer after {r['secs']} s")
                if not a.strip(): fails.append("empty answer")
                for pat, why in BAD:
                    if re.search(pat, a): fails.append(why)
                if re.search(r"Closest passages", a) and len(a) < 600: fails.append("only passages, no real answer")
                for ck in checks:
                    if ck == CHART:
                        if not r.get("charts"): fails.append("no chart drawn")
                    elif not ck(a): fails.append("expected content missing")
                if "Excel" in q and len(downloads) == nd and not re.search(r"xlsx|download", a, re.I): fails.append("no Excel file given")
                if len(errs) > ne: fails.append("page error: " + errs[-1][:120])
                if DEV == "phone":
                    if r.get("wide"): fails.append("page scrolls sideways")
                    if r.get("over"): fails.append("content past screen edge: " + ",".join(r["over"]))
                    if r.get("composer") is False: fails.append("question box off screen")
                rec["asks"].append({"q": q, "secs": r["secs"], "charts": r.get("charts"), "fails": fails, "text": a[:1500]})
                print(("PASS " if not fails else "FAIL ") + f"{fname} | {q} | {r['secs']}s | {fails} | {a[:160]!r}", flush=True)
        out.append(rec); c.close()
    b.close()
os.makedirs("results", exist_ok=True); json.dump(out, open(f"results/{COND}_{DEV}.json", "w"), indent=1)
n = sum(len(r["asks"]) for r in out); f = sum(1 for r in out for a in r["asks"] if a["fails"])
print(f"DONE {COND} {DEV}: {n - f} of {n} passed")
MIN = float(os.environ.get("EVAL_MIN", "0.9"))
raise SystemExit(0 if n and (n - f) / n >= MIN else 1)
