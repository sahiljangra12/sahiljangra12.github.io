"""Sahil Lab Data AI (own-model.js) in a real browser, with a stand-in WebLLM engine and a made-up scorecard.

Checks that the studio offers the published model in Data AI mode with its exam, loads it from its own address with
WebLLM's program for the base model, answers the kinds of question it graduated in on the device (nothing sent to the
service), sends the rest to the hosted AI, and falls back to the hosted AI when the model's figures do not check out.
Run by run.sh after test_studio.py (the site on 8766, the stand-in service on 8767)."""
import json, os, sys, tempfile, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from lib import *

tmp = tempfile.mkdtemp()
random.seed(4)
rows = []
for i in range(120):
    region = ["North", "South", "East", "West"][i % 4]; units = random.randint(5, 60)
    sales = round(units * {"North": 12, "South": 8, "East": 10, "West": 6}[region] + random.uniform(-20, 20), 2)
    rows.append(f"2024-{1 + i % 12:02d}-{1 + i % 27:02d},{region},{units},{sales},Shop {i}")
CSV = os.path.join(tmp, "shops.csv"); open(CSV, "w").write("date,region,units,sales,shop\n" + "\n".join(rows) + "\n")

SKILLS = {"stat": ("Single figures (total, average, median, lowest, highest)", True), "group_stat": ("Figures by group", True), "count": ("Counting rows", True),
          "relationship": ("Is one column related to another", False), "chart": ("Charts", False)}
CARD = {"name": "Sahil Lab Data AI", "models": [{
    "key": "1.5b", "label": "Sahil Lab Data AI 1.5B", "base": "Qwen/Qwen2.5-1.5B-Instruct", "licence": "Apache 2.0", "webllm_base": "Qwen2.5-1.5B-Instruct-q4f16_1-MLC",
    "download": "about 1 GB", "memory": "about 2 GB of graphics memory", "version": "v202612150700", "trained": "2026-12-15", "model_id": "Sahil-Lab-Data-AI-1.5B-v202612150700-q4f16_1-MLC",
    "model_url": "https://huggingface.co/sahillab/sahil-lab-data-ai-1.5b/resolve/v202612150700/", "published": True,
    "exam": {"tests": 900, "accuracy": 0.93, "base_accuracy": 0.41, "new_kinds_of_table": 0.9},
    "skills": {k: {"name": n, "tests": 100, "accuracy": 0.95 if g else 0.7, "base_accuracy": 0.4, "graduated": g} for k, (n, g) in SKILLS.items()},
    "graduated": [k for k, (_, g) in SKILLS.items() if g]}]}

# A stand-in for WebLLM: answers like a trained model would, from the CALL and RESULT lines. "Total sales" is answered
# with a wrong figure on purpose, to see the studio fall back to the hosted AI.
STAND_IN = r"""
Object.defineProperty(navigator, "gpu", { value: {}, configurable: true });
window.__engines = [];
window.WEBLLM_STAND_IN = {
  cached: false,
  prebuiltAppConfig: { model_list: [{ model: "https://huggingface.co/mlc-ai/Qwen2.5-1.5B-Instruct-q4f16_1-MLC", model_id: "Qwen2.5-1.5B-Instruct-q4f16_1-MLC", model_lib: "https://example.org/Qwen2-1.5B-Instruct-q4f16_1_cs1k-webgpu.wasm", vram_required_MB: 1629.75, low_resource_required: true }] },
  async CreateMLCEngine(id, cfg) {
    if (cfg && cfg.initProgressCallback) { cfg.initProgressCallback({ progress: 0.5, text: "Fetching" }); cfg.initProgressCallback({ progress: 1, text: "Ready" }); }
    const engine = { id, cfg, calls: 0, unload: async () => {}, interruptGenerate() {},
      chat: { completions: { create: async ({ messages }) => {
        engine.calls++;
        const last = messages[messages.length - 1].content, q = ([...messages].reverse().find(m => m.role === "user" && !/^(RESULT|These figures|You gave)/.test(m.content)) || {}).content || "";
        let out;
        if (!last.startsWith("RESULT") && !last.startsWith("These figures")) {
          const lower = last.toLowerCase();
          out = lower.includes("by region") ? 'CALL {"tool":"aggregate","args":{"stat":"mean","measure":"sales","group_by":"region"}}'
              : lower.includes("how many") ? 'CALL {"tool":"aggregate","args":{"stat":"count"}}'
              : 'CALL {"tool":"aggregate","args":{"stat":"sum","measure":"sales"}}';
        } else {
          const rs = messages.filter(m => m.role === "user" && m.content.startsWith("RESULT")).map(m => JSON.parse(m.content.slice(7).split("\n")[0]));
          const r = rs[rs.length - 1];
          if (/total sales/i.test(q)) out = "The total of sales is **123456.78**.";
          else if (r.groups) out = `**${r.groups[0].group}** has the highest average sales, at **${r.groups[0].value}**.`;
          else out = `The table has **${r.value}** rows.`;
        }
        return (async function* () { yield { choices: [{ delta: { content: out } }] }; })();
      } } } };
    window.__engines.push(engine); return engine;
  },
  async hasModelInCache() { return false; }
};
"""


