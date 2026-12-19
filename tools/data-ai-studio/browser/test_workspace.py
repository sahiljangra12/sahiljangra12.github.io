import os
"""Responsive workspace regression checks with a local CSV and no external requests."""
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
    # The home screen: four tool tiles, example questions, and waves that move behind the logo.
    assert page.locator("#quick .tool").count() == 4 and page.locator("#quick .askchip").count() == 3 and page.locator("#samples").count() == 0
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
    page.select_option(".preview-heading select", label="units")
    assert page.locator(".bins span").count() == 18
    page.click(".preview-foot button")
    assert page.is_visible("#column-detail-1") and "Median" in page.inner_text("#column-detail-1")
    page.click("#column-detail-1 button")
    assert page.input_value("#toolform select") == "units"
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
    page.click("#side-open")
    page.click("#side-new")
    # a tool tile: choose a file and land straight in that tool
    with page.expect_file_chooser() as fc: page.click('#quick .tool[data-pane="pane-sheet"]')
    fc.value.set_files(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "docs", "data-ai-studio", "data", "sample-shop-sales.csv"))
    page.wait_for_selector("#pane-sheet .sh-c")
    assert page.get_attribute('#ptabs button[data-t="pane-sheet"]', "aria-pressed") == "true"
    page.click("#v-explore")
    page.click('[data-t="pane-rows"]')
    page.click("#rows-next")
    assert page.inner_text("#rowtable tbody tr:first-child th") == "51"
    page.click("#rows-prev")
    assert page.inner_text("#rowtable tbody tr:first-child th") == "1"
    browser.close()
    print("Workspace checks passed")
