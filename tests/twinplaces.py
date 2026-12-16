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
        # 2) Search on the map: + on Starbucks adds it to the day (Starbucks is a coffee stop, not the meal)
        await pg.evaluate(hide);await pg.click('#lyFind');await pg.fill('#fq','starbucks');await pg.wait_for_timeout(400)
        await pg.locator('#fres .fadd').first.click();await pg.wait_for_timeout(1500)
        st=await pg.evaluate("__map.STOPS.filter(s=>s.place).map(s=>s.place.name)");print('own stops:',st)
        check(len(st)==1 and st[0].startswith('Starbucks by'),'Search + adds the Starbucks by its landmark')
        check(await pg.evaluate("JSON.parse(localStorage.getItem('parkSetup:epic-universe')).adds.length")==1,'saved on the phone')
        await pg.evaluate("document.getElementById('findX').click();0")
        k=await pg.evaluate("__map.STOPS.findIndex(s=>s.place)")
        # 3) the numbered pin card has Remove this stop
        await pg.evaluate(hide);await pg.evaluate(f"__map.openPop({k})");await pg.wait_for_timeout(300)
        check(await pg.is_visible('#info') and not await pg.is_visible('#pop') and await pg.is_visible('#infoBody [data-adj=rm]'),'a pin opens the same stop card, with Remove')
        await pg.click('#infoBody [data-adj=rm]');await pg.wait_for_timeout(1000)
        check(await pg.evaluate("__map.STOPS.filter(s=>s.place).length")==0,'Remove takes it out of the day')
        check('Undo' in await pg.inner_text('#toastU'),'with Undo')
        await pg.click('#toastU');await pg.wait_for_timeout(800)
        check(await pg.evaluate("__map.STOPS.filter(s=>s.place).length")==1,'Undo brings it back')
        # a ride from your picks: the pin card can remove it too
        await pg.evaluate(hide);await pg.evaluate("__map.openPop(2)");await pg.wait_for_timeout(300);rid=await pg.evaluate("__map.STOPS[2].id")
        await pg.click('#infoBody [data-adj=rm]');await pg.wait_for_timeout(1000)
        check(rid not in await pg.evaluate("__map.STOPS.map(s=>s.id)"),'a picked ride can be removed from its pin')
        await pg.evaluate("__map.openPop(0)");await pg.wait_for_timeout(300)
        check(not await pg.is_visible('#infoBody [data-adj=rm]'),'the arrival stop has no Remove')
        check(not errs,'no page errors '+str(errs[:3]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
