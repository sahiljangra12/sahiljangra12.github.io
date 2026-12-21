"""Exercise the public local worker, private exports, and saved analysis."""
from playwright.sync_api import sync_playwright
from lib import BASE
from pathlib import Path
import json, subprocess, random, tempfile
rng=random.Random(42)
csv='income,hours,education,region,person_id\n'+''.join(f'{i*3+rng.gauss(0,20):.3f},{i+rng.random()},{i%7},{"A" if i%2 else "B"},{i//2}\n' for i in range(150))
with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
    browser=pw.chromium.launch()
    page=browser.new_page(service_workers='block',viewport={'width':390,'height':844})
    page.set_default_timeout(12000)
    errors=[];outside=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    def route(r):
        if r.request.url.startswith((BASE,'blob:')): return r.continue_()
        outside.append(r.request.url)
        r.abort()
    page.route("**/*",route)
    page.add_init_script("try{localStorage.setItem('studio-cloud-auto','off')}catch(e){}")
    page.goto(BASE)
    page.click("#profile-skip")
    page.set_input_files('#file',dict(name='survey.csv',mimeType='text/csv',buffer=csv.encode()))
    page.wait_for_selector('#viewtabs')
    page.get_by_text("Audit this dataset",exact=True).first.click()
    page.wait_for_function("FileChat.S.log.length===1 && !FileChat.S.busy")
    assert "Numeric profile" in page.locator(".msg.ai").last.inner_text()
    page.fill('#fc-q','Predict income using hours and education')
    page.click('#fc-go')
    assert page.locator('.study select').first.input_value()=='0'
    page.locator('.study-check input').last.check()
    page.get_by_text('Run analysis',exact=True).click()
    page.wait_for_function("FileChat.S.log.length===2 && !FileChat.S.busy")
    report=page.locator('.msg.ai').last.inner_text()
    assert 'Cluster-robust' in report and 'RMSE' in report,(report,errors)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    for label,name in [('Replay code','studio.cjs'),('Input data · private','input.json'),('Model & metrics','results.json')]:
        with page.expect_download() as dl:
            page.get_by_text(label,exact=True).click()
        dl.value.save_as(Path(tmp)/name)
    result=json.loads(subprocess.check_output(['node','studio.cjs','input.json'],cwd=tmp))
    assert result==json.loads((Path(tmp)/'results.json').read_text())
    assert result['loss']<result['baseline'] and not outside and not errors,(outside,errors)
    page.wait_for_function("Chats.list()[0].n===2")
    page.set_viewport_size(dict(width=1440,height=900))
    page.reload()
    page.locator(".ns-go").first.click()
    page.get_by_text('Rebuild analysis downloads').click()
    page.get_by_text("Replay code").wait_for()
    assert not outside and not errors,(outside,errors)
    browser.close()
    print('Analyst report, privacy, downloads, replay and history passed')
