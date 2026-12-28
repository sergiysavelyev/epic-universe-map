# Sergiy (2026-12-27): "Why are Starbucks not available in the extra stops?" In every park, Extra stops > Add a stop lists the
# park's Starbucks without a search, "starbucks" and "coffee" find them (Disney's go by the café's own name on the map), and
# adding one puts it in the day. Run from tests/ with the site served at :8765 (or BASE=...). PARKS=epcot,... runs some.
import asyncio,datetime,json,os
from helpers import route,FITOFF,mday,GO
from twoparks import NODRAW
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/')
# checked 2026-12-27: wdwnt.com breakfast list (December 2026), orlandoinformer.com, themagicforless.com Universal guide
WANT={'epic-universe':['Starbucks by','Starbucks by'],'universal-studios-florida':['Starbucks','Starbucks at CityWalk'],'islands-of-adventure':['Starbucks','Starbucks at CityWalk'],
 'animal-kingdom':['Creature Comforts (Starbucks)'],'epcot':['Connections Café (Starbucks)'],
 'hollywood-studios':['The Trolley Car Café (Starbucks)'],'magic-kingdom':['Main Street Bakery (Starbucks)']}
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
async def r(rt):
    if 'api.weather.gov' in rt.request.url or 'themeparks.wiki' in rt.request.url: return await rt.abort()
    return await route(rt)
ROWS="[...document.querySelectorAll('#sres [data-padd] b')].map(b=>b.textContent)"
def match(got,want):
    left=list(got)
    for w in sorted(want,key=len,reverse=True):
        m=next((g for g in left if g.startswith(w)),None)
        if m is None: return False
        left.remove(m)
    return True
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for park in (os.environ.get('PARKS') or ','.join(WANT)).split(','):
            want=WANT[park];ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=2,color_scheme='dark',has_touch=True,is_mobile=True,timezone_id='America/New_York')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-29T09:00:00-05:00'))
            await pg.add_init_script(NODRAW);await pg.add_init_script(FITOFF)
            await pg.add_init_script(f"if(!localStorage.getItem('parkSetup:{park}'))localStorage.setItem('parkSetup:{park}',JSON.stringify({{v:1,rides:null,stay:'elsewhere',arrival:'drive'}}))")
            await pg.route('**/*',r);await pg.goto(BASE+('index.html' if park=='epic-universe' else park+'.html')+'#map')
            await pg.wait_for_function('window.__map');await pg.clock.run_for(1500);await pg.wait_for_timeout(100)
            async def add():
                await pg.evaluate("__map.openSetup()");await pg.clock.run_for(500);await mday(pg,'stops');await pg.click('[data-addstop]');await pg.clock.run_for(300)
            await add();got=await pg.evaluate(ROWS)
            check(match([g for g in got if 'Starbucks' in g],want) and sum('Starbucks' in g for g in got)==len(want),f'{park}: listed without a search: {[g for g in got if "Starbucks" in g]}')
            await pg.screenshot(path=f'starbucks_{park}.png')
            for q in ('starbucks','Coffee'):
                await pg.fill('#sq',q);await pg.clock.run_for(200);got=await pg.evaluate(ROWS)
                check(match(got,want),f'{park}: "{q}" finds {got}')
            await pg.fill('#sq','starbucks');await pg.clock.run_for(200);n=await pg.locator('#sres [data-padd]').count()
            for i in range(n):
                if i: await add();await pg.fill('#sq','starbucks');await pg.clock.run_for(200)
                await pg.locator('#sres [data-padd]').nth(i).click();await pg.clock.run_for(300);await pg.evaluate(GO);await pg.clock.run_for(1500)
            own=await pg.evaluate("__map.STOPS.filter(s=>s.place).map(s=>[s.place.name,s.place.dining,s.xy])")
            check(n==len(want) and match([o[0] for o in own],want) and all(o[1] for o in own),f'{park}: added to the day: {own}')
            if park in ('universal-studios-florida','islands-of-adventure'): check(await pg.evaluate("__map.STOPS[1].place&&__map.STOPS[1].place.name")==want[1]+' (before the gate)','the one before the gate comes first')
            legs=await pg.evaluate("__map.STOPS.map((s,k)=>[k,s]).filter(x=>x[1].place).map(x=>[x[0],__map.STOPS.length,__map.LEGS.length,(__map.LEGS[x[0]-1]||{}).m])")
            check(all(x[3] is not None and 0<=x[3]<1500 for x in legs),f'{park}: walks to them {legs} m')
            check(not errs,f'{park}: no page errors {errs[:2]}');await ctx.close()
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
