import asyncio,sys
from helpers import route2,SEED
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for scheme in ('dark','light'):
            pg=await b.new_page(viewport={'width':412,'height':915},device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True)
            errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.add_init_script(SEED);await pg.route('**/*',route2)
            await pg.goto('http://localhost:8765/index.html#map')
            for i in range(80):
                await pg.wait_for_timeout(500)
                if not await pg.is_visible('#loadmsg'): break
            await pg.wait_for_timeout(2500)
            await pg.evaluate("__map.pick(1)");await pg.wait_for_timeout(1400)
            await pg.screenshot(path=f'ph_{scheme}1.png')
            # mid-glide frame to confirm animation, then end state
            await pg.evaluate("__map.pick(13)");await pg.wait_for_timeout(250);await pg.screenshot(path=f'ph_{scheme}_mid.png')
            await pg.wait_for_timeout(1300);await pg.screenshot(path=f'ph_{scheme}13.png')
            # zoom on the lake to inspect water
            await pg.evaluate("()=>{const m=__map;m.cam.x=430;m.cam.y=530;m.cam.s=4.5;m.req()}");await pg.wait_for_timeout(900);await pg.screenshot(path=f'ph_{scheme}_water.png')
            bar=await pg.evaluate("(()=>{const r=document.querySelector('#now .l2').getBoundingClientRect(),d=document.querySelector('#done').getBoundingClientRect(),c=document.querySelector('.layers').getBoundingClientRect(),k=document.querySelector('.ctl').getBoundingClientRect();return {l2right:r.right,doneLeft:d.left,chipsRight:c.right,ctlLeft:k.left,chipsH:c.height}})()")
            print(scheme,bar,errs[:3])
            await pg.close()
        await b.close()
asyncio.run(main())
