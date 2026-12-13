# Seasonal look: on a date inside a pack season (park.json "seasons") the plan card names the event, the
# map gets twinkling lights in the decorated lands and a slight tint, and the visit card shows a small icon.
# Outside the season nothing changes. Run from tests/ with the site served at :8765.
import asyncio,datetime,sys
from helpers import route,SEED
from playwright.async_api import async_playwright
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    if 'themeparks.wiki' in rt.request.url or 'weather.gov' in rt.request.url: return await rt.abort()
    return await route(rt)
PTS="(()=>{let n=-1;__map.scene.traverse(o=>{if(o.isPoints&&o.name!=='lampGlow')n=o.geometry.attributes.position.count});return n})()"
TINT="(()=>{let c=null;__map.scene.traverse(o=>{if(o.isMesh&&o.name==='G_plaza')c=o.material.color.getHexString()});return c})()"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        res={}
        for d in ('2026-12-19','2027-02-14'):
            ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,has_touch=True,is_mobile=True,timezone_id='America/New_York')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.clock.set_fixed_time(datetime.datetime.fromisoformat('2026-12-10T10:00:00-05:00'))
            await pg.add_init_script(SEED+f";localStorage.setItem('parkDay:epic-universe',JSON.stringify({{v:1,date:'{d}',askedOn:'2026-12-10'}}));localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{d}',park:'epic-universe'}}]}}));localStorage.setItem('parkVisitsSeeded','1')")
            await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map')
            for i in range(60):
                await pg.wait_for_timeout(400)
                if not await pg.is_visible('#loadmsg'): break
            await pg.wait_for_timeout(1000)
            s=await pg.evaluate("__map.SEASON");plan=await pg.evaluate("__map.planText()");n=await pg.evaluate(PTS);t=await pg.evaluate(TINT)
            if d=='2026-12-19':
                check(s and s['id']=='holidays-2026',f'[{d}] the visit date falls in the holiday season')
                check('Universal Orlando Holidays' in plan and 'festive touch is illustrative' in plan,f'[{d}] the plan card names the event and says the map has a seasonal touch: {plan[-160:]}')
                check(n>100,f'[{d}] twinkling lights sit in the decorated lands\' trees ({n})')
                await pg.evaluate("__map.openDay('2027-02-14')");await pg.wait_for_timeout(500)
                check(await pg.evaluate(PTS)==-1 and await pg.evaluate("__map.SEASON")==None,f'[{d}] moving the day out of season removes the lights')
                check(await pg.evaluate(TINT)!=t,f'[{d}] and puts the ground colour back')
                await pg.evaluate("__map.openDay('2026-12-19')");await pg.wait_for_timeout(500)
                check(await pg.evaluate(PTS)==n and await pg.evaluate(TINT)==t,f'[{d}] moving it back restores the same look')
                res['t']=t
            else:
                check(s is None and 'Holidays' not in plan and n==-1,f'[{d}] no season: no event text and no lights')
                check(t!=res.get('t'),f'[{d}] the ground keeps its normal colour')
            await pg.goto('http://localhost:8765/index.html');await pg.wait_for_timeout(1500)
            ic=await pg.locator('#hVis .vse').count()
            check(ic==(1 if d=='2026-12-19' else 0),f'[{d}] home visit card {"shows" if ic else "has no"} seasonal icon')
            if d=='2026-12-19': await pg.screenshot(path='season_home_412.png')
            check(not errs,f'[{d}] no page errors {errs[:2]}')
            await ctx.close()
        await b.close()
    sys.exit(0 if ok else 1)
asyncio.run(main())
