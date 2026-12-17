# Express plan: the park pack says which rides Express covers and that it is one use per ride.
# Rides it does not cover (Dragon Racer's Rally) and every repeat ride use the standby line, with standby timing.
import asyncio,json,datetime
from helpers import route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    u=rt.request.url
    if 'api.weather.gov' in u or 'themeparks.wiki' in u: return await rt.abort()
    return await route(rt)
ST="(id=>{const k=__map.STOPS.findIndex(s=>s.id===id);return k<0?null:{type:__map.STEPS[k].type,badge:__map.STEPS[k].badge,meta:__map.STEPS[k].meta,desc:__map.STEPS[k].desc}})"
ADDS=json.dumps([{"id":"again:mario:2","again":"mario"},{"id":"again:drr:2","again":"drr"}])
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,color_scheme='dark',timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat("2026-12-13T08:00:00-05:00"))
        await pg.add_init_script("localStorage.setItem('epicMode','express');localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'2026-12-13',askedOn:'2026-12-13'}));"
            "localStorage.setItem('parkSetup:epic-universe',JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null,adds:"+ADDS+"}))")
        await pg.add_init_script(SEED)
        await pg.route('**/*',r);await pg.goto(URL)
        for i in range(80):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(2000)
        d=await pg.evaluate(ST+"('drr')");m=await pg.evaluate(ST+"('mario')");m2=await pg.evaluate(ST+"('again:mario:2')");d2=await pg.evaluate(ST+"('again:drr:2')");st=await pg.evaluate(ST+"('stardust')")
        print('drr',d);print('mario',m);print('mario 2',m2);print('drr 2',d2)
        check(d and d['type']=='no' and d['badge']=='No Express','Dragon Racer\'s Rally: no Express, regular line (from the park pack)')
        check(m and m['type']=='ex' and m['badge']=='Express' and st['type']=='ex','covered rides use Express once')
        check(m and m['meta'].startswith('Express line and ride ~') and 'estimate' in m['meta'],'Express ride is timed with the pack\'s Express minutes, labelled an estimate')
        check(m2 and m2['type']=='no' and m2['badge']=='Ride again','repeat ride is a standby stop, not Express')
        check(m2 and m2['meta'].startswith('Join the line ~') and 'estimate' in m2['meta'],'repeat ride is timed with the standby line, labelled an estimate')
        check(m2 and 'one use per ride' in m2['desc'],'repeat card explains Express is one use per ride')
        check(d2 and d2['type']=='no' and d2['meta'].startswith('Join the line ~') and 'Express' not in d2['desc'],'repeat of a ride without Express is standby too, no Express note')
        k=await pg.evaluate("__map.STOPS.findIndex(s=>s.id==='again:mario:2')")
        check(await pg.evaluate(f"__map.STOPS.findIndex(s=>s.id==='mario')")<k,'repeat comes after the first ride')
        check(not errs,'no page errors '+str(errs[:3]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
