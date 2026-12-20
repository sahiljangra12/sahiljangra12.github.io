"""The on-device model in a browser without WebGPU: wllama (llama.cpp in WebAssembly) runs a GGUF copy on the processor.

Uses the real wllama engine from vendor/wllama/ and a tiny Qwen2-shaped GGUF (make_tiny_gguf.py) served in place of the
published file, so nothing is downloaded from Hugging Face. Checks that the studio offers only models that have a GGUF
copy, loads it on the processor, answers through it (the tiny model writes nonsense, so the studio must stay safe), can
stop it, finds it in the browser's storage after a reload, and that nothing but the model file is fetched from outside.
Run by run.sh (the site on 8766)."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from lib import BASE, make, check, res, shot
import make_tiny_gguf

tmp = tempfile.mkdtemp()
TINY = os.path.join(tmp, "tiny.gguf"); make_tiny_gguf.main(TINY); TINY_BYTES = open(TINY, "rb").read()
CSV = os.path.join(tmp, "shops.csv")
open(CSV, "w").write("date,region,units,sales\n" + "\n".join(f"2024-{1 + i % 12:02d}-01,{['North', 'South'][i % 2]},{5 + i % 9},{100 + i}" for i in range(60)) + "\n")

GGUF_URL = "https://huggingface.co/sahiljangra12/sahil-lab-data-ai-1.5b/resolve/v202612190000/sahil-lab-data-ai-1.5b-q4_k_m.gguf"
SKILLS = {"stat": ("Single figures", True), "count": ("Counting rows", True), "chart": ("Charts", False)}
def card(gguf):
    m = {"key": "1.5b", "label": "Sahil Lab Data AI 1.5B", "base": "Qwen/Qwen2.5-1.5B-Instruct", "licence": "Apache 2.0", "webllm_base": "Qwen2.5-1.5B-Instruct-q4f16_1-MLC",
         "download": "about 1 GB", "memory": "about 2 GB of graphics memory", "version": "v202612190000", "trained": "2026-12-19", "model_id": "Sahil-Lab-Data-AI-1.5B-v202612190000-q4f16_1-MLC",
         "model_url": "https://huggingface.co/sahiljangra12/sahil-lab-data-ai-1.5b/resolve/v202612190000/", "published": True,
         "exam": {"tests": 900, "accuracy": 0.99, "base_accuracy": 0.01}, "skills": {k: {"name": n, "tests": 100, "accuracy": 0.99 if g else 0.5, "graduated": g} for k, (n, g) in SKILLS.items()},
         "graduated": [k for k, (_, g) in SKILLS.items() if g]}
    if gguf: m.update(gguf_url=GGUF_URL, gguf_download="about 1.1 GB", gguf_quant="q4_k_m")
    return {"name": "Sahil Lab Data AI", "models": [m]}

NO_GPU = "Object.defineProperty(Navigator.prototype, 'gpu', { get() { return undefined; }, configurable: true });"
fetched = []
def serve_gguf(route):
    fetched.append(route.request.url)
    route.fulfill(status=200, body=TINY_BYTES, headers={"content-type": "application/octet-stream", "access-control-allow-origin": "*", "content-length": str(len(TINY_BYTES)), "etag": '"tiny1"'})

def setup(c, gguf=True):
    c.add_init_script(NO_GPU)
    c.route("**/model/scorecard.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(card(gguf))))
    c.route("https://huggingface.co/**", serve_gguf)

def opn(p):
    p.set_input_files("#file", CSV)
    p.wait_for_function("() => document.querySelector('#fc-file').textContent === 'shops.csv' && document.querySelector('#filechat').classList.contains('has-file')", timeout=30000)

def fask(p, q):
    n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", q); p.click("#fc-go")
    p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=120000)
    return p.locator("#fc-thread .msg.ai").last

with sync_playwright() as pw:
    b = pw.chromium.launch()
    c, p, errs = make(b, public=True); setup(c)
    outside = []
    p.on("request", lambda r: outside.append(r.url) if not r.url.startswith(BASE) and not r.url.startswith(("data:", "blob:")) and "huggingface.co" not in r.url else None)
    p.goto(BASE)
    p.wait_for_function("() => typeof OWN !== 'undefined' && OWN.S.installed && LOCAL.S.mode", timeout=20000)
    check("no WebGPU: the studio knows to use the processor", p.evaluate("LOCAL.S.mode") == "cpu")
    ids = p.evaluate("LOCAL.MODELS.map(m => m.id)")
    check("no WebGPU: only models with a GGUF copy are offered (Phi-3.5 is not)", ids[0].startswith("Sahil-Lab-Data-AI") and not any("Phi" in i for i in ids) and len(ids) == 3, ids)
    check("no WebGPU: sizes are the GGUF's, and it says it runs on the processor", p.evaluate("LOCAL.MODELS[0].size") == "about 1.1 GB" and "processor" in p.evaluate("LOCAL.MODELS[0].memory"), p.evaluate("LOCAL.MODELS[0]"))
    opn(p); p.click("#device-options summary")
    check("no WebGPU: Sahil Lab Data AI is offered with its exam", p.locator("#fc-device").is_visible() and "Sahil Lab Data AI 1.5B" in p.inner_text("#fc-model") and "1.1 GB" in p.inner_text("#fc-device-go"), p.inner_text("#fc-device"))
    p.click("#fc-device-go")
    p.wait_for_function("() => LOCAL.ready()", timeout=60000)
    check("the model loads on the processor with wllama, from its GGUF address", p.evaluate("LOCAL.S.backend") == "cpu" and fetched and fetched[0] == GGUF_URL, (p.evaluate("LOCAL.S.backend"), fetched[:2]))
    out = p.evaluate("""async () => { const st = await LOCAL.S.engine.chat.completions.create({ messages: [{ role: 'user', content: 'hello' }], max_tokens: 16, temperature: 0 }); let s = '', n = 0; for await (const ch of st) { n++; s += (ch.choices[0].delta && ch.choices[0].delta.content) || ''; } return { n, s }; }""")
    check("it streams an answer, piece by piece", out["n"] >= 8 and len(out["s"]) > 0, out)
    stopped = p.evaluate("""async () => { const t0 = performance.now(); const st = await LOCAL.S.engine.chat.completions.create({ messages: [{ role: 'user', content: 'go on' }], max_tokens: 400 }); let n = 0; for await (const ch of st) { if (++n === 3) LOCAL.S.engine.interruptGenerate(); } return { n, ms: performance.now() - t0 }; }""")
    check("Stop ends it at once", stopped["n"] <= 5, stopped)
    t = fask(p, "What is the total sales?")
    check("a question still gets a safe answer (the tiny model's nonsense is never shown as a figure)", ("7,770" in t.inner_text() or "7770" in t.inner_text()) and ("could not back" in t.inner_text() or "Read straight from your file" in t.inner_text()), t.inner_text()[:300])   # exact questions are computed before any model is asked
    shot(p, "cpu-model.png")
    check("nothing else left the site", not outside, outside[:4])
    check("no page errors", not errs, errs[:3])
    # ---- the next visit: found in the browser's storage, turned on again without downloading
    n_fetch = len(fetched)
    p.reload(); p.wait_for_function("() => typeof OWN !== 'undefined' && OWN.S.installed && LOCAL.S.mode", timeout=20000)
    check("after a reload, the model is found in this browser's storage", p.evaluate(f"LOCAL.cached('{card(True)['models'][0]['model_id']}')") is True)
    opn(p); p.wait_for_function("() => LOCAL.ready()", timeout=60000)
    check("and turned on again without downloading it twice", p.evaluate("LOCAL.S.backend") == "cpu" and len(fetched) == n_fetch, (len(fetched), n_fetch))
    c.close()

    # ---- a published version without a GGUF copy is not offered where it cannot run
    c, p, errs = make(b, public=True); setup(c, gguf=False); p.goto(BASE)
    p.wait_for_function("() => typeof OWN !== 'undefined' && OWN.S.installed && LOCAL.S.mode", timeout=20000)
    opn(p)
    check("no GGUF copy yet: the own model is not offered on the processor, and nothing breaks", not any("Sahil-Lab" in i for i in p.evaluate("LOCAL.MODELS.map(m => m.id)")) and p.locator("#fc-device").is_hidden())
    t = fask(p, "What is the total sales?")
    check("the built-in reader still answers", "7,770" in t.inner_text() or "7770" in t.inner_text(), t.inner_text()[:200])
    check("no page errors (no GGUF copy)", not errs, errs[:3])
    c.close(); b.close()
print(f"{sum(res)} of {len(res)} passed")
raise SystemExit(0 if all(res) else 1)
