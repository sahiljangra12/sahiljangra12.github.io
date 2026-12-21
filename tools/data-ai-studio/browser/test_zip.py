"""Zip files open the right thing: the largest data file (not a README or a Mac __MACOSX copy), and a document or a
picture inside opens as a document, so the chat can explain it."""
import io, os, sys, tempfile, zipfile
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

D = tempfile.mkdtemp()
rows = "policy_id,insurer,plan,premium\n" + "".join(f"P{i},Acme Health,Gold,{300 + i}\n" for i in range(30))
with zipfile.ZipFile(f"{D}/mac_style.zip", "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("Insurance Data/claims.csv", rows); z.writestr("Insurance Data/.DS_Store", b"\0" * 200); z.writestr("__MACOSX/Insurance Data/._claims.csv", b"\0\5\26\7" + b"\0" * 300)
with zipfile.ZipFile(f"{D}/readme_first.zip", "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("README.txt", "Acme Health policy data, 2026.\nThis archive holds claims."); z.writestr("data/claims.csv", rows)
policy = "ACME HEALTH INSURANCE COMPANY\nGold Plan Policy 2026\n\nCoverage: hospital stays, outpatient care, prescriptions.\nDeductible: $1,500 per year.\nExclusions: cosmetic surgery; pre-existing conditions for 12 months.\nClaims: paid within 30 days, by cheque or transfer.\n"
with zipfile.ZipFile(f"{D}/policy.zip", "w") as z: z.writestr("Acme_Gold_Policy.txt", policy)
with zipfile.ZipFile(f"{D}/UPPER.ZIP", "w", zipfile.ZIP_DEFLATED) as z: z.writestr("Claims.CSV", rows)
try:
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(f"{D}/p.pdf"); y = 760
    for l in ["ACME HEALTH INSURANCE COMPANY", "Summary of Benefits and Coverage, 2026", "Annual deductible: $1,500 per person.", "Exclusions: cosmetic surgery."]: c.drawString(60, y, l); y -= 22
    c.save()
    with zipfile.ZipFile(f"{D}/pdf_inside.zip", "w") as z: z.write(f"{D}/p.pdf", "Acme SBC.pdf"); z.writestr("__MACOSX/._Acme SBC.pdf", b"\0" * 100)
except ImportError: pass

def opened(p, path):
    p.goto(BASE); p.wait_for_timeout(800); p.set_input_files("#file", path)
    p.wait_for_function("() => document.querySelectorAll('#fc-thread .msg.ai').length >= 1 || (document.querySelector('#status') && document.querySelector('#status').classList.contains('blocked') && !document.querySelector('#status').hidden)", timeout=90000)
    p.wait_for_timeout(600)
    return p.evaluate("() => ({kind: FileChat.S.kind, name: document.querySelector('#fc-file')?.textContent, cols: (typeof T!=='undefined'&&T)?T.cols.map(c=>c.name):[], n: (typeof T!=='undefined'&&T)?T.n:0, status: document.querySelector('#status')?.hidden ? '' : document.querySelector('#status')?.textContent})")

with sync_playwright() as pw:
    b = pw.chromium.launch(); c, p, errs = make(b, public=True)
    p.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}")
    r = opened(p, f"{D}/mac_style.zip"); check("a Mac zip opens the data, not the __MACOSX copy or .DS_Store", r["kind"] == "table" and r["n"] == 30 and "insurer" in r["cols"], r)
    r = opened(p, f"{D}/readme_first.zip"); check("a README beside the data is not opened as the table", r["kind"] == "table" and r["n"] == 30 and "premium" in r["cols"], r)
    r = opened(p, f"{D}/UPPER.ZIP"); check("upper-case .ZIP and .CSV open", r["kind"] == "table" and r["n"] == 30, r)
    r = opened(p, f"{D}/policy.zip"); check("a text policy inside a zip opens as a document", r["kind"] == "document" and r["name"] == "Acme_Gold_Policy.txt", r)
    if os.path.exists(f"{D}/pdf_inside.zip"):
        r = opened(p, f"{D}/pdf_inside.zip"); check("a PDF inside a zip opens as a document", r["kind"] == "document" and r["name"] == "Acme SBC.pdf", r)
    check("no page errors", not errs, errs[:3])
    b.close()
print(f"{sum(res)} of {len(res)} passed")
raise SystemExit(0 if all(res) else 1)
