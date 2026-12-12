import asyncio,base64,sys,time,os
from pathlib import Path
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser=await p.chromium.launch(executable_path=os.environ.get('CHROMIUM_EXECUTABLE','/usr/bin/chromium'),headless=True,args=[
            '--no-sandbox','--disable-dev-shm-usage','--use-gl=angle','--use-angle='+os.environ.get('SACRED_ANGLE','gl-egl'),'--enable-unsafe-swiftshader',
            '--autoplay-policy=no-user-gesture-required','--disable-background-timer-throttling','--enable-gpu','--ignore-gpu-blocklist','--ozone-platform='+os.environ.get('SACRED_OZONE','headless')])
        context=await browser.new_context(viewport={'width':540,'height':960},accept_downloads=True)
        page=await context.new_page()
        page.on('pageerror',lambda e:print('page error', e,flush=True))
        page.on('console',lambda msg:print(msg.text,flush=True) if msg.type=='error' or msg.text.startswith('notefall') else None)
        await page.goto(os.environ.get('SACRED_STAGE_URL','http://127.0.0.1:4196/relay-sacred-stage.html'),wait_until='domcontentloaded',timeout=45000)
        await page.wait_for_function('window.sacredStage',timeout=45000)
        production_knobs={'bloomEnabled':False,'particlesEnabled':False,'note2dGlow':.12,'note2dGlowRadius':.11,'note2dGlowWhiten':.16,'note2dGlowTail':.19,'previewHighFps':False}
        if os.environ.get('SACRED_KEY_LIGHT_TEST') == 'off':
            production_knobs['hitLightEnabled']=False
        if len(sys.argv)>1 and sys.argv[1]=='bench':
            q=sys.argv[2] if len(sys.argv)>2 else 'stock'
            knobs={} if q=='stock' else {'bloomEnabled':False,'note2dGlow':.37,'note2dGlowRadius':.19,'particlesEnabled':False,'flashHaze':.12,'previewHighFps':False}
            print('Bench',await page.evaluate('patch => window.sacredStage.benchmark(540,960,patch)',knobs),flush=True)
        elif len(sys.argv)>1 and sys.argv[1]=='export':
            # Browser export is the original Notefall WebCodecs/Mediabunny path.
            from_t,to_t,w,h=float(sys.argv[2]),float(sys.argv[3]),int(sys.argv[4]),int(sys.argv[5])
            mode=sys.argv[6] if len(sys.argv)>6 else 'sample'
            knobs=production_knobs if os.environ.get('SACRED_FAST') else {}
            name=os.environ.get('ODE_STAGE_PATH',f'render/notefall-{mode}.mp4')
            t=time.monotonic()
            url=await page.evaluate('([a,b,w,h,m,p]) => window.sacredStage.export(a,b,w,h,p,m==="revised-full")',[from_t,to_t,w,h,mode,knobs])
            async with page.expect_download(timeout=120000) as saved:
                await page.evaluate('(url) => {const a=document.createElement("a");a.href=url;a.download="notefall-stage.mp4";a.click()}',url)
            item=await saved.value
            await item.save_as(name)
            print(name,'wall',round(time.monotonic()-t,1),Path(name).stat().st_size,flush=True)
        else:
            samples=[float(value) for value in sys.argv[2:]] or [1.4,8.92,83.36,130.0]
            for i,t in enumerate(samples):
                begin=time.monotonic()
                b64=await page.evaluate('([s,p]) => window.sacredStage.snapshot(s,720,1280,p)',[t,production_knobs if os.environ.get('SACRED_FAST') else {}])
                Path(f'render/revision-stage-{i+1}.jpg').write_bytes(base64.b64decode(b64.split(',',1)[1]))
                print(i,t,round(time.monotonic()-begin,2),flush=True)
        await browser.close()

asyncio.run(main())
