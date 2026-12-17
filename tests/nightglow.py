# Night floodlights and windmill flames from the park pack (model.json special nightWash / fire):
# off by day, on after dark; the flames hold still with reduced motion. Run from tests/ with the site served at :8765.
import asyncio,datetime
from helpers import route,SEED
from playwright.async_api import async_playwright
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    if 'themeparks.wiki' in rt.request.url or 'weather.gov' in rt.request.url: return await rt.abort()
    return await route(rt)
D='2026-12-19'
INFO="(()=>{const s=__map.scene;let wash=[],fire=[],u=null;s.traverse(o=>{if(o.isMesh&&o.material&&o.material.name==='MAT_wash')wash.push(o.material);if(o.name==='fire'){fire.push(o.visible);u=o.material.uniforms}});return {wash:wash.length,fire,ut:u?u.uT.value:null,a:u?u.uA.value:null}})()"
async def open_at(b,hm,reduced=False):
    ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York',reduced_motion='reduce' if reduced else 'no-preference')
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.set_fixed_time(datetime.datetime.fromisoformat(f'{D}T{hm}:00-05:00'))
    await pg.add_init_script(SEED+f";localStorage.setItem('parkDay:epic-universe',JSON.stringify({{v:1,date:'{D}',askedOn:'{D}'}}));localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{D}',park:'epic-universe'}}]}}));localStorage.setItem('parkVisitsSeeded','1')")
    await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map')
    for i in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    await pg.wait_for_timeout(1500);return ctx,pg,errs
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx,pg,errs=await open_at(b,'13:30');i=await pg.evaluate(INFO)
        check(i['wash']>0,'the manor has night-lit parts');check(i['fire']==[True] or i['fire']==[False],'one windmill has flames')
        check(i['a']==0 and i['fire']==[False],'by day the flames are hidden')
        check(not errs,'no page errors by day '+str(errs[:2]));await ctx.close()
        ctx,pg,errs=await open_at(b,'20:30');i=await pg.evaluate(INFO)
        check(i['a']>0.5 and i['fire']==[True],'after dark the flames show (lit %.2f)'%(i['a'] or 0))
        check(not errs,'no page errors at night '+str(errs[:2]));await ctx.close()
        ctx,pg,errs=await open_at(b,'20:30',reduced=True);i=await pg.evaluate(INFO)
        await pg.evaluate("(()=>{const c=__map.cam;c.s=3;__map.req()})()");await pg.wait_for_timeout(1200);j=await pg.evaluate(INFO)
        check(i['ut']==j['ut'],'with reduced motion the flames hold still')
        check(not errs,'no page errors with reduced motion '+str(errs[:2]));await ctx.close()
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
