# Your own stops: add any mapped place (a coffee shop) from search on the map or from My day,
# plan a ride more than once, remove and skip them. Run from tests/ with the site served at :8765.
import asyncio,datetime,sys
from helpers import mday,route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    if 'themeparks.wiki' in rt.request.url or 'weather.gov' in rt.request.url: return await rt.abort()
    return await route(rt)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for mode in ('standby','express'):
            ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,has_touch=True,is_mobile=True,timezone_id='America/New_York')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-10T10:00:00-05:00'))
            await pg.add_init_script(SEED+f";localStorage.setItem('epicMode','{mode}');localStorage.setItem('parkDay:epic-universe',JSON.stringify({{v:1,date:'2026-12-19',askedOn:'2026-12-10'}}))")
            await pg.route('**/*',r);await pg.goto(URL)
            for i in range(60):
                await pg.wait_for_timeout(400)
                if not await pg.is_visible('#loadmsg'): break
            await pg.wait_for_timeout(1200)
            n0=await pg.evaluate("__map.STOPS.length")
            # map: search, then + adds Starbucks
            await pg.click('#lyFind');await pg.wait_for_timeout(700)
            await pg.fill('#fq','starbucks');await pg.wait_for_timeout(200)
            add=pg.locator('#fres .fadd').first
            check(await add.count()==1 and 'Add Starbucks' in (await add.get_attribute('aria-label') or ''),f'[{mode}] search shows + to add Starbucks')
            await add.click();await pg.wait_for_timeout(500)
            ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            k=next((i for i,x in enumerate(ids) if x.startswith('place:starbucks')),-1)
            check(len(ids)==n0+1 and k>0,f'[{mode}] Starbucks is now stop {k} of the plan')
            st=await pg.evaluate(f"__map.STEPS[{k}]")
            check(st['short'].startswith('Starbucks by ') and 'Stay ~' in st['meta'],f'[{mode}] its stop says how long, marked ~ as an estimate: {st["meta"]}')
            check('Added Starbucks' in await pg.inner_text('#gpsmsg') and 'around' in await pg.inner_text('#gpsmsg'),f'[{mode}] a notice says it was added and when')
            check('in your day' in (await pg.locator('#fres .fadd').first.get_attribute('aria-label') or ''),f'[{mode}] the + turns into a check')
            # the plan card lists it
            check('Starbucks' in await pg.evaluate("__map.daySum()"),f'[{mode}] day summary names Starbucks')
            # times stay in order
            ts=await pg.evaluate("__map.STEPS.slice(1).map(s=>s.time)")
            def mn(t):
                h,m=t.split(' ')[0].split(':');return int(h)%12*60+int(m)+(720 if t.endswith('PM') else 0)
            mm=[mn(t) for t in ts if ':' in t]
            check(all(a<=b for a,b in zip(mm,mm[1:])),f'[{mode}] stop times stay in order')
            await pg.evaluate("document.getElementById('findX').click();0");await pg.wait_for_timeout(300)
            # My day: ride Stardust Racers twice
            await pg.click('#lySetup');await pg.wait_for_timeout(500);await mday(pg,'rides')
            rep=pg.locator('[data-rep="stardust"]')
            check(await rep.count()==1,f'[{mode}] My day has a ride-again button on chosen rides')
            await rep.click();await pg.wait_for_timeout(200)
            check('2×' in await pg.locator('[data-rep="stardust"]').inner_text() and await pg.locator('[data-id="stardust"]').is_checked(),f'[{mode}] it shows 2× and keeps the ride ticked')
            await mday(pg,'meal');check('Starbucks' in await pg.inner_text('#setupBody'),f'[{mode}] Meal lists Starbucks under snacks and drinks')
            await pg.click('#setupBack');await pg.wait_for_timeout(300);await mday(pg,'stops');check('Starbucks' not in await pg.inner_text('#setupBody'),f'[{mode}] Extra stops leaves food to Meal')
            # Add a stop from My day: same search, tap a shop, back to My day
            await pg.click('[data-addstop]');await pg.wait_for_timeout(600)
            check(await pg.evaluate("__map.setupOpen") and not await pg.is_visible('#find') and await pg.is_visible('#sq'),f'[{mode}] Add a stop searches inside My day, not on the map')
            await pg.fill('#sq','mario motors');await pg.wait_for_timeout(200)
            check(await pg.locator('#sres .sres').count()>=1,f'[{mode}] search finds the shop')
            await pg.locator('#sres .sres').first.click();await pg.wait_for_timeout(400)
            check(await pg.evaluate("document.getElementById('setup').dataset.page")=='where' and await pg.locator('.wopt').count()>3,f'[{mode}] then asks where in the day it goes')
            await pg.locator('.wopt').first.click();await pg.wait_for_timeout(400)
            check(await pg.evaluate("document.getElementById('setup').dataset.page")=='stops' and 'Mario Motors' in await pg.inner_text('#setupBody') and 'fits best' in await pg.inner_text('#setupBody'),f'[{mode}] Where it fits best puts it on the Extra stops list')
            await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(700)
            ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            check('again:stardust:2' in ids and any(x.startswith('place:mario-motors') for x in ids),f'[{mode}] the plan has Stardust Racers twice and Mario Motors')
            i1=ids.index('stardust');i2=ids.index('again:stardust:2')
            check(i2>i1,f'[{mode}] ride 2 comes after ride 1')
            msg=await pg.inner_text('#gpsmsg');check('Mario Motors' in msg and 'Stardust Racers 2 times' in msg,f'[{mode}] update notice: {msg}')
            sv=await pg.evaluate("JSON.parse(localStorage.getItem('parkSetup:epic-universe')).adds.map(x=>x.id)")
            check(len(sv)==3,f'[{mode}] saved on the phone: {sv}')
            # skip the repeat from its stop card
            await pg.evaluate(f"__map.pick({i2});0");await pg.wait_for_timeout(300)
            check(await pg.locator('#infoBody [data-adj=skip]').count()==0 and 'Remove' in await pg.inner_text('#infoBody'),f'[{mode}] your own stop says Remove, not Skip')
            await pg.evaluate("document.querySelector('#infoBody [data-adj=rm]').click();0");await pg.wait_for_timeout(500)
            ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            check('again:stardust:2' not in ids and 'stardust' in ids,f'[{mode}] removing ride 2 keeps ride 1')
            check('Removed' in await pg.inner_text('#toast') and await pg.inner_text('#toastU')=='Undo',f'[{mode}] the notice offers Undo')
            await pg.click('#toastU');await pg.wait_for_timeout(800)
            check('again:stardust:2' in await pg.evaluate("__map.STOPS.map(s=>s.id)"),f'[{mode}] Undo puts it back')
            await pg.evaluate(f"__map.pick(__map.STOPS.findIndex(s=>s.id==='again:stardust:2'));0");await pg.wait_for_timeout(300)
            await pg.evaluate("document.querySelector('#infoBody [data-adj=rm]').click();0");await pg.wait_for_timeout(500)
            check('again:stardust:2' not in await pg.evaluate("__map.STOPS.map(s=>s.id)"),f'[{mode}] removed again')
            await pg.evaluate("document.getElementById('toast').classList.remove('show')")
            # reload keeps the stops
            await pg.reload()
            for i in range(60):
                await pg.wait_for_timeout(400)
                if not await pg.is_visible('#loadmsg'): break
            await pg.wait_for_timeout(800)
            ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            check(sum(1 for x in ids if x.startswith('place:'))==2,f'[{mode}] after a reload both places are still planned')
            # remove one from My day
            await pg.click('#lySetup');await pg.wait_for_timeout(500);await mday(pg,'stops')
            await pg.locator('#setupBody .srm').first.click();await pg.wait_for_timeout(200)
            await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(600)
            ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            check(sum(1 for x in ids if x.startswith('place:'))==1,f'[{mode}] removing it in My day takes it out of the plan')
            if mode=='standby': await pg.screenshot(path='stops_plan.png')
            check(not errs,f'[{mode}] no page errors {errs[:2]}')
            await ctx.close()
        await b.close()
asyncio.run(main());sys.exit(0 if ok else 1)
