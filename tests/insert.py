# Add a stop between two stops from the day's list (both modes), and Add a stop from My day opened on home.
# Run from tests/ with the site served at :8765.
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
INIT=SEED+";localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'2026-12-19',askedOn:'2026-12-10'}));localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'2026-12-19',park:'epic-universe'}]}));localStorage.setItem('parkVisitsSeeded','1')"
async def page(b,mode,url):
    ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,has_touch=True,is_mobile=True,timezone_id='America/New_York',color_scheme='dark')
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.set_fixed_time(datetime.datetime.fromisoformat('2026-12-10T10:00:00-05:00'))
    await pg.add_init_script(INIT+f";localStorage.setItem('epicMode','{mode}')")
    await pg.route('**/*',r);await pg.goto(url)
    for i in range(60):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    await pg.wait_for_timeout(1000)
    return ctx,pg,errs
async def openList(pg):
    await pg.evaluate("document.getElementById('info').classList.add('open');0");await pg.wait_for_timeout(400)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for mode in ('standby','express'):
            ctx,pg,errs=await page(b,mode,'http://localhost:8765/index.html#map')
            await openList(pg)
            n=await pg.locator('#list .ins').count();steps=await pg.evaluate("__map.STEPS.length")
            check(n==steps,f'[{mode}] every stop in the list has a + after it ({n})')
            a3,a4=await pg.evaluate("[__map.STOPS[3].id,__map.STOPS[4].id]")
            n3,n4=await pg.evaluate("[__map.STEPS[3].short,__map.STEPS[4].short]")
            await pg.locator('#list [data-ins="3"]').scroll_into_view_if_needed();await pg.tap('#list [data-ins="3"]');await pg.wait_for_timeout(600)
            fr=await pg.inner_text('#ffrom')
            check(await pg.is_visible('#find') and n3 in fr and n4 in fr,f'[{mode}] the + opens search: "{fr}"')
            await pg.screenshot(path=f'insert_find_{mode}.png')
            await pg.fill('#fq','starbucks');await pg.wait_for_timeout(300)
            await pg.tap('#fres .fr .fgo');await pg.wait_for_timeout(900)
            ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            check(ids[3]==a3 and ids[4].startswith('place:starbucks') and (mode=='standby' or ids[5]==a4),f'[{mode}] Starbucks is now stop 4, between {n3} and {n4}')
            check(not await pg.is_visible('#find'),f'[{mode}] search closes after adding')
            msg=await pg.inner_text('#gpsmsg');check('Added Starbucks' in msg and 'stop 4' in msg,f'[{mode}] notice: {msg}')
            # a second stop in the same gap goes before Starbucks
            await openList(pg);await pg.locator('#list [data-ins="3"]').scroll_into_view_if_needed();await pg.tap('#list [data-ins="3"]');await pg.wait_for_timeout(500)
            await pg.fill('#fq','shop');await pg.wait_for_timeout(300)
            nm=await pg.evaluate("document.querySelector('#fres .fr .nm b').textContent")
            await pg.tap('#fres .fr .fgo');await pg.wait_for_timeout(900)
            ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            check(ids[3]==a3 and ids[4].startswith('place:') and not ids[4].startswith('place:starbucks') and ids[5].startswith('place:starbucks') and (mode=='standby' or ids[6]==a4),f'[{mode}] {nm} goes in the same gap, before Starbucks')
            # survives a reload
            await pg.reload()
            for i in range(60):
                await pg.wait_for_timeout(400)
                if not await pg.is_visible('#loadmsg'): break
            await pg.wait_for_timeout(800)
            ids2=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            check(ids2[3:7]==ids[3:7],f'[{mode}] the order stays after reopening the app')
            # removing the shop in My day keeps Starbucks where it was
            await pg.tap('#lySetup');await pg.wait_for_timeout(700)
            rm=pg.locator(f'#setupBody [data-own="{ids[4]}"]');await rm.scroll_into_view_if_needed();await rm.tap();await pg.wait_for_timeout(300)
            await pg.tap('#setupGo');await pg.wait_for_timeout(1200)
            ids3=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            check(ids3[4].startswith('place:starbucks') and ids3[3]==a3,f'[{mode}] removing it in My day leaves Starbucks after {n3}')
            # a ride already in the day, put in the last gap: a second ride on it, at the end
            await openList(pg);last=await pg.evaluate("__map.STOPS.length-1")
            await pg.locator(f'#list [data-ins="{last}"]').scroll_into_view_if_needed();await pg.tap(f'#list [data-ins="{last}"]');await pg.wait_for_timeout(500)
            await pg.fill('#fq','stardust');await pg.wait_for_timeout(300);await pg.tap('#fres .fr .fgo');await pg.wait_for_timeout(900)
            ids4=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            check(ids4[-1]=='again:stardust:2',f'[{mode}] Stardust Racers again, added after the last stop, is the last stop ({ids4[-1]})')
            # no + before what is already done
            await pg.evaluate("__map.markDone&&__map.markDone(1);0");await pg.wait_for_timeout(500);await openList(pg)
            fi=await pg.evaluate("Math.min(...[...document.querySelectorAll('#list .ins')].map(b=>+b.dataset.ins))")
            check(fi>=1,f'[{mode}] after a stop is done the first + is after it ({fi})')
            check(not errs,f'[{mode}] no page errors {errs[:2]}')
            await ctx.close()
        # home: pencil, My day, Add a stop opens the map search
        ctx,pg,errs=await page(b,'standby','http://localhost:8765/index.html')
        await pg.tap('#hVis .ved');await pg.wait_for_timeout(700)
        await pg.tap('#hPage [data-myday]');await pg.wait_for_timeout(900)
        ad=pg.locator('#setupBody [data-addstop]');await ad.scroll_into_view_if_needed();await ad.tap();await pg.wait_for_timeout(900)
        check(await pg.evaluate("document.getElementById('home').hidden") and await pg.is_visible('#find') and await pg.evaluate("__map.picking"),'from home, My day > Add a stop opens the map search')
        await pg.screenshot(path='insert_home_pick.png')
        await pg.fill('#fq','starbucks');await pg.wait_for_timeout(300);await pg.tap('#fres .fr .fgo');await pg.wait_for_timeout(900)
        check(await pg.is_visible('#setup') and await pg.locator('#setupBody .own').count()==1,'picking a place returns to My day with it listed')
        check(not errs,f'[home] no page errors {errs[:2]}')
        await ctx.close();await b.close()
    sys.exit(0 if ok else 1)
if __name__=="__main__": asyncio.run(main())
