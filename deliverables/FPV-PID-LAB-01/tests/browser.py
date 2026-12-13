"""End-to-end tests for this project's offline application only.

Usage: python tests/browser.py <html> <empty-output-folder> [chrome|msedge]
A Playwright-managed, temporary, headless browser profile. No hardware, real
site, user profile or external request is used. All screenshots are device
pixels and lossless PNG. Do not use a network URL as the input.
"""
import csv
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import time
from playwright.sync_api import sync_playwright

APP=Path(sys.argv[1]).resolve(strict=True)
OUT=Path(sys.argv[2]).resolve()
BROWSER=sys.argv[3] if len(sys.argv)>3 else 'chrome'
assert APP.suffix=='.html' and BROWSER in ('chrome','msedge','chromium')
OUT.mkdir(exist_ok=True,parents=True)
log={'application_sha256':hashlib.sha256(APP.read_bytes()).hexdigest(),
     'channel':BROWSER,'mode':'isolated headless, simulated input','checks':[], 'png':{}}
errors=[]
def passed(name, result=True):
    log['checks'].append({'name':name,'result':result})
    print('PASS',name,result,flush=True)

def snap(p,name):
    size=p.viewport_size
    assert p.evaluate('devicePixelRatio')==1
    png=p.screenshot(type='png',scale='device',timeout=90000)
    assert png[:8]==b'\x89PNG\r\n\x1a\n'
    assert struct.unpack('>II',png[16:24])==(size['width'],size['height'])
    assert p.locator('#filename').inner_text()==APP.name and p.locator('#filename').is_visible()
    (OUT/(name+'.png')).write_bytes(png)
    log['png'][name]={'width':size['width'],'height':size['height'],'sha256':hashlib.sha256(png).hexdigest()}

def save_download(p,button,name):
    with p.expect_download(timeout=60000) as x:
        p.locator('#'+button).click()
    x.value.save_as(OUT/name)
    return (OUT/name).read_bytes()

def start(p):
    p.goto(APP.as_uri(),wait_until='load',timeout=120000)
    p.wait_for_function("document.getElementById('scene').width > 340 && document.getElementById('param-p')",timeout=60000)
    assert p.locator('#overlap').is_hidden()

def wait_flight(p):
    p.wait_for_function("!document.getElementById('play').disabled && !document.getElementById('playbar').hidden",timeout=120000)
    if p.locator('#play path').get_attribute('d')=='M7 4v16m10-16v16':
        p.locator('#play').click()

def screen(p,selector,value):
    p.locator(selector).fill(str(value));p.locator(selector).press('Tab')

def camera_size(p):
    return p.locator('#scene').evaluate("c=>[c.width,c.height,c.getContext('webgl2')?'webgl2':'2d']")