def setup(c, card):
    c.add_init_script(STAND_IN)
    c.route("**/model/scorecard.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(card)))


def opn(p, path, offer=True):
    p.set_input_files("#file", path)
    p.wait_for_function("n => document.querySelector('#fc-file').textContent === n && document.querySelector('#filechat').classList.contains('has-file')", arg=os.path.basename(path), timeout=30000)
    if offer:
        p.click("#device-options summary")


def fask(p, q):
    n = p.locator("#fc-thread .msg.ai").count(); p.fill("#fc-q", q); p.click("#fc-go")
    p.wait_for_function("n => document.querySelectorAll('#fc-thread .msg.ai').length > n && !document.querySelector('#fc-thread .thinking') && document.querySelector('#fc-go').dataset.state === 'send'", arg=n, timeout=30000)
    return p.locator("#fc-thread .msg.ai").last


def posts():
    return len([x for x in mlog() if x.get("question") is not None])


with sync_playwright() as pw:
    b = pw.chromium.launch()
    # ---- a published model with an exam
    c, p, errs = make(b); setup(c, CARD); p.goto(BASE)
    p.wait_for_function("() => typeof OWN !== 'undefined' && OWN.S.card && OWN.S.installed", timeout=15000)
    check("own model: the published version is added to the on-device models, first", p.evaluate("LOCAL.MODELS[0].id") == CARD["models"][0]["model_id"] and p.evaluate("LOCAL.MODELS[0].own") is True)
    opn(p, CSV)
    box = p.locator("#fc-device")
    check("own model: in Data AI mode the panel offers Sahil Lab Data AI", box.is_visible() and "own" in (box.get_attribute("class") or "") and p.locator("#fc-model option").count() == 1 and "Sahil Lab Data AI 1.5B" in p.inner_text("#fc-model"), p.inner_text("#fc-device"))
    check("own model: its exam is shown, with what it answers and what still goes to the hosted AI",
          "Passed 93%" in p.inner_text("#fc-own") and "before training: 41%" in p.inner_text("#fc-own") and p.locator("#fc-own .own-skills.yes li").count() == 3 and p.locator("#fc-own .own-skills.not li").count() == 2, p.inner_text("#fc-own"))
    check("own model: 'Not now' is offered", p.locator("#fc-device-later").is_visible())
    shot(p, "own-offer.png")
    p.click("#fc-device-go")
    p.wait_for_function("() => window.__engines.length === 1 && LOCAL.ready()", timeout=15000)
    cfg = p.evaluate("(() => { const e = window.__engines[0]; return { id: e.id, list: e.cfg.appConfig.model_list } })()")
    check("own model: loaded from its own address with WebLLM's program for the base model",
          cfg["id"] == CARD["models"][0]["model_id"] and len(cfg["list"]) == 1 and cfg["list"][0]["model"] == CARD["models"][0]["model_url"] and cfg["list"][0]["model_lib"].endswith("Qwen2-1.5B-Instruct-q4f16_1_cs1k-webgpu.wasm"), cfg)
    p.wait_for_function("() => /is on/.test(document.querySelector('#fc-device-note').textContent)", timeout=5000)
    check("own model: once on, the panel says so and the badge names it", "Sahil Lab Data AI 1.5B is on" in p.inner_text("#fc-device-note") and not p.locator("#fc-device-go").is_visible())
    p.wait_for_function("() => /Sahil Lab Data AI/.test(document.querySelector('#fc-state').textContent)", timeout=8000)
    shot(p, "own-on.png")
    n0 = posts()
    t = fask(p, "What is the average sales by region?")
    check("own model: a graduated question is answered on the device, nothing sent", "North" in t.inner_text() and "Sahil Lab Data AI" in t.inner_text() and posts() == n0, t.inner_text()[:300])
    t = fask(p, "How many rows are there?")
    check("own model: counting, on the device", "120" in t.inner_text() and posts() == n0, t.inner_text()[:200])
    t = fask(p, "Is sales related to units?")
    check("own model: a question it has not graduated in goes to the hosted AI", posts() > n0 and "Sahil Lab Data AI" not in t.inner_text() and "correlation" in t.inner_text(), t.inner_text()[:300])
    e0 = p.evaluate("window.__engines[0].calls"); n1 = posts()
    t = fask(p, "Total sales")
    check("own model: when its figures do not check out, the hosted AI answers instead and says so",
          p.evaluate("window.__engines[0].calls") > e0 and posts() > n1 and "could not back every figure" in t.inner_text() and "123456.78" not in t.inner_text(), t.inner_text()[:300])
    p.click("#m-research")
    e1 = p.evaluate("window.__engines[0].calls")
    fask(p, "What is the average sales by region?")
    check("own model: with Research on, the hosted AI answers", p.evaluate("window.__engines[0].calls") == e1)
    p.click("#m-research")
    check("no page errors (own model)", not errs, errs[:3]); c.close()

    # ---- 'Not now' is remembered for this version
    c, p, errs = make(b); setup(c, CARD); p.goto(BASE); opn(p, CSV)
    p.wait_for_selector("#fc-device-later", state="visible", timeout=10000); p.click("#fc-device-later")
    check("own model: 'Not now' hides the offer", p.locator("#fc-device").is_hidden())
    p.reload(); opn(p, CSV, offer=False); p.wait_for_timeout(800)
    check("own model: and it stays hidden after a reload", p.locator("#fc-device").is_hidden())
    p.select_option("#fc-brain", "local")
    check("own model: still listed under 'On this device'", p.locator("#fc-device").is_visible() and p.locator("#fc-model option").first.inner_text().startswith("Sahil Lab Data AI") and p.locator("#fc-model option").count() >= 3)
    p.select_option("#fc-brain", "auto"); c.close()

    # ---- no published model yet: nothing is offered, and Data AI works as before
    c, p, errs = make(b); setup(c, {"name": "Sahil Lab Data AI", "models": []}); p.goto(BASE); opn(p, CSV, offer=False); p.wait_for_timeout(800)
    check("no published model: nothing is offered in Data AI mode", p.locator("#fc-device").is_hidden())
    t = fask(p, "What is the average sales by region?")
    check("no published model: the hosted AI answers", "North" in t.inner_text() and "Sahil Lab Data AI" not in t.inner_text())
    check("no page errors (no model)", not errs, errs[:3]); c.close()

    # ---- the public studio (no hosted AI): the offer is still there, and the model answers what it graduated in
    c, p, errs = make(b, public=True); setup(c, CARD); p.goto(BASE); opn(p, CSV)
    p.wait_for_selector("#fc-device", state="visible", timeout=10000)
    check("public: Sahil Lab Data AI is offered for a table", p.locator("#fc-model option").count() == 1 and "Sahil Lab Data AI 1.5B" in p.inner_text("#fc-model") and "built-in reader" in p.inner_text("#fc-device-note"), p.inner_text("#fc-device"))
    shot(p, "own-public-offer.png")
    p.click("#fc-device-go"); p.wait_for_function("() => window.__engines.length === 1 && LOCAL.ready()", timeout=15000)
    p.wait_for_function("() => /Sahil Lab Data AI/.test(document.querySelector('#fc-state').textContent)", timeout=8000)
    check("public: once on, the panel steps aside and the top bar names the model", p.locator("#fc-device").is_hidden() and "Sahil Lab Data AI" in p.inner_text("#fc-state"))
    t = fask(p, "What is the average sales by region?")
    check("public: a graduated question is answered by Sahil Lab Data AI on the device", "North" in t.inner_text() and "Sahil Lab Data AI" in t.inner_text(), t.inner_text()[:300])
    t = fask(p, "Where do shops make more money on average, by region?")
    check("public: a loosely worded question the reader would miss is answered by the model", "North" in t.inner_text() and "highest average sales" in t.inner_text(), t.inner_text()[:300])
    e0 = p.evaluate("window.__engines[0].calls")
    t = fask(p, "Is sales related to units?")
    check("public: anything else is answered by the built-in reader, not the model", p.evaluate("window.__engines[0].calls") == e0 and "Sahil Lab Data AI" not in t.inner_text() and "sales" in t.inner_text(), t.inner_text()[:200])
    t = fask(p, "Total sales")
    check("public: when the model's figures do not check out, the reader answers from the file and says so",
          "could not back every figure" in t.inner_text() and "123456.78" not in t.inner_text() and "sales" in t.inner_text().lower(), t.inner_text()[:300])
    shot(p, "own-public-on.png")
    check("no page errors (public)", not errs, errs[:3]); c.close()

    # ---- a returning visitor: the model saved in the browser turns itself on
    c, p, errs = make(b, public=True); setup(c, CARD); c.add_init_script("window.WEBLLM_STAND_IN.cached = true; window.WEBLLM_STAND_IN.hasModelInCache = async () => true;")
    p.goto(BASE); opn(p, CSV, offer=False)
    p.wait_for_function("() => window.__engines.length === 1 && LOCAL.ready()", timeout=15000)
    check("public: a model downloaded on an earlier visit turns itself on", p.evaluate("LOCAL.S.model") == CARD["models"][0]["model_id"])
    c.close()

    # ---- the size that fits the device: the small model on a phone, the middle one on a computer
    two = json.loads(json.dumps(CARD)); small = json.loads(json.dumps(CARD["models"][0]))
    small.update(key="0.5b", label="Sahil Lab Data AI 0.5B", webllm_base="Qwen2.5-0.5B-Instruct-q4f16_1-MLC", download="about 300 MB", model_id="Sahil-Lab-Data-AI-0.5B-v1-q4f16_1-MLC")
    two["models"].append(small)
    STAND_05 = "window.WEBLLM_STAND_IN.prebuiltAppConfig.model_list.push({ model: 'https://huggingface.co/mlc-ai/Qwen2.5-0.5B-Instruct-q4f16_1-MLC', model_id: 'Qwen2.5-0.5B-Instruct-q4f16_1-MLC', model_lib: 'https://example.org/Qwen2-0.5B-Instruct-q4f16_1_cs1k-webgpu.wasm', vram_required_MB: 944, low_resource_required: true });"
    for vp, want in (((390, 844), "0.5B"), ((1280, 900), "1.5B")):
        c, p, errs = make(b, vp=vp, public=True); setup(c, two); c.add_init_script(STAND_05); p.goto(BASE); opn(p, CSV)
        p.wait_for_selector("#fc-device", state="visible", timeout=10000)
        got = p.evaluate("document.querySelector('#fc-model').selectedOptions[0].textContent")
        check(f"public: {'a phone' if vp[0] < 500 else 'a computer'} gets the {want} model first", want in got, got)
        c.close()

    # ---- phone and light mode: the panel fits
    for name, vp, light in (("own-phone.png", (390, 844), False), ("own-light.png", (1280, 900), True)):
        c, p, errs = make(b, vp=vp, light=light); setup(c, CARD); p.goto(BASE); opn(p, CSV)
        p.wait_for_selector("#fc-own", state="visible", timeout=10000)
        over = p.evaluate("""() => { const box = document.querySelector('#fc-device').getBoundingClientRect(); return [...document.querySelectorAll('#fc-device *')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.right > box.right + 1 || r.left < box.left - 1); }).map(e => e.id || e.className || e.tagName).slice(0, 5); }""")
        check(f"own model: nothing spills out of the panel ({name})", not over, over)
        shot(p, name); c.close()
    b.close()

print(f"\n{sum(res)} of {len(res)} passed")
sys.exit(0 if all(res) else 1)
