# Visit day: old days become calendar visits, Start a new day, switching dates, legacy progress migration.
# Run from tests/ with the site served at :8765.
import asyncio,json
from helpers import route2,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def loaded(pg):
    for i in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    await pg.wait_for_timeout(1200)
async def page(b,init,scheme='dark'):
    ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York')
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.add_init_script(SEED);await pg.add_init_script("if(!sessionStorage.getItem('seeded')){sessionStorage.setItem('seeded','1');"+init+"}")
    await pg.route('**/*',route2);await pg.goto(URL);await loaded(pg);return ctx,pg,errs
done=lambda pg: pg.evaluate("Object.keys(JSON.parse(localStorage.getItem('parkDone:epic-universe:'+__map.VDAY.date)||'{}')).length")
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        old="localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'2026-12-01'}));localStorage.setItem('parkDone:epic-universe:2026-12-01',JSON.stringify({drr:610,wing:650}));localStorage.setItem('epicCar',JSON.stringify({x:1100,y:700,t:1}));"
        ctx,pg,errs=await page(b,old)
        today=await pg.evaluate("PLANSETUP.todayIn('America/New_York')")
        check(not await pg.is_visible('#dayBan'),'no new-day banner: the calendar replaces it')
        check(await pg.evaluate("__map.VDAY.date")=='2026-12-01' and await done(pg)==2,'the earlier day with progress opens as it was')
        check(await pg.evaluate("HOME.visits.visits.map(v=>v.date).join()")=='2026-12-01','the earlier day with progress became a calendar visit')
        await pg.click('#lySetup');await pg.click('[data-newday]');await pg.wait_for_timeout(400)
        check(await pg.is_visible('#setup') and await pg.get_attribute('[data-newday]','aria-pressed')=='true','New day opens the sheet in new-day mode')
        check(await pg.input_value('#sDate')==today,'date set to today')
        note=await pg.inner_text('.snew');print('note:',note);check('stays saved' in note and 'car spot' in note,'explains what happens to old progress and the car')
        await pg.screenshot(path='day_newday_sheet.png')
        await pg.click('[data-preset="family"]');await pg.click('#setupGo');await pg.wait_for_timeout(1800)
        check(await pg.evaluate("__map.VDAY.date")==today,'day is now today')
        check(await done(pg)==0,'nothing done on the new day')
        check(await pg.evaluate("localStorage.getItem('epicCar')") is None,'yesterday\'s car spot cleared')
        check(await pg.evaluate("Object.keys(JSON.parse(localStorage.getItem('parkDone:epic-universe:2026-12-01'))).length")==2,'old day progress kept under its date')
        check('stardust' not in await pg.evaluate("__map.STOPS.map(s=>s.id)"),'new picks applied')
        msg=await pg.inner_text('#gpsmsg');check(msg.startswith('New day'),f'message: {msg}')
        # edit the day: switch back to Dec 1, its progress returns
        await pg.click('#lySetup');await pg.fill('#sDate','2026-12-01');await pg.dispatch_event('#sDate','change');await pg.wait_for_timeout(300)
        note=await pg.inner_text('.snew');check('progress comes back' in note,f'switch note: {note}')
        await pg.click('#setupGo');await pg.wait_for_timeout(1500)
        check(await pg.evaluate("__map.VDAY.date")=='2026-12-01' and await done(pg)==2,'switching to Dec 1 brings its 2 done stops back')
        # back to today, finish one stop, then start the same day over
        await pg.click('#lySetup');await pg.fill('#sDate',today);await pg.dispatch_event('#sDate','change');await pg.click('#setupGo');await pg.wait_for_timeout(1500)
        await pg.evaluate("__map.pick(1)");await pg.click('#done');await pg.wait_for_timeout(1500)
        check(await done(pg)==1,'one stop done today')
        await pg.click('#lySetup');await pg.click('[data-newday]');await pg.wait_for_timeout(300)
        note=await pg.inner_text('.snew');check('clears the 1 finished stop' in note,f'restart note: {note}')
        await pg.click('#setupGo');await pg.wait_for_timeout(1500)
        check(await done(pg)==0,'starting today over clears today\'s progress')
        check(await pg.evaluate("__map.STOPS.length")==15,'starting over resets picks to everything')
        await pg.reload();await loaded(pg)
        check(not await pg.is_visible('#dayBan') and not await pg.is_visible('#setup'),'no prompts after reload')
        plan=await pg.evaluate("document.querySelector('#plan .plantop').innerText");print('plan line:',plan)
        check(errs==[],f'no page errors {errs[:3]}');await ctx.close()
        # past day with nothing done: quietly moves to today
        ctx,pg,errs=await page(b,"localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'2026-11-20'}));")
        check(not await pg.is_visible('#dayBan') and await pg.evaluate("HOME.visits.visits.length")==0,'an empty past day is not added to the calendar')
        await ctx.close()
        # planned future day: kept, no prompt
        ctx,pg,errs=await page(b,"localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'2099-12-19'}));")
        check(not await pg.is_visible('#dayBan') and await pg.evaluate("__map.VDAY.date")=='2099-12-19','a planned future day is kept')
        check(await pg.evaluate("HOME.visits.visits.map(v=>v.date).join()")=='2099-12-19','and shows on the calendar')
        await ctx.close()
        # progress saved by the previous version moves into the current day
        ctx,pg,errs=await page(b,"localStorage.setItem('epicDay1219doneById',JSON.stringify({drr:600,wing:640,fyre:670}));")
        check(await done(pg)==3 and await pg.evaluate("localStorage.getItem('epicDay1219doneById')") is None,'old-version progress migrated once')
        check(errs==[],f'no page errors {errs[:3]}');await ctx.close()
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
