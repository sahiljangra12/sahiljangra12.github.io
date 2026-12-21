"""When a file opens, the AI reads it first and says what it is ("About this file"): an insurance policy names the insurer,
what it covers, limits and exclusions; a table says what one row is and what it covers. The cloud AI is a stand-in here.
Run by run.sh (the site on 8766)."""
import os, sys, tempfile, docx
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

POLICY = ("Northwind Mutual Insurance Company\nHome Insurance Policy NW-HO-55120\nPolicyholder: Priya Raman, 12 Elm Street, Baltimore MD\n"
          "Policy period: 1 January 2027 to 31 December 2027\n\nSection 1. What is covered\nThe dwelling is covered for fire, lightning, windstorm and theft up to $350,000. "
          "Personal property is covered up to $120,000.\n\nSection 2. Deductible\nA deductible of $1,000 applies to each claim.\n\n"
          "Section 3. Exclusions\nFlood, earthquake and wear and tear are not covered.\n").encode()
tmp = tempfile.mkdtemp(); DOCX = os.path.join(tmp, "home_policy.docx"); d = docx.Document()
for line in POLICY.decode().split("\n"):
    if line.strip(): d.add_paragraph(line)
d.save(DOCX)
CSV = ("claim_id,policy_type,state,claim_amount,claim_date\n" + "".join(f"C{i:03d},{['auto','home','life'][i % 3]},{['MD','VA','PA'][i % 3]},{500 + i * 37},2026-{1 + i % 12:02d}-15\n" for i in range(36))).encode()
sent = []
def cloud(r):
    if r.request.method == "GET":
        return r.fulfill(json=dict(ok=True, ai=True, file_chat=True, free=["Groq"], left=dict(day=0, month=0)), headers={"access-control-allow-origin": "*"})
    body = r.request.post_data_json; sent.append(body)
    q = str(body.get("messages", [{}])[0].get("content", ""))
    text = ("**What it is:** A home insurance policy from **Northwind Mutual Insurance Company** (policy NW-HO-55120) for Priya Raman, 1 January to 31 December 2027.\n\n"
            "**Covers:** the dwelling up to $350,000 and personal property up to $120,000 (Section 1). **Deductible:** $1,000 per claim (Section 2). "
            "**Not covered:** flood, earthquake, wear and tear (Section 3).") if "document" in q else \
           ("**What it is:** insurance claims, one row per claim, across auto, home and life policies in MD, VA and PA during 2026. "
            "**Key measure:** claim_amount in dollars. **Quality:** no missing values.")
    r.fulfill(json=dict(ok=True, provider="Groq", content=[{"type": "text", "text": text}], stop_reason="end_turn"), headers={"access-control-allow-origin": "*"})

with sync_playwright() as pw:
    b = pw.chromium.launch()
    c, p, errs = make(b, public=True); c.route("https://open-data-ai.netlify.app/api/data-ai", cloud)
    p.goto(BASE)
    p.set_input_files("#file", DOCX)
    p.wait_for_function("() => document.querySelector('.about-file .aitext strong')", timeout=60000)
    about = p.locator(".about-file").inner_text()
    check("document: an 'About this file' card appears by itself, before any question", "about this file" in about.lower() and p.locator("#fc-thread .msg.user").count() == 0, about[:160])
    check("document: it says which company and what the policy covers", "Northwind Mutual" in about and "$350,000" in about and "flood" in about, about[:300])
    q = sent[-1] if sent else {}
    check("document: the AI was asked to explain the document (issuer, coverage, exclusions)", "who issued it" in str(q.get("messages")) and q.get("file", {}).get("kind") == "document", str(q)[:200])
    check("document: no footer naming the model", "Groq ·" not in p.locator("#fc-thread").inner_text() and "Written by an AI" not in p.locator("#fc-thread").inner_text())
    n = len(sent)
    p.fill("#fc-q", "what is the deductible?"); p.click("#fc-go")
    p.wait_for_function("() => document.querySelectorAll('#fc-thread .msg.ai').length >= 2 && document.querySelector('#fc-go').dataset.state === 'send'", timeout=60000)
    later = sent[n:]
    check("document: the first question already knows what the file is", any("What is this file?" in str(x.get("messages")) for x in later) or not later, str(later[:1])[:200])

    p.goto(BASE)
    p.set_input_files("#file", {"name": "claims.csv", "mimeType": "text/csv", "buffer": CSV})
    p.wait_for_function("() => document.querySelector('.about-file .aitext strong')", timeout=60000)
    about = p.locator(".about-file").inner_text()
    check("table: the card says what one row is and what the data covers", "one row per claim" in about and "claim_amount" in about, about[:200])
    q = sent[-1]
    check("table: only column summaries were sent, never the rows", q.get("file", {}).get("kind") == "table" and "C007" not in str(q), str(q)[:160])
    check("table: the dataset preview still shows", p.locator(".dataset-start").count() == 1)
    check("no page errors", not errs, errs[:3])
    b.close()
print(f"{sum(res)} of {len(res)} passed")
raise SystemExit(0 if all(res) else 1)
