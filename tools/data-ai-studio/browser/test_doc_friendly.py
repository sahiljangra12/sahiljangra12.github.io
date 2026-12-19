"""A document chat with no AI still talks like a helpful person: greetings get a greeting, a summary is the document's own
key sentences (not a word count), dates and amounts are listed with their sentences, a letter gets questions that suit a
letter, and a question it cannot find says so kindly and offers what it can do."""
import os, tempfile
from docx import Document
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res

tmp = tempfile.mkdtemp(); F = os.path.join(tmp, "Offer Letter.docx"); d = Document()
for t in ["Ms. Priya Raman", "March 3, 2026", "Dear Ms. Raman,",
          "On behalf of the Department of Civil Engineering at Northfield University, I am pleased to offer you employment as a Graduate Research Assistant under the supervision of Professor Lena Ortiz.",
          "Your appointment will be an hourly position at a rate of $24.50 per hour, for up to 20 hours per week. The appointment begins on April 1, 2026 and ends on December 18, 2026.",
          "Your duties will include collecting field data, cleaning survey records and preparing figures for reports.",
          "Please sign and return this letter by March 15, 2026 to confirm that you accept this offer. You must also complete the online onboarding forms before your start date.",
          "We look forward to working with you.", "Sincerely,", "Daniel Hsu", "Department Administrator"]: d.add_paragraph(t)
d.save(F)
PAPER = os.path.join(tmp, "study.txt")
open(PAPER, "w").write("Abstract\nWe study street trees and summer heat in 30 neighbourhoods.\n\nMethods\nWe measured air temperature at 2 pm on 60 days. " * 3 + "\n\nResults\nCanopy lowered temperature by 1.2 degrees on average. Discussion follows.\n\nReferences\nSmith et al. 2019.")

def ask(p, q):
    n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", q); p.click("#fc-go")
    p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=60000)
    return p.locator("#fc-thread .msg.ai").last.inner_text()
with sync_playwright() as pw:
    b = pw.chromium.launch(); c, p, errs = make(b, public=True)
    p.goto(BASE); p.set_input_files("#file", F)
    p.wait_for_function("() => document.querySelector('#fc-file').textContent === 'Offer Letter.docx' && document.querySelectorAll('#fc-thread .msg').length >= 1", timeout=30000)
    hello = p.inner_text("#fc-thread .msg.ai >> nth=0")
    check("a letter is greeted as a letter, with questions that suit one", "a letter" in hello and "Who is it from and to?" in hello and "main findings" not in hello and "methods" not in hello, hello[:300])
    a = ask(p, "How are you doing")
    check("'How are you doing' gets a friendly reply, not a search", "doing well" in a and "No passage" not in a and "could not find" not in a, a[:200])
    a = ask(p, "hi"); check("'hi' gets a greeting", a.strip().split("\n")[-1] != "" and "Hi!" in a, a[:120])
    a = ask(p, "Summarise this letter")
    check("summary: the letter's key sentences, who it is from and to", "pleased to offer you employment" in a and "From: Daniel Hsu" in a and "To: Ms. Raman" in a and "Words it uses most" not in a, a[:500])
    a = ask(p, "List the key dates and amounts")
    check("key numbers: each with its sentence", all(x in a for x in ["$24.50 per hour", "20 hours per week", "April 1, 2026", "December 18, 2026", "March 15, 2026"]), a[:500])
    a = ask(p, "What do I need to do?")
    check("what to do: the sentences that ask for something", "sign and return this letter" in a and "onboarding forms" in a, a[:300])
    a = ask(p, "What does it say about duties?")
    check("a topic question shows the matching passage", "collecting field data" in a and "Here is the gist" not in a, a[:300])
    p.wait_for_function("() => typeof Embed !== 'undefined' && Embed.state() === 'ready'", timeout=120000)
    close = p.evaluate("""async () => { const S = ["The cat sat on the mat.", "Stock markets fell sharply today.", "A kitten is resting on the rug."]; const v = (await Embed.vectors(S)).vectors, dot = (a, b) => { let s = 0; for (let j = 0; j < 384; j++) s += v[a * 384 + j] * v[b * 384 + j]; return s; }; return [dot(0, 2), dot(0, 1)]; }""")
    check("meaning search model: sentences that mean the same are close, unrelated ones are not", close[0] > 0.5 and close[1] < 0.2, close)
    a = ask(p, "What is the pay?")
    check("meaning search: 'pay' finds the hourly rate though the letter never says pay", "$24.50 per hour" in a and "could not find" not in a, a[:300])
    a = ask(p, "How much will I be paid?")
    check("meaning search: a question with none of the letter's words finds the right sentence", "$24.50 per hour" in a and "could not find" not in a, a[:300])
    a = ask(p, "When does the job start and finish?")
    check("meaning search: start and end dates", "April 1, 2026" in a, a[:300])
    a = ask(p, "purple elephants")
    check("not found: says so kindly and offers what it can do", "could not find that" in a and "Summarise this letter" in a, a[:300])
    a = ask(p, "thanks"); check("'thanks' gets a reply", "welcome" in a.lower(), a[:100])

    p.click("#new-chat") if p.locator("#new-chat").count() else p.reload()
    p.set_input_files("#file", PAPER)
    p.wait_for_function("() => document.querySelector('#fc-file').textContent === 'study.txt' && document.querySelectorAll('#fc-thread .msg').length >= 1", timeout=30000)
    hello = p.locator("#fc-thread .msg.ai").last.inner_text()
    check("a paper still gets findings and methods", "main findings" in hello and "methods" in hello, hello[:300])
    check("no page errors", not errs, errs[:3])
    b.close()
import sys; print(f"{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
