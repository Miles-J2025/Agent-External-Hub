"""Record the running offline application at deterministic timeline positions.
Uses Playwright's unscaled PNG screenshots of an isolated browser viewport,
then streams them directly to ffmpeg. No interpolation, scene edits, overlays,
storage of intermediate frames, or screen capture from other applications.
"""
from pathlib import Path
import json
import struct
import subprocess
import hashlib
import sys
import time
from playwright.sync_api import sync_playwright
import imageio_ffmpeg

root=Path(__file__).resolve().parents[1]
app=Path(sys.argv[1]).resolve(strict=True)
out=Path(sys.argv[2]).resolve()
choice=sys.argv[3] if len(sys.argv)>3 else 'all'
out.mkdir(parents=True,exist_ok=True)
assert app.suffix=='.html'
exe=imageio_ffmpeg.get_ffmpeg_exe()
fps=30
W,H=1600,900

def frame(page):
    raw=page.screenshot(type='png',scale='device',timeout=80000)
    assert raw[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>II',raw[16:24])==(W,H)
    return raw

def record(page,kind,stem):
    # Both are captures of actual UI replay. The CLI supplies no poses.
    page.goto(app.as_uri(),timeout=100000)
    page.wait_for_function("document.getElementById('scene').width>1000",timeout=60000)
    assert page.locator('#filename').inner_text()==app.name
    assert page.locator('#scene').evaluate("c=>!!c.getContext('webgl2')")
    page.locator('#'+('demo' if kind=='flight' else 'tryAB')).click()
    page.wait_for_function("!document.getElementById('play').disabled && !document.getElementById('playbar').hidden",timeout=180000)
    if page.locator('#play path').get_attribute('d').startswith('M7 4'):
        page.locator('#play').click()
    end=float(page.locator('#timeline').get_attribute('max'))
    assert end==(32 if kind=='flight' else 2.2)
    path=out/(stem+'.mp4')
    speed=1 if kind=='flight' else .25
    count=round(fps*end/speed)
    if kind!='flight':
        assert '46' in page.locator('#difference').inner_text()
    cmd=[exe,'-nostdin','-y','-hide_banner','-loglevel','error','-f','image2pipe',
         '-framerate',str(fps),'-vcodec','png','-i','pipe:0','-an','-c:v','libx264',
         '-pix_fmt','yuv420p','-threads','3','-crf','16','-preset','fast','-movflags','+faststart',
         '-metadata','title=FPV-PID-LAB-01 | simulator replay | '+kind,str(path)]
    writer=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    images=set()
    started=time.perf_counter()
    try:
        for i in range(count):
            pos=i*speed/fps
            # This is the same input action as dragging the visible time scrubber.
            # Wait for the next application animation frame and compositor paint.
            page.locator('#timeline').evaluate("""(el,sec)=>new Promise(done=>{
              el.value=sec; el.dispatchEvent(new Event('input',{bubbles:true}));
              requestAnimationFrame(()=>requestAnimationFrame(()=>done()));
            })""",pos)
            if i%30==0:
                assert abs(float(page.locator('#elapsed').inner_text())-pos)<.011
                assert page.locator('#overlap').is_hidden()
            data=frame(page)
            images.add(hashlib.sha256(data).digest())
            if i in ([0,120,420,887] if kind=='flight' else [0,75,116,180]):
                (out/(kind+'-'+str(i)+'.png')).write_bytes(data)
            writer.stdin.write(data)
            if (i+1)%120==0 or i==count-1:
                print(kind,i+1,'/',count,'elapsed',round(time.perf_counter()-started,1),flush=True)
    finally:
        writer.stdin.close()
        if writer.wait(timeout=120)!=0: raise RuntimeError('encoder failed')
    assert len(images)>count*.95
    decoded=subprocess.run([exe,'-nostdin','-v','error','-xerror','-i',str(path),
        '-map','0:v:0','-threads','2','-f','framehash','-hash','sha256','-'],capture_output=True,check=True)
    lines=decoded.stdout.decode('ascii').splitlines()
    frames=[l for l in lines if l and not l.startswith('#')]
    assert len(frames)==count
    assert any('dimensions' in l and f'{W}x{H}' in l for l in lines)
    assert any('tb 0: 1/30' in l for l in lines)
    info={'file':path.name,'codec':'H.264','width':W,'height':H,'fps':fps,
         'seconds':count/fps,'simulation_seconds':end,'playback':speed,
         'capture':'original UI, deterministic seek, device PNG to H.264, no audio',
         'png_distinct':len(images),'frames_decoded':len(frames),
         'app_sha256':hashlib.sha256(app.read_bytes()).hexdigest(),
         'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
         'first_frame_sha256':frames[0].split()[-1],'last_frame_sha256':frames[-1].split()[-1]}
    (out/(kind+'.json')).write_text(json.dumps(info,indent=2)+'\n',encoding='utf8')
    print(json.dumps(info),flush=True)

with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome',headless=True,timeout=120000,
             args=['--use-angle=d3d11','--disable-extensions','--no-first-run'])
    try:
        page=browser.new_page(viewport={'width':W,'height':H},device_scale_factor=1,offline=True)
        assert page.evaluate('devicePixelRatio')==1
        page.set_default_timeout(60000)
        if choice in ('ab','all'):record(page,'ab','FPV-PID-LAB-01-AB')
        if choice in ('flight','all'):record(page,'flight','FPV-PID-LAB-01-flight')
    finally:
        browser.close()
