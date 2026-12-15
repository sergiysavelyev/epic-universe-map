# Put a stop where you want it in the day: My day > Extra stops > Add a stop > search > Where in your day.
# Also: the day list's Add a stop row, My day opened from Home (no map), food unselect, Home first at start.
# Run from tests/ with the site served at :8765.
import asyncio,datetime,sys
from helpers import mday,route,SEED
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
async def place(pg,q,k):
    """search q in My day and put the first result after stop k (None = where it fits best)"""
    await mday(pg,'stops');await pg.click('[data-addstop]');await pg.wait_for_timeout(300)
    await pg.fill('#sq',q);await pg.wait_for_timeout(200);nm=await pg.evaluate("document.querySelector('#sres .sres b').textContent")
    await pg.locator('#sres .sres').first.click();await pg.wait_for_timeout(300)
    sel='.wopt[data-after=""]' if k is None else f'.wopt[data-after="{await pg.evaluate(f"__map.STOPS[{k}].id")}"]'
    await pg.locator(sel).scroll_into_view_if_needed();await pg.click(sel);await pg.wait_for_timeout(300)
    return nm
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for mode in ('standby','express'):
            ctx,pg,errs=await page(b,mode,'http://localhost:8765/index.html#map')
            a3,a4=await pg.evaluate("[__map.STOPS[3].id,__map.STOPS[4].id]")
            n3,n4=await pg.evaluate("[__map.STEPS[3].short,__map.STEPS[4].short]")
            await pg.click('#lySetup');await pg.wait_for_timeout(400)
            nm=await place(pg,'starbucks',3)
            txt=await pg.inner_text('#setupBody')
            check(await pg.evaluate("document.getElementById('setup').dataset.page")=='stops' and 'Starbucks' in txt and f'After {n3}' in txt,f'[{mode}] Extra stops lists Starbucks, after {n3}')
            await pg.click('#setupGo');await pg.wait_for_timeout(1200)
            ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            check(ids[3]==a3 and ids[4].startswith('place:starbucks') and (mode=='standby' or ids[5]==a4),f'[{mode}] Starbucks is stop 4, right after {n3}')
            # a second stop in the same spot goes before Starbucks
            await pg.click('#lySetup');await pg.wait_for_timeout(400)
            nm=await place(pg,'shop',3);await pg.click('#setupGo');await pg.wait_for_timeout(1200)
            ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            check(ids[3]==a3 and ids[4].startswith('place:') and not ids[4].startswith('place:starbucks') and ids[5].startswith('place:starbucks'),f'[{mode}] {nm} goes in the same spot, before Starbucks')
            # move Starbucks: tap it in Extra stops and pick another spot
            await pg.click('#lySetup');await pg.wait_for_timeout(400);await mday(pg,'stops')
            await pg.click('[data-where^="place:starbucks"]');await pg.wait_for_timeout(300)
            check(await pg.get_attribute('.wopt[aria-pressed="true"]','data-after')==ids[4],f'[{mode}] its current spot is ticked')
            a1=await pg.evaluate("__map.STOPS[1].id");await pg.click(f'.wopt[data-after="{a1}"]');await pg.wait_for_timeout(300)
            await pg.click('#setupGo');await pg.wait_for_timeout(1200)
            ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            check(ids[1]==a1 and ids[2].startswith('place:starbucks'),f'[{mode}] moved: Starbucks is now right after stop 1')
            # survives a reload
            await pg.reload()
            for i in range(60):
                await pg.wait_for_timeout(400)
                if not await pg.is_visible('#loadmsg'): break
            await pg.wait_for_timeout(800)
            check(await pg.evaluate("__map.STOPS.map(s=>s.id)")==ids,f'[{mode}] the order stays after reopening the app')
            # the day list ends with one Add a stop row that opens the same search
            await pg.evaluate("document.getElementById('info').classList.add('open');0");await pg.wait_for_timeout(300)
            check(await pg.locator('#list .ins').count()==0 and await pg.locator('#listAdd').count()==1,f'[{mode}] the day list has one Add a stop row, no + between rows')
            await pg.evaluate("document.getElementById('listAdd').click();0");await pg.wait_for_timeout(400)
            check(await pg.evaluate("__map.setupOpen") and await pg.is_visible('#sq'),f'[{mode}] it opens Add a stop in My day')
            await pg.click('#setupBack');await pg.wait_for_timeout(200)
            # food: a chosen place can be unselected by tapping it again; the meal can be switched off
            await mday(pg,'meal');await pg.click('label.fopt:has(input[value="mead-hall"])');await pg.wait_for_timeout(200)
            check(await pg.is_checked('input[name=fplace][value="mead-hall"]'),f'[{mode}] picking a food place ticks it')
            await pg.click('label.fopt:has(input[value="mead-hall"])');await pg.wait_for_timeout(200)
            check(await pg.is_checked('input[name=fplace][value=""]'),f'[{mode}] tapping it again goes back to Any food spot')
            await pg.click('label.swrow');await pg.wait_for_timeout(200)
            check(await pg.locator('#foodBox').count()==0 and not await pg.is_checked('label.swrow input[data-id="lunch"]'),f'[{mode}] the meal switch turns the meal stop off')
            await pg.click('#setupGo');await pg.wait_for_timeout(1200)
            check('lunch' not in await pg.evaluate("__map.STOPS.map(s=>s.id)"),f'[{mode}] and the plan has no meal stop')
            check(not errs,f'[{mode}] no page errors {errs[:2]}')
            await ctx.close()
        # home: pencil, My day, Extra stops, Add a stop: all inside the sheet, the map stays hidden
        ctx,pg,errs=await page(b,'standby','http://localhost:8765/index.html')
        check(await pg.evaluate("!document.documentElement.classList.contains('boot')") and await pg.is_visible('#home'),'the app opens on Home')
        await pg.tap('#hVis .ved');await pg.wait_for_timeout(700)
        await pg.tap('#hPage [data-myday]');await pg.wait_for_timeout(900)
        await place(pg,'starbucks',None)
        check(not await pg.evaluate("document.getElementById('home').hidden") and not await pg.is_visible('#find') and await pg.locator('#setupBody .own').count()==1,'from Home, Add a stop stays in My day and lists the place')
        check(not errs,f'[home] no page errors {errs[:2]}')
        await ctx.close();await b.close()
    sys.exit(0 if ok else 1)
if __name__=="__main__": asyncio.run(main())
