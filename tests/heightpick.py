# Height limits only suggest (Sergiy 2026-12-22): "individual rides must still be allowed to be selected, as there can be a
# family where parents swap or simply one person goes to a ride while others wait". The shortest-rider choice still takes
# rides out of the picks, but any of them can be ticked again and then stays in the plan. Run from tests/, site at :8765.
import asyncio,datetime,sys
from helpers import route,SEED,mday,GO
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map';ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    if 'api.weather.gov' in rt.request.url or 'themeparks.wiki' in rt.request.url: return await rt.abort()
    return await route(rt)
SAVED="JSON.parse(localStorage.getItem('parkSetup:epic-universe')).rides"
PLAN="__map.STOPS.map(s=>s.id)"
async def ready(pg):
    for i in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    await pg.wait_for_timeout(1500)
async def box(pg,id): return await pg.evaluate(f"(()=>{{const x=document.querySelector('#setup input[data-id=\"{id}\"]'),l=x.closest('label');return {{on:x.checked,dis:x.disabled,off:l.classList.contains('off'),t:l.innerText.replace(/\\s+/g,' ')}}}})()")
async def tap(pg,id): await pg.click(f'label.sit:has([data-id="{id}"]) .snm');await pg.wait_for_timeout(250)
async def height(pg,label): await pg.click(f'#setup [data-h]:text-is("{label}")');await pg.wait_for_timeout(250)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for w,h,scheme in ((412,915,'dark'),(375,812,'light')):
            ctx=await b.new_context(viewport={'width':w,'height':h},device_scale_factor=2,color_scheme=scheme,timezone_id='America/New_York')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));T=f'[{w} {scheme}] '
            await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-22T20:00:00-05:00'))
            await pg.add_init_script(SEED+"if(!localStorage.getItem('parkDay:epic-universe'))localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'2026-12-23'}));localStorage.setItem('epicMode','standby')")
            await pg.route('**/*',r);await pg.goto(URL);await ready(pg)
            await pg.evaluate("__map.openSetup()");await pg.wait_for_timeout(400);await mday(pg,'rides')
            await height(pg,'Under 34 in')
            s=await box(pg,'stardust');check(not s['on'],T+f'a small child takes Stardust Racers out of the picks ({s})')
            check(not s['dis'] and not s['off'],T+'but it can still be ticked')
            check('Too short' in s['t'],T+'and is marked too short for the shortest rider')
            await tap(pg,'stardust');s=await box(pg,'stardust')
            check(s['on'] and 'Shortest rider waits' in s['t'],T+f'ticking it works, and it says the shortest rider waits ({s["t"]})')
            check(await pg.locator('#setup [data-rep="stardust"]').count()==1,T+'a ticked one can be ridden again like any other ride')
            fit=await pg.evaluate("[...document.querySelectorAll('#setup label.sit')].filter(l=>l.scrollWidth>l.clientWidth+1).length");check(fit==0,T+'no row runs over its edge')
            if len(sys.argv)>1:
                await pg.evaluate("document.querySelector('#setup input[data-id=\"stardust\"]').closest('label').scrollIntoView({block:'center'})");await pg.wait_for_timeout(300);await pg.screenshot(path=f'{sys.argv[1]}/height-{w}-{scheme}.png')
            await height(pg,'34 to 39 in');s=await box(pg,'stardust');y=await box(pg,'yoshi')
            check(s['on'] and y['on'],T+"it stays ticked at another height, and Yoshi's Adventure (34 in) comes back")
            await height(pg,'Under 34 in');s=await box(pg,'stardust');y=await box(pg,'yoshi');check(s['on'] and not y['on'],T+'and back again')
            await pg.evaluate(GO);await pg.wait_for_timeout(1500)
            sv=await pg.evaluate(SAVED);pl=await pg.evaluate(PLAN)
            check('stardust' in sv and 'stardust' in pl,T+f'it is in the saved picks and in the plan ({pl})')
            check('monsters' not in pl and 'mario' not in pl,T+'the other rides over the limit stay out')
            await pg.reload();await ready(pg);check('stardust' in await pg.evaluate(PLAN),T+'and is still there after a restart')
            await pg.evaluate("__map.openSetup()");await pg.wait_for_timeout(400);await mday(pg,'rides')
            check((await box(pg,'stardust'))['on'],T+'My day shows it ticked')
            await pg.click('#setup [data-preset="all"]');await pg.wait_for_timeout(250);check(not (await box(pg,'stardust'))['on'],T+'the Everything quick pick still leaves out what the shortest rider cannot do')
            await tap(pg,'stardust');await tap(pg,'stardust');await pg.evaluate(GO);await pg.wait_for_timeout(1200)
            check('stardust' not in await pg.evaluate(PLAN),T+'unticking takes it out')
            # from the map's search: adding it works too
            await pg.evaluate("__map.addStopFrom(__map.PACK.attractions.filter(a=>a.id==='stardust').map(a=>({sid:a.id,n:a.name,k:'Ride'}))[0])");await pg.wait_for_timeout(1000)
            check('stardust' in await pg.evaluate(PLAN),T+'adding it from search works')
            say=await pg.evaluate("document.body.innerText");check('shortest rider waits' in say,T+'and the notice says the shortest rider waits')
            # a new visit keeps who is in the group: only the rides that fit start ticked
            await pg.evaluate("__map.openDay('2026-12-29')");await pg.wait_for_timeout(1200);await mday(pg,'rides')
            s=await box(pg,'stardust');c=await box(pg,'carousel');check(not s['on'] and not s['dis'] and c['on'],T+'a new visit starts with the rides that fit, the rest can be ticked')
            await height(pg,'Everyone 48 in+');check((await box(pg,'stardust'))['on'],T+'and they come back when everyone is tall enough')
            check(not errs,T+f'no page errors {errs[:2]}')
            await ctx.close()
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
sys.exit(0 if ok else 1)
