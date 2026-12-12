"""Exercise the original unmodified keyboard press cadence and fail-safe paths."""
from pathlib import Path
import sys
import json
import hashlib
from playwright.sync_api import sync_playwright
app=Path(sys.argv[1]).resolve(strict=True)
assert app.suffix=='.html'
results={'application_sha256':hashlib.sha256(app.read_bytes()).hexdigest(),'trials':[]}
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome',headless=True,timeout=120000,
                               args=['--use-angle=d3d11','--disable-extensions'])
    try:
        page=browser.new_page(viewport={'width':1600,'height':900},device_scale_factor=1,offline=True)
        page.goto(app.as_uri(),timeout=90000)
        page.set_default_timeout(45000)
        page.wait_for_function("document.getElementById('scene').width>640")
        for attempt in range(3):
            page.locator('#arm').click()
            page.keyboard.press('t')
            page.wait_for_timeout(1750)
            for j in range(22):
                key=('ArrowUp','ArrowDown','ArrowDown','ArrowUp')[j%4]
                page.keyboard.down(key);page.wait_for_timeout(35);page.keyboard.up(key)
                page.wait_for_timeout(50)
            page.keyboard.press('h');page.wait_for_timeout(330)
            still='上锁' in page.locator('#arm').inner_text()
            if still: page.locator('#arm').click()
            record={'retained_armed':still,'stop':page.locator('#arm').get_attribute('title')}
            print('cadence',attempt+1,record,flush=True)
            results['trials'].append(record)
            page.locator('#reset').click()
        # Simulated tab suspension. The test does not touch other applications.
        for mode,expected in [('blur','失焦'),('stall','刷新中断')]:
            page.locator('#arm').click();page.wait_for_timeout(200)
            if mode=='blur':page.evaluate("window.dispatchEvent(new Event('blur'))")
            else:page.evaluate("()=>{const end=performance.now()+300;while(performance.now()<end){}}")
            page.wait_for_function("document.getElementById('arm').textContent.includes('解锁')")
            why=page.locator('#arm').get_attribute('title')
            print(mode,why,flush=True)
            assert expected in why
            results[mode]=why
            page.locator('#reset').click()
    finally:
        browser.close()
        Path(sys.argv[2]).write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