def check_browser(b):
    ctx=b.new_context(viewport={'width':1600,'height':900},device_scale_factor=1,
                      accept_downloads=True,locale='zh-CN',offline=True)
    ctx.set_default_timeout(50000)
    p=ctx.new_page()
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('request',lambda req: errors.append('network request') if req.url.startswith(('http:','https:')) else None)
    start(p)
    data=p.evaluate("()=>({secure:isSecureContext,hid:!!navigator.hid,gamepad:!!navigator.getGamepads,wasm:!!window.WebAssembly})")
    data['viewport']=camera_size(p)
    passed('offline cold start',data)
    p.wait_for_timeout(600)
    snap(p,'home')
    assert p.locator('#param-p').input_value()=='47'
    screen(p,'#param-p',79)
    p.locator('#undo').click()
    assert p.locator('#param-p').input_value()=='47'
    screen(p,'#param-p',87)
    p.locator('#apply').click();p.reload();start(p)
    assert p.locator('#param-p').input_value()=='47'
    screen(p,'#param-p',72)
    p.locator('#save').click();p.reload();start(p)
    assert p.locator('#param-p').input_value()=='72'
    p.locator('#factory').click();p.locator('#save').click();p.locator('#apply').click()
    passed('undo, apply is volatile, explicit save persists, factory restore')
    p.locator('#settings').click()
    screen(p,'#tilt',24);screen(p,'#fov',112)
    p.locator('#camStore').click();p.reload();start(p)
    p.locator('#settings').click()
    assert p.locator('#tilt').input_value()=='24' and p.locator('#fov').input_value()=='112'
    p.locator('#camDefault').click();p.locator('#camStore').click()
    passed('camera tilt and field of view round-trip')
    p.locator('#full').click()
    p.wait_for_function("document.getElementById('desk').classList.contains('immersive')")
    p.wait_for_timeout(200)
    assert p.locator('#tune').is_hidden() and camera_size(p)[:2]==[1600,900]
    p.locator('#exitFull').click();p.wait_for_timeout(200)
    assert p.locator('#tune').is_visible()
    passed('immersive camera fills the physical test viewport')
    p.locator('#tryAB').click();wait_flight(p)
    assert '46' in p.locator('#difference').inner_text() and '回中反向峰值' in p.locator('#finding').inner_text()
    b_rebound=float(p.locator('#scores tbody tr').nth(1).locator('td').last.inner_text())
    p.locator('#timeline').fill('0.954')
    p.wait_for_timeout(300)
    snap(p,'rebound')
    passed('single-variable live A/B and independent readout',p.locator('#finding').inner_text())
    for mode in ['pid','pose','input','motor','error','gyro','fft','track']:
        p.locator('#channel').select_option(mode)
        p.wait_for_timeout(75)
        assert p.locator('#legend').inner_text().strip()
    p.locator('#inspect').select_option('b')
    p.locator('#zoom').select_option('.5')
    # The plot computes the zoomed axis on draw. Use that axis for the click.
    p.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done())))")
    assert abs(float(p.locator('#timeline').input_value())-.954)<.001
    p.locator('#plot').click(position={'x':110,'y':53})
    # The next draw publishes the new cursor to the slider and elapsed label.
    p.wait_for_function("""() => {
        const t=Number(document.getElementById('timeline').value);
        const label=parseFloat(document.getElementById('elapsed').textContent);
        return t>=.704 && t<.80 && Math.abs(t-label)<.006;
    }""",timeout=5000)
    p.locator('#logs').click()
    first=save_download(p,'pack','replay.json')
    raw=save_download(p,'csvB','B.csv')
    rows=list(csv.reader(raw.decode().splitlines()))
    assert len(rows)==8801 and rows[0][0]=='simulated_fpv_pid_lab'
    gi=rows[0].index('gyro_p')
    observed=max(-float(row[gi]) for row in rows[1:] if .90<=float(row[1])<1.22)
    assert abs(observed-b_rebound)<.06,(observed,b_rebound)
    assert json.loads(first)['compare']['pitch']['d']==0
    p.locator('#import').set_input_files(str(OUT/'replay.json'))
    p.locator('#dialog').wait_for(state='hidden')
    wait_flight(p);p.locator('#logs').click()
    second=save_download(p,'csvB','B-replayed.csv')
    assert raw==second
    (OUT/'invalid.json').write_text('{"record": {"frames": []}}',encoding='utf-8')
    p.locator('#import').set_input_files(str(OUT/'invalid.json'))
    p.wait_for_function("document.getElementById('modalError').textContent.length>0")
    p.locator('#close').click()
    passed('trace scrub, eight chart modes, invalid input rejected, CSV byte-identical after JSON import',
           {'rows':len(rows)-1,'B_csv_sha256':hashlib.sha256(raw).hexdigest()})
    screen(p,'#param-p',88)
    assert p.locator('#compareB').is_disabled()
    p.locator('#clone').click();screen(p,'#param-p',100)
    p.locator('#compareB').click();wait_flight(p)
    assert '100' in p.locator('#finding').inner_text()
    p.locator('#flyB').click()
    assert p.locator('#param-p').input_value()=='100'
    p.locator('#factory').click();p.locator('#apply').click()
    passed('reject two-field comparison, edit P and fly computed B')
    p.locator('#arm').click();p.keyboard.press('t')
    p.wait_for_timeout(1750)
    assert '上锁' in p.locator('#arm').inner_text(),p.locator('#arm').get_attribute('title')
    p.keyboard.down('x')
    for j in range(20):
        key=('ArrowUp','ArrowDown','ArrowDown','ArrowUp')[j%4]
        p.keyboard.press(key,delay=55)
        p.wait_for_timeout(55)
    p.keyboard.up('x')
    p.keyboard.press('h')
    p.wait_for_timeout(330)
    assert '上锁' in p.locator('#arm').inner_text(),p.locator('#arm').get_attribute('title')
    p.locator('#arm').click();p.locator('#fps').click()
    perf={k:p.locator('#perf'+k).inner_text() for k in ['Frames','FrameTime','Events','Latency']}
    assert int(perf['Events'])>=10
    passed('keyboard real-time flight, event dispatch to draw submission (excludes scan-out and USB)',perf)
    p.locator('#close').click();p.locator('#replayLast').click();wait_flight(p)
    p.locator('#logs').click()
    live=json.loads(save_download(p,'pack','manual.json'))['record']
    rows=list(csv.reader(save_download(p,'csvA','manual.csv').decode().splitlines()))
    z=[float(r[4]) for r in rows[1:]]
    assert max(z)>1.25 and live['name']=='live' and any(abs(f[1])>.04 for f in live['frames'])
    assert (len(live['frames'])-1)*16<live['ticks']<=len(live['frames'])*16
    passed('keyboard takeoff, pitch and exact final tick replay',
           {'ticks':live['ticks'],'frames':len(live['frames']),'max_z_m':max(z)})
    p.locator('#close').click();p.locator('#free').click()
    p.locator('#arm').click()
    screen(p,'#param-p',66);p.locator('#apply').click()
    p.wait_for_timeout(250);p.locator('#arm').click()
    p.locator('#replayLast').click();wait_flight(p)
    assert p.locator('#compareB').is_disabled() and '热调' in p.locator('#difference').inner_text()
    p.locator('#logs').click()
    hot=json.loads(save_download(p,'pack','events.json'))['record']
    assert hot['changes'][0]['profile']['pitch']['p']==66
    passed('live gain event recorded and blocked from single-variable experiment')
    p.locator('#close').click();p.locator('#free').click()
    p.locator('#factory').click();p.locator('#apply').click()
    p.locator('#demo').click();wait_flight(p)
    p.locator('#timeline').fill('14.1');p.wait_for_timeout(300)
    snap(p,'flight')
    p.locator('#timeline').fill('31.85')
    p.wait_for_timeout(150);assert p.locator('#end').inner_text()=='32.00 s'
    p.locator('#fromDemo').click()
    passed('32 s FPV route, banked turn and finish')
    for width,height in [(1366,768),(1280,720),(1024,768),(390,844)]:
        p.set_viewport_size({'width':width,'height':height})
        p.wait_for_timeout(180)
        assert p.evaluate('document.documentElement.scrollWidth')<=width
        p.locator('#tryAB').click();wait_flight(p)
        assert p.evaluate('document.documentElement.scrollWidth')<=width
        assert p.locator('#viewport').bounding_box()['height']>220
        if width==1280: snap(p,'small')
        p.locator('#free').click()
    passed('viewport layout from 390×844 to 1600×900')
    p.set_viewport_size({'width':1440,'height':900})
    # Test fixture replaces ONLY the browser's hardware boundary.
    p.add_init_script("""
    const pad=window.testPad={id:'SYNTHETIC T20',index:0,connected:true,
      axes:[0,0,-1,0,-1,0,0,0],buttons:[{pressed:false}]};
    Object.defineProperty(navigator,'getGamepads',{value:()=>[pad]});
    const dev={opened:false,open:async()=>{dev.opened=true;},close:async()=>{dev.opened=false;}};
    const bus=new EventTarget();bus.requestDevice=async()=>[dev];
    Object.defineProperty(navigator,'hid',{value:bus});
    window.sendReports=true;
    setInterval(()=>{
      if(!dev.opened || !window.sendReports || !dev.oninputreport) return;
      const data=new DataView(new ArrayBuffer(20));
      for(let i=0;i<8;i++) data.setUint16(i*2+3,Math.round(1024*(1+pad.axes[i])),true);
      dev.oninputreport({data});
    },4);
    """)
    for kind in ['system','hid']:
        p.reload();start(p);p.locator('#radio').click()
        if kind=='hid':p.locator('#usb').click();p.wait_for_function("document.getElementById('device').value==='hid'")
        p.locator('#center').wait_for(state='visible')
        p.wait_for_timeout(200)
        p.locator('#learn0').click()
        p.evaluate('testPad.axes[0]=.87')
        p.wait_for_function("document.getElementById('message').textContent.includes('已识别')")
        p.evaluate('testPad.axes[0]=0');p.wait_for_timeout(100)
        p.locator('#switch').select_option('a4')
        p.locator('#center').click()
        for v in [-1,1]:
            p.evaluate("v=>testPad.axes.splice(0,4,v,v,v,v)",v);p.wait_for_timeout(160)
        p.evaluate('testPad.axes.splice(0,4,0,0,-1,0)');p.wait_for_timeout(130)
        p.locator('#range').click()
        p.locator('#reverse1').check()
        if kind=='hid':snap(p,'calibration-synthetic')
        p.locator('#usePad').click()
        p.locator('#dialog').wait_for(state='hidden')
        p.wait_for_timeout(150)
        p.evaluate('testPad.axes[2]=0;testPad.axes[4]=1')
        p.wait_for_timeout(180)
        assert '解锁' in p.locator('#arm').inner_text()
        p.evaluate('testPad.axes[2]=-1;testPad.axes[4]=-1')
        p.wait_for_timeout(140)
        p.evaluate('testPad.axes[4]=1')
        p.wait_for_function("document.getElementById('arm').innerText.includes('上锁')")
        p.evaluate('testPad.axes[2]=-.29;testPad.axes[1]=-.23')
        p.wait_for_timeout(480)
        p.evaluate('testPad.connected=false' if kind=='system' else 'sendReports=false')
        p.wait_for_function("document.getElementById('arm').innerText.includes('解锁')")
        p.evaluate('testPad.connected=true;sendReports=true;testPad.axes[2]=-1')
        p.wait_for_timeout(200)
        assert '解锁' in p.locator('#arm').inner_text()
        p.locator('#replayLast').click();wait_flight(p)
        p.locator('#logs').click()
        sticks=json.loads(save_download(p,'pack',kind+'.json'))['record']['frames']
        assert max(f[1] for f in sticks)>.1 and max(f[3] for f in sticks)>.3
        p.locator('#close').click()
        passed('synthetic '+kind+' calibration, polarity, ARM edge, timeout/disconnect, reconnect interlock')
    assert not errors,errors
    passed('no outbound web requests or uncaught JS errors')
    ctx.close()

with sync_playwright() as pw:
    args=['--use-angle=d3d11','--disable-extensions','--no-first-run']
    browser=pw.chromium.launch(channel=BROWSER,headless=True,args=args,timeout=120000)
    try:
        log['version']=browser.version
        check_browser(browser)
    finally:
        (OUT/'browser.json').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        browser.close()
