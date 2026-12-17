"""Responsive workspace regression checks with a local CSV and no external requests."""
from playwright.sync_api import sync_playwright
from lib import BASE

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(has_touch=True, viewport={"width":390, "height":844}, service_workers="block")
    page.route("https://**/*", lambda r: r.abort())
    page.goto(BASE)
    page.click("#side-open")
    page.wait_for_function("document.querySelector('.pane').inert")
    page.keyboard.press("Escape")
    page.wait_for_function("!document.querySelector('.pane').inert")
    page.select_option("#fc-brain", "builtin")
    page.set_input_files("#file", {"name":"table.csv","mimeType":"text/csv","buffer":b"city,units,price\nAustin,22,44\nDallas,33,55\nDenver,43,45\nMiami,33,83\n"})
    page.wait_for_selector("#viewtabs")
    for width in (320, 390, 768, 820, 1024, 1440, 390):
        page.set_viewport_size({"width":width,"height":850})
        page.wait_for_timeout(450)  # sidebar transition
        assert page.is_visible("#split-view") == (width >= 768), width
        if width >= 768:
            page.click("#split-view")
            assert page.is_visible("#explore") and page.is_visible("#filechat")
            assert page.evaluate("document.querySelector('#filechat').getBoundingClientRect().right <= document.querySelector('#explore').getBoundingClientRect().left")
        assert page.evaluate("['.ctools','.sbar','.pane'].every(s=>{const e=document.querySelector(s);return e.scrollWidth<=e.clientWidth+1})"), width
        page.click("#v-explore")
        assert not page.is_visible("#filechat")
        page.click("#v-chat")
        assert page.is_visible("#fc-q")
    page.fill("#fc-q","how many rows are there?")
    page.click("#fc-go")
    page.wait_for_function("document.querySelector('#fc-go').dataset.state === 'send' && document.querySelector('#fc-thread .aitext')")
    assert "4" in page.locator("#fc-thread .aitext").last.inner_text()
    browser.close()
    print("Workspace checks passed")
