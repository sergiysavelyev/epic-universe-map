# Sergiy's steps (build 114 added nothing): map -> My day -> Extra stops -> Add a stop -> Starbucks ->
# leave "Where it fits best" as it is -> tap the footer button. Also with a Starbucks already in the day.
import asyncio,json,datetime
from helpers import route,SEED,mday
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    if 'api.weather.gov' in rt.request.url or 'themeparks.wiki' in rt.request.url: return await rt.abort()
    return await route(rt)
OWN="__map.STOPS.filter(s=>s.place).map(s=>s.place.name)"
async def add_starbucks(pg,which):
    await pg.evaluate("document.getElementById('toast').classList.remove('show')")
    await pg.click('#lySetup');await pg.wait_for_timeout(400);await mday(pg,'stops')
    await pg.click('[data-addstop]');await pg.wait_for_timeout(300)
    await pg.fill('#sq','starbucks');await pg.wait_for_timeout(400)
    await pg.locator('#sres [data-padd]').nth(which).click();await pg.wait_for_timeout(300)
    check(await pg.evaluate("document.getElementById('setup').dataset.page")=='where','the Where in your day page opens')
    check(await pg.locator('[data-after=""][aria-pressed="true"]').count()==1,'Where it fits best is the default')
    lab=await pg.inner_text('#setupGo');print('  footer:',lab)
    await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(1500)
    return lab
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for mode in ['express','standby']:
            ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,color_scheme='dark',timezone_id='America/New_York')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.clock.install(time=datetime.datetime.fromisoformat("2026-12-19T09:00:00-05:00"))
            await pg.add_init_script(SEED);await pg.add_init_script(f"localStorage.setItem('epicMode','{mode}')");await pg.route('**/*',r);await pg.goto(URL)
            for i in range(80):
                await pg.wait_for_timeout(400)
                if not await pg.is_visible('#loadmsg'): break
            await pg.wait_for_timeout(2500)
            lab=await add_starbucks(pg,0);own=await pg.evaluate(OWN);print(f'  [{mode}] own stops:',own)
            check(lab=='Add' and len(own)==1 and own[0].startswith('Starbucks by'),f'[{mode}] footer Add puts the Starbucks in the day')
            check(not await pg.is_visible('#setup'),f'[{mode}] and goes back to the map')
            k=await pg.evaluate("__map.STOPS.findIndex(s=>s.place)");check(await pg.evaluate("__map.S.step")==k,f'[{mode}] with the new stop selected')
            # the other Starbucks while one is already in the day
            await add_starbucks(pg,1);own2=await pg.evaluate(OWN);print(f'  [{mode}] own stops:',own2)
            check(len(own2)==2 and len(set(own2))==2,f'[{mode}] the second Starbucks is added too')
            # the same one again: Move, still one of each
            lab=await add_starbucks(pg,0);own3=await pg.evaluate(OWN)
            check(lab=='Move' and sorted(own3)==sorted(own2),f'[{mode}] picking one already in the day says Move and keeps one of each')
            check(await pg.evaluate("JSON.parse(localStorage.getItem('parkSetup:epic-universe')).adds.length")==2,f'[{mode}] saved on the phone')
            # other pages have no button: My day saves as you go
            await pg.click('#lySetup');await pg.wait_for_timeout(400);await mday(pg,'stops')
            check(not await pg.is_visible('#setupGo'),f'[{mode}] no Update button elsewhere (saves as you go)')
            await pg.keyboard.press('Escape');await pg.wait_for_timeout(300)
            check(not errs,f'[{mode}] no page errors '+str(errs[:3]))
            await ctx.close()
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
