# Double tap on the map zooms in a little (x1.6) around the tapped spot; one tap or two slow taps don't zoom,
# and with reduced motion the zoom is instant. Run from tests/ with the site served at :8765.
import asyncio,sys
from helpers import route,SEED
from playwright.async_api import async_playwright
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    if 'themeparks.wiki' in rt.request.url or 'weather.gov' in rt.request.url: return await rt.abort()
    return await route(rt)
TAP2="""([x,y])=>{const cv=document.getElementById('map');const ev=(t,id)=>cv.dispatchEvent(new PointerEvent(t,{pointerId:id,clientX:x,clientY:y,isPrimary:true,pointerType:'touch',bubbles:true}));
  ev('pointerdown',7);ev('pointerup',7);ev('pointerdown',8);ev('pointerup',8)}"""
CAM="(()=>{const c=__map.cam;return {x:c.x,y:c.y,s:c.s}})()"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for rm in ('no-preference','reduce'):
            for vw,vh in ((412,915),(375,812)):
                ctx=await b.new_context(viewport={'width':vw,'height':vh},device_scale_factor=1,has_touch=True,is_mobile=True,reduced_motion=rm)
                pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
                await pg.add_init_script(SEED);await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map')
                for i in range(60):
                    await pg.wait_for_timeout(400)
                    if not await pg.is_visible('#loadmsg'): break
                await pg.wait_for_timeout(800)
                # an empty bit of map: far from every stop pin
                await pg.evaluate("()=>{const c=__map.cam;c.x=330;c.y=640;c.s=2;c.t=0.3;c.a=0;__map.req()}");await pg.wait_for_timeout(600)
                tag=f'[{vw}px, motion {rm}]';x,y=vw*0.3,vh*0.4
                a=await pg.evaluate(CAM)
                await pg.touchscreen.tap(x,y);await pg.wait_for_timeout(500)
                check(abs((await pg.evaluate(CAM))['s']-a['s'])<1e-6,f'{tag} one tap does not zoom')
                await pg.touchscreen.tap(x,y);await pg.wait_for_timeout(500);await pg.touchscreen.tap(x,y)
                await pg.wait_for_timeout(500)
                # the second tap goes in quickly from inside the page: in this software renderer real touch events arrive ~0.4 s apart
                await pg.evaluate(TAP2,[x,y])
                await pg.wait_for_timeout(80 if rm=='reduce' else 1200)
                c=await pg.evaluate(CAM)
                check(abs(c['s']/a['s']-1.6)<0.01,f'{tag} double tap zooms in x1.6 (scale {a["s"]:.2f} -> {c["s"]:.2f}), slow taps did not')
                check(c['x']<a['x'] and c['y']<a['y'],f'{tag} the view moves toward the tapped spot (up-left of centre)')
                check(not errs,f'{tag} no page errors {errs[:2]}')
                await ctx.close()
        await b.close()
    sys.exit(0 if ok else 1)
asyncio.run(main())
