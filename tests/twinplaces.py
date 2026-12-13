# Same-name places are told apart (two Starbucks, the restrooms); Add a stop from the map's day list with
# "Where it fits best" adds it right away; the numbered pin card has Remove this stop (with Undo).
import asyncio,json,datetime
from helpers import route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    if 'api.weather.gov' in rt.request.url or 'themeparks.wiki' in rt.request.url: return await rt.abort()
    return await route(rt)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,color_scheme='dark',timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat("2026-12-19T09:00:00-05:00"))
        await pg.add_init_script(SEED);await pg.route('**/*',r);await pg.goto(URL)
        for i in range(80):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(2500)
        hide="document.getElementById('toast').classList.remove('show')"
        # 1) no two search results share a name
        names=await pg.evaluate("__map.DEST.filter(d=>['Food','Shop','Restroom','Lockers','First aid','Play area'].includes(d.k)).map(d=>d.n)")
        check(len(names)==len(set(names)),f'every place name in search is unique ({len(names)} places)')
        sb=[n for n in names if n.startswith('Starbucks')];print('Starbucks:',sb)
        check(len(sb)==2 and all(' by ' in n for n in sb),'the two Starbucks are told apart by a landmark')
        # 2) map day list: Add a stop -> Starbucks -> Where it fits best adds it right away
        await pg.evaluate(hide);await pg.click('#now');await pg.wait_for_timeout(400)
        await pg.click('#listAdd');await pg.wait_for_timeout(400)
        await pg.fill('#sq','starbucks');await pg.wait_for_timeout(400)
        res=await pg.inner_text('#sres');print('add results:',res.replace('\n',' | ')[:200])
        await pg.locator('#sres [data-padd]').first.click();await pg.wait_for_timeout(300)
        await pg.click('[data-after=""]');await pg.wait_for_timeout(1500)
        st=await pg.evaluate("__map.STOPS.filter(s=>s.place).map(s=>s.place.name)");print('own stops:',st)
        check(not await pg.is_visible('#setup') and len(st)==1 and st[0].startswith('Starbucks by'),'Where it fits best adds it and goes back to the map')
        check(await pg.evaluate("JSON.parse(localStorage.getItem('parkSetup:epic-universe')).adds.length")==1,'saved on the phone')
        k=await pg.evaluate("__map.STOPS.findIndex(s=>s.place)")
        check(await pg.evaluate(f"__map.S.step")==k and st[0] in await pg.inner_text('#infoBody h2'),'the new stop is selected on the card')
        # 3) the numbered pin card has Remove this stop
        await pg.evaluate(hide);await pg.evaluate(f"__map.openPop({k})");await pg.wait_for_timeout(300)
        check(await pg.is_visible('#popRm') and await pg.is_visible('#popWalk'),'pin card: Remove this stop next to Walk here now')
        await pg.click('#popRm');await pg.wait_for_timeout(1000)
        check(await pg.evaluate("__map.STOPS.filter(s=>s.place).length")==0 and not await pg.is_visible('#pop'),'Remove takes it out of the day')
        check('Undo' in await pg.inner_text('#toastU'),'with Undo')
        await pg.click('#toastU');await pg.wait_for_timeout(800)
        check(await pg.evaluate("__map.STOPS.filter(s=>s.place).length")==1,'Undo brings it back')
        # a ride from your picks: the pin card can remove it too
        await pg.evaluate(hide);await pg.evaluate("__map.openPop(2)");await pg.wait_for_timeout(300);rid=await pg.evaluate("__map.STOPS[2].id")
        await pg.click('#popRm');await pg.wait_for_timeout(1000)
        check(rid not in await pg.evaluate("__map.STOPS.map(s=>s.id)"),'a picked ride can be removed from its pin')
        await pg.evaluate("__map.openPop(0)");await pg.wait_for_timeout(300)
        check(not await pg.is_visible('#popRm'),'the arrival stop has no Remove')
        check(not errs,'no page errors '+str(errs[:3]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
