"""Optional end-to-end offline viewer check on a local Chromium installation."""
from pathlib import Path
import argparse
from playwright.sync_api import sync_playwright, expect

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--chromium',help='Chromium/Chrome/Edge executable path')
    ap.add_argument('--file',type=Path,default=Path(__file__).resolve().parents[1]/'build/GIMBAL-01-viewer.html')
    args=ap.parse_args()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium,headless=True,
             args=['--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        print('Chromium',browser.version,flush=True)
        page=browser.new_page(viewport=dict(width=1264,height=820))
        page.set_default_timeout(90000)
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.on('request',lambda r:errors.append(r.url) if not r.url.startswith('file:') else None)
        page.goto(args.file.resolve().as_uri(),wait_until='load')
        page.wait_for_selector('body[data-ready]')
        assert page.locator('body').get_attribute('data-ready')=='yes',page.locator('#msg').inner_text()
        print(page.locator('#variant').inner_text())
        page.check('#loom')
        for axis in 'YPR':
            page.locator('#'+axis).press('End')
            expect(page.locator('#v'+axis)).to_have_class('warn',timeout=45000)
        page.wait_for_selector('#vP.warn')
        assert page.is_disabled('#loom') and page.locator('#vP').inner_text()=='38°'
        page.click('#reset')
        page.click('#back')
        page.click('#top')
        page.locator('#explode').press('End')
        expect(page.locator('#exval')).to_have_text('100%',timeout=45000)
        page.click('#reset')
        count=page.locator('#part option').count()-1
        assert count>=19
        for i in range(1,count+1):
            val=page.select_option('#part',index=i)[0]
            expect(page.locator('#read')).to_contain_text(val,timeout=45000)
        page.click('#reset')
        page.set_viewport_size(dict(width=390,height=780))
        expect(page.locator('canvas')).to_have_attribute('width','390',timeout=45000)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert not errors,errors
        print('PASS local load, R/P/Y UI, limits, wire toggle, explode, reset, rear/top,',
              count,'individual selectors, mobile width, no external requests or JS errors')
        browser.close()
