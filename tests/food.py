# Food stop picker: place, time slot, ordering ahead and reservations feeding both plans.
# Run from tests/ with the site served at :8765 (python3 -m http.server 8765 from the repo root).
import asyncio,json,datetime
from helpers import mday,route,LIVEJ,SEED,GO
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
LIVEF={"liveData":LIVEJ["liveData"]+[{"name":"Pizza Moon","entityType":"RESTAURANT","status":"OPERATING","queue":{"STANDBY":{"waitTime":25}}}]}
async def routeF(r):
    if 'themeparks.wiki' in r.request.url: return await r.fulfill(status=200,content_type='application/json',body=json.dumps(LIVEF),headers={'access-control-allow-origin':'*'})
    return await route(r)
async def loaded(pg):
    for i in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    await pg.wait_for_timeout(1200)
step=lambda pg: pg.evaluate("(()=>{const k=__map.STOPS.findIndex(s=>s.id==='lunch');return k<0?null:Object.assign({k,xy:__map.STOPS[k].xy,ids:__map.STOPS.map(s=>s.id)},__map.STEPS[k])})()")
async def setup(pg): await pg.click('#lySetup');await pg.wait_for_timeout(300);await mday(pg,'meal');await pg.locator('#foodBox').scroll_into_view_if_needed()
async def go(pg): await pg.evaluate(GO);await pg.wait_for_timeout(2000)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for name,vp,scheme in [('s25',{'width':412,'height':915},'dark'),('iphone',{'width':390,'height':844},'light')]:
            ctx=await b.new_context(viewport=vp,device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            # 9:30 AM park time on a park day, so the smart plan starts at opening
            await pg.clock.install(time=datetime.datetime(2026,12,19,14,30,tzinfo=datetime.timezone.utc))
            await pg.add_init_script(SEED);await pg.route('**/*',routeF);await pg.goto(URL);await loaded(pg)
            d=await step(pg);check(d['title'].startswith('Lunch (Pizza Moon'),f'{name}: default lunch stop unchanged')
            await setup(pg)
            check(await pg.is_visible('#foodBox'),'food picker shows under the lunch break')
            n=await pg.locator('input[name=fplace]').count();nm=await pg.evaluate("[...document.querySelectorAll('input[name=fplace]')].map(x=>x.closest('label').textContent).join('|')")
            check(n>=15 and 'Frosty Moon' not in nm and 'Bar Zenith' not in nm,f'lists the meal places, not snacks or bars ({n})')
            check(await pg.locator('label.fopt:has(input[value="mead-hall"]) [aria-label="Mobile order"]').count()==1,'a mobile order place shows the phone icon')
            check(await pg.locator('label.fopt:has(input[value="atlantic"]) [aria-label="Takes reservations"]').count()==1,'a place that takes reservations shows the calendar icon')
            check(await pg.locator('[data-fsvc]').count()==0 and 'est.' not in await pg.inner_text('#foodBox'),'no filter chips or wait guesses: one plain list')
            await pg.click('label.fopt:has(input[value="mead-hall"])');await pg.wait_for_timeout(200)
            check(await pg.is_visible('[data-fahead]'),'order-ahead option for a mobile order place')
            await pg.locator('[data-fahead]').scroll_into_view_if_needed();await pg.screenshot(path=f'food_{name}_picker.png')
            await go(pg)
            d=await step(pg)
            check(d['title']=='Lunch at Mead Hall' and d['short']=='Mead Hall','Express: the stop is the chosen place')
            check(abs(d['xy'][0]-744)<30 and abs(d['xy'][1]-460)<30,f'stop moved to Mead Hall on the map {d["xy"]}')
            check('Order ahead' in d['desc'] and 'Universal' not in d['desc'],'tells you to order ahead, with no app tips')
            check('lunch at Mead Hall' in await pg.evaluate("__map.daySum()"),'day summary names the place')
            # reservation at 6 PM
            await setup(pg);await pg.click('label.fopt:has(input[value="atlantic"])');await pg.wait_for_timeout(200)
            await pg.click('label.swrow:has([data-fresv])');await pg.wait_for_timeout(200)
            await pg.fill('#fat','18:00');await pg.dispatch_event('#fat','change');await pg.wait_for_timeout(200)
            check('dinner at Atlantic 6:00 PM' in await pg.inner_text('#setupSum'),'summary shows the reservation')
            check(await pg.is_disabled('[data-fslot="lunch"]'),'time slots step aside for a reservation')
            await pg.locator('#fat').scroll_into_view_if_needed();await pg.screenshot(path=f'food_{name}_reservation.png')
            await go(pg)
            d=await step(pg);print('express with reservation:',d['ids'],d['time'],d['meta'])
            t=d['time'];h,m=t.split(' ')[0].split(':');mins=(int(h)%12+(12 if 'PM' in t else 0))*60+int(m)
            check(d['badge']=='Reservation' and 'table at 6:00 PM' in d['meta'] and 960<=mins<=1090,f'Express: rides fit around the table and you get there on time ({t})')
            await pg.evaluate("__map.pick(__map.STOPS.findIndex(s=>s.id==='lunch'))");await pg.click('#now');await pg.wait_for_timeout(300)
            body=await pg.inner_text('#infoBody');check("Book a table" in body,'stop card links to reservations')
            await pg.screenshot(path=f'food_{name}_card.png')
            await pg.evaluate("document.getElementById('infoX').click()")
            # smart standby fits rides around the table
            await pg.click('#lySetup');await pg.wait_for_timeout(300);await pg.click('.seg label:has(input[value="standby"])');await go(pg);await pg.wait_for_timeout(1000)
            d=await step(pg);print('standby with reservation:',d['ids'],d['time'],d['meta'])
            check('table at 6:00 PM' in d['meta'],'Smart standby: meal fixed at the table time')
            t=d['time'];h,m=t.split(' ')[0].split(':');mins=(int(h)%12+(12 if 'PM' in t else 0))*60+int(m)
            check(1050<=mins<=1090,f'Smart standby: you get to the table on time ({t})')
            # dinner window, no particular place
            await setup(pg);await pg.click('label.fopt:has(input[name=fplace][value=""])');await pg.click('[data-fslot="dinner"]');await mday(pg);await pg.click('.seg label:has(input[value="express"])');await go(pg)
            d=await step(pg);print('dinner slot:',d['title'],d['time'])
            t=d['time'];h,m=t.split(' ')[0].split(':');mins=(int(h)%12+(12 if 'PM' in t else 0))*60+int(m)
            check(d['title'].startswith('Dinner') and 17*60<=mins<=19*60+30,f'Dinner slot moves the break to dinner time ({t})')
            await pg.reload();await loaded(pg)
            check((await pg.evaluate("__map.SETUP.food.slot"))=='dinner','food choice survives a reload')
            # back to the default: the original plan returns exactly
            await setup(pg);await pg.click('[data-fslot="lunch"]');await go(pg)
            d=await step(pg);t=d['time'];h,m=t.split(' ')[0].split(':');mins=(int(h)%12+(12 if 'PM' in t else 0))*60+int(m)
            check(d['title'].startswith('Lunch (Pizza Moon') and 11*60+30<=mins<=14*60+30,f'default choice restores the original lunch stop, in the lunch window ({t})')
            check(not errs,f'{name}: no page errors {errs[:3]}')
            await ctx.close()
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
