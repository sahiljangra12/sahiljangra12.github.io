"""Test the actual public configuration. Record every off-site request."""
from playwright.sync_api import sync_playwright
from lib import BASE, WIKI_SEARCH, WIKI_PAGES
import json

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width":390,"height":844}, service_workers="block")
    outside, errors = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    def route(r):
        url = r.request.url
        if url.startswith(BASE):
            return r.continue_()
        outside.append(url)
        if url.startswith("https://en.wikipedia.org/"):
            return r.fulfill(content_type="application/json", headers={"access-control-allow-origin":"*"},
                             body=json.dumps(WIKI_SEARCH if "list=search" in url else WIKI_PAGES))
        r.abort()
    page.route("**/*", route)
    page.add_init_script("""window.WEBLLM_STAND_IN = {CreateMLCEngine:async()=>({
      chat:{completions:{create:async function*(){yield {choices:[{delta:{content:"A local reply."}}]}}}}
    })}; localStorage.setItem('studio-research','on'); localStorage.setItem('studio-cloud-auto','off')""")
    page.goto(BASE)
    page.click("#profile-skip")
    page.set_default_timeout(6500)
    def ask(q, expected):
        page.fill("#fc-q", q)
        page.click("#fc-go")
        page.wait_for_function("document.querySelector('#fc-go').dataset.state === 'send' && !document.querySelector('#fc-thread .thinking')")
        text = page.locator("#fc-thread .msg.ai").last.inner_text()
        assert expected.lower() in text.lower(), (q, text, errors)
        print("ok", q)
    page.click("#side-open")
    page.click("#privacy-open")
    page.uncheck("#keep-history")
    page.keyboard.press("Escape")
    page.click("#side-close")
    page.wait_for_selector("#side", state="hidden")
    ask("wiki: private note", "Research")
    assert not outside
    page.reload()
    assert not page.is_checked("#keep-history")
    assert page.evaluate("Chats.list().length") == 0
    page.click("#side-open")
    page.click("#privacy-open")
    page.check("#keep-history")
    page.keyboard.press("Escape")
    page.click("#side-new")
    page.wait_for_selector("#side", state="hidden")
    ask("Hi", "question")
    page.wait_for_function("Chats.list().length === 1")
    ask("45 is what percent of 90?", "50%")
    ask("1 hour to minutes", "60 minutes")
    ask("What is lasso regression?", "zero")
    ask("What is 15% of 240?", "36")
    ask("2 + 3 * (4 - 1)", "11")
    ask("What is the capital of India?", "New Delhi")
    ask("What is photosynthesis?", "carbon dioxide")
    ask("mean of 12, 18, 30", "20")
    ask("Write a sonnet", "Research")
    assert not outside, outside
    calls = []
    def cloud(r):
        calls.append(r.request.method)
        if r.request.method == "GET":
            r.fulfill(json=dict(ok=True, ai=True, site_search=True, file_chat=True, model="claude-test", left=dict(day=1, month=1)), headers={"access-control-allow-origin":"*"}); return
        body = r.request.post_data_json
        if str(body.get("messages", [{}])[0].get("content", "")).startswith("Before any questions"):   # the file overview ("About this file"), tested in test_about
            calls.pop(); r.fulfill(json=dict(ok=True, content=[{"type": "text", "text": "**What it is:** a small table."}], stop_reason="end_turn"), headers={"access-control-allow-origin":"*"}); return
        # general chat: agent mode with no file, the conversation only; memory notes stay on the device
        assert body["mode"] == "file" and body["file"]["kind"] == "none" and "brief" not in body["file"] and "memory" not in body["file"], body
        assert body["messages"][-1]["content"] == "Write a sonnet" and "private note" not in str(body)
        if sum(1 for c in calls if c == "POST") == 1:
            r.fulfill(json=dict(ok=True, content=[{"type": "text", "text": "In general, a cloud reply."}], stop_reason="end_turn"), headers={"access-control-allow-origin":"*"})
        else:
            r.fulfill(status=429, json=dict(ok=False, reason="budget", message="The AI allowance for now is used up."), headers={"access-control-allow-origin":"*"})
    page.route("https://open-data-ai.netlify.app/api/data-ai", cloud)
    def enable_cloud():
        page.click("#side-open")
        page.click("#privacy-open")
        page.check("#cloud-help")
        page.keyboard.press("Escape")
        page.click("#side-close")
        page.wait_for_selector("#side", state="hidden")
    enable_cloud()
    ask("what is a bayes rule", "posterior")
    assert not calls
    ask("Write a sonnet", "In general, a cloud reply")
    ask("Write a sonnet", "used up")
    assert calls == ["POST","POST"], calls
    page.reload()
    assert not page.is_checked("#cloud-help")
    page.click("#m-research")
    ask("Baltimore", "Maryland")
    assert len(outside)==2 and page.get_attribute("#m-research","aria-pressed")=="false", outside
    assert page.locator("#fc-brain").count()==0
    assert not page.is_visible("#fc-model")
    page.click("#side-open")
    page.click("#privacy-open")
    page.click("#writing-enable")
    page.wait_for_function("AI.local.ready()")
    page.keyboard.press("Escape")
    page.click("#side-close")
    page.wait_for_selector("#side",state="hidden")
    ask("Write a sonnet", "A local reply")
    page.evaluate("() => { AI.local.S.engine.chat.completions.create=async()=>{throw Error('unavailable')}; }")
    ask("Write a sonnet", "Research")
    ask("What is 12 times 3?", "36")
    page.set_input_files("#file", {"name":"private.csv","mimeType":"text/csv","buffer":b"city,units\nAustin,22\nMiami,33\nDenver,44\nSeattle,55\n"})
    page.wait_for_selector("#viewtabs")
    # no model picker in the public studio: the only thing ever offered is Sahil Lab's own model, once published
    assert not page.is_visible("#fc-device") or ("own" in (page.get_attribute("#fc-device","class") or "") and all(o.startswith("Sahil Lab Data AI") for o in page.locator("#fc-model option").all_inner_texts())), page.inner_text("#fc-device")
    ask("what is a bayes rule", "60%")
    ask("Explain Bayes’s theorem", "posterior")
    ask("What is linear regression?", "Regression")
    enable_cloud()
    ask("What is a hidden Markov model?", "Research")
    assert calls == ["POST","POST"], calls      # the allowance was reported used up: no further cloud requests for a while
    ask("How many rows are there?", "4 rows")
    ask("What is the average of units?", "38.5")
    page.set_input_files("#file", {"name":"runs.csv","mimeType":"text/csv","buffer":b"experiment,run\n2,1\n3,2\n4,3\n5,4\n"})
    page.wait_for_function("T && T.cols[0].name==='experiment'")
    ask("what is a bayes rule", "posterior")
    ask("How many rows are there?", "4 rows")
    assert len(outside)==2 and not errors, (outside, errors)
    browser.close()
    print("Local mode passed without hosted AI requests")

    browser = pw.chromium.launch()
    context = browser.new_context(service_workers="allow")
    page = context.new_page()
    page.goto(BASE)
    page.click("#profile-skip")
    page.evaluate("navigator.serviceWorker.ready.then(()=>true)")
    context.set_offline(True)
    page.reload()
    ask("What is 6 times 7?", "42")
    browser.close()
    print("First-visit offline reload passed")
