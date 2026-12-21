"""Responsive workspace regression checks with a local CSV and no external requests."""
import os
from playwright.sync_api import sync_playwright
from lib import BASE

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(has_touch=True, viewport={"width":390, "height":844}, service_workers="block")
    page.route("https://**/*", lambda r: r.abort())
    page.goto(BASE)
    assert page.is_visible("#profile") and page.locator("#portraits input").count() == 6
    page.fill("#profile-name", "  Mira  ")
    page.click("#portraits label:nth-child(3)")
    page.select_option("#profession", label="Researcher")
    page.click("#profile-save")
    page.reload()
    assert not page.is_visible("#profile")
    hour = page.evaluate("new Date().getHours()")
    period = "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"
    assert page.inner_text(".greet") == f"Good {period}, Mira"
    page.click("#profile-open")
    assert page.input_value("#profession") == "Researcher"
    assert page.is_checked("#portraits label:nth-child(3) input")
    page.click("#profile-clear")
    page.reload()
    assert not page.is_visible("#profile") and "Mira" not in page.inner_text(".greet")
    # Home keeps examples available without filling the opening screen.
    # Home: one line saying any format is taken, three questions to try, and no sample-data link.
    assert page.locator("#try-sample").count() == 0 and "all analysed here" in page.inner_text("#quick-line")
    assert page.locator("#mode-cards .modecard:visible").count() == 4
    d0 = page.get_attribute(".studio-signature svg path", "d"); page.wait_for_timeout(400)
    assert page.get_attribute(".studio-signature svg path", "d") != d0, "the waves behind the logo should move"
    page.click("#analysis-settings")
    assert page.is_visible("#privacy-dialog") and not page.is_checked("#cloud-help")
    page.keyboard.press("Escape")
    page.click("#paste-btn")
    assert page.is_visible("#paste") and not page.is_visible("#quick")
    page.press("#paste", "Escape")
    assert page.is_visible("#quick") and not page.is_visible("#pastebox")
    page.click("#side-open")
    page.wait_for_function("document.querySelector('.pane').inert")
    page.keyboard.press("Escape")
    page.wait_for_function("!document.querySelector('.pane').inert")
    assert not page.is_visible("#fc-brain")
    page.set_input_files("#file", {"name":"table.csv","mimeType":"text/csv","buffer":b"city,units,price\nAustin,22,44\nDallas,33,55\nDenver,43,45\nMiami,33,83\n"})
    page.wait_for_selector("#viewtabs")
    assert not page.is_visible("#quick") and not page.is_visible("#paste-btn")
    page.fill("#fc-q", "Average @pr")
    page.press("#fc-q", "Enter")
    assert page.input_value("#fc-q").strip() == "Average price"
    assert page.locator(".msg.user").count() == 0
    page.fill("#fc-q", "")
    page.click("#insert-col")
    page.click("#insert-option-1")
    assert page.input_value("#fc-q").strip() == "units"
    page.fill("#fc-q", "")
    page.select_option(".preview-heading select", label="units")
    assert page.locator(".bins span").count() == 18
    page.click(".preview-foot button")
    assert page.is_visible("#column-detail-1") and "Median" in page.inner_text("#column-detail-1")
    page.click("#column-detail-1 button")
    assert page.input_value("#toolform select") == "units"
    assert page.input_value("#tool-choice") == "one"
    assert page.locator("#suggest button").count() == 0
    page.click(".analysis-choices summary")
    page.wait_for_selector("#suggest button")
    page.click(".analysis-choices summary")
    page.click("#run")
    page.wait_for_selector("#results > *")
    page.click('[data-t="pane-cols"]')
    page.fill("#col-search", "UNIT")
    assert page.locator("#coltable tbody:visible").count() == 1
    page.fill("#col-search", "unmatched")
    page.click("#col-empty button")
    page.select_option("#col-type", "num")
    assert page.locator("#coltable tbody:visible").count() == 2
    page.click('[data-t="pane-rows"]')
    assert page.locator("#rowtable tbody tr").count() == 4
    page.click("#more-tools")
    assert page.is_visible("#extra-tools") and page.locator("#extra-tools button:visible").count() == 4
    page.keyboard.press("Escape")
    assert not page.is_visible("#extra-tools")
    page.click("#more-tools")
    page.click('[data-t="projects"]')
    assert page.is_visible("#pr-add")
    page.click('[data-t="pane-cols"]')
    assert not page.is_visible("#filebar .exports")
    page.click("#filebar summary")
    assert page.locator("#filebar .exports button:visible").count() == 6
    page.click("#filebar summary")
    page.click("#v-chat")
    for width in (320, 390, 768, 820, 1024, 1440, 390):
        page.set_viewport_size({"width":width,"height":850})
        page.wait_for_timeout(450)  # sidebar transition
        assert page.is_visible("#split-view") == (width >= 768), width
        if width >= 768:
            page.click("#split-view")
            assert page.is_visible("#explore") and page.is_visible("#filechat")
            assert page.evaluate("document.querySelector('#filechat').getBoundingClientRect().right <= document.querySelector('#explore').getBoundingClientRect().left")
            if width == 1440:
                page.select_option("#col-type", "")
                page.click("#coltable tbody:first-of-type button")
                assert page.input_value(".preview-heading select") == "0"
                page.select_option(".preview-heading select", label="price")
                assert "price" in page.inner_text(".current-column")
                before = int(page.get_attribute("#divider", "aria-valuenow"))
                page.press("#divider", "ArrowRight")
                assert int(page.get_attribute("#divider", "aria-valuenow")) > before
                page.press("#divider", "Enter")
                assert int(page.get_attribute("#divider", "aria-valuenow")) == before
        assert page.evaluate("['.ctools','.sbar','.pane'].every(s=>{const e=document.querySelector(s);return e.scrollWidth<=e.clientWidth+1})"), width
        page.click("#v-explore")
        assert not page.is_visible("#filechat")
        page.click("#v-chat")
        assert page.is_visible("#fc-q")
    page.fill("#fc-q","how many rows are there?")
    page.click("#fc-go")
    page.wait_for_function("document.querySelector('#fc-go').dataset.state === 'send' && document.querySelector('#fc-thread .aitext')")
    assert "4" in page.locator("#fc-thread .aitext").last.inner_text()
    page.wait_for_function("Chats.list().length > 0")
    page.click("#side-open")
    page.click("#side-new")
    page.click("#pickup .pk")
    page.wait_for_function("FileChat.S.log.length === 1 && !FileChat.S.busy")
    assert "table.csv" in page.inner_text("#fc-file")
    page.click("#side-open")
    page.click("#side-new")
    page.set_input_files("#file", {"name": "Sample shop sales.csv", "mimeType": "text/csv", "buffer": open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "docs", "data-ai-studio", "data", "sample-shop-sales.csv"), "rb").read()})
    page.wait_for_function("() => T && T.n > 3000")
    page.get_by_text("View rows",exact=True).click()
    page.click("#rows-next")
    assert page.inner_text("#rowtable tbody tr:first-child th") == "51"
    page.click("#rows-prev")
    assert page.inner_text("#rowtable tbody tr:first-child th") == "1"
    page.fill("#row-query","coffee")
    page.wait_for_function("document.querySelector('#rownote').textContent.includes('matching')")
    assert page.locator("#rowtable tbody tr").count() == 50
    page.click("#rows-next")
    assert int(page.inner_text("#rowtable tbody tr:first-child th")) > 50
    page.fill("#row-query","no result here")
    page.click("#row-empty button")
    assert page.inner_text("#rowtable tbody tr:first-child th") == "1"
    page.click("#side-open")
    page.click("#side-new")
    page.locator("#fc-q").evaluate(r"""el => {
      const data = new DataTransfer();
      data.setData("text/plain","city\tprice\nAustin\t2\nDenver\t\nDallas\t4");
      el.dispatchEvent(new ClipboardEvent("paste",{clipboardData:data,cancelable:true}));
    }""")
    assert page.is_visible("#paste") and not page.input_value("#fc-q")
    page.press("#paste","Control+Enter")
    page.get_by_text("View rows",exact=True).click()
    page.click("#row-gaps")
    page.wait_for_function("document.querySelectorAll('#rowtable tbody tr').length === 1")
    assert "Denver" in page.inner_text("#rowtable tbody") and page.evaluate("T.n") == 3
    browser.close()
    print("Workspace checks passed")
