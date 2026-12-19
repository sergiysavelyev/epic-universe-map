# Show times (Sergiy 2026-12-19: shows must follow the real schedule). On the visit day the plan uses the feed's times for
# that day, exactly; after the last one there is no made-up later show: the stop says "No more shows today". With no
# times in the feed, shows use the every-2-hours estimate, marked with ~. Run from tests/ with the site served at :8765.
import asyncio,json,datetime,sys
from helpers import route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
D='2026-12-19'
fails=[]
def ok(c,msg):
    print(('PASS ' if c else 'FAIL ')+msg)
    if not c: fails.append(msg)
NAMES=["Stardust Racers","Constellation Carousel","Dragon Racer's Rally","Hiccup's Wing Gliders","Fyre Drill","Harry Potter and the Battle at the Ministry™","Mario Kart™: Bowser's Challenge","Mine-Cart Madness™","Yoshi's Adventure™","Monsters Unchained: The Frankenstein Experiment","Curse of the Werewolf"]
SCHED={"schedule":[{"date":D,"type":"OPERATING","openingTime":D+"T09:00:00-05:00","closingTime":D+"T21:00:00-05:00"}]}
def feed(times):
    L=[{"name":n,"entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":20}}} for n in NAMES]
    sh={"name":"The Untrainable Dragon","entityType":"SHOW","status":"OPERATING"}
    if times is not None: sh["showtimes"]=[{"startTime":f"{D}T{t}:00-05:00"} for t in times]
    return {"liveData":L+[sh]}
async def run(b,clock,times):
    async def r(rt):
        u=rt.request.url
        if 'themeparks.wiki' in u: return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(SCHED if '/schedule' in u else feed(times)),headers={'access-control-allow-origin':'*'})
        if 'api.weather.gov' in u: return await rt.abort()
        return await route(rt)
    ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York')
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat(f'{D}T{clock}:00-05:00'))
    await pg.add_init_script(SEED+"localStorage.setItem('epicMode','standby');")
    await pg.route('**/*',r);await pg.goto(URL)
    for i in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    await pg.wait_for_timeout(2500)
    k=await pg.evaluate("__map.STOPS.findIndex(s=>s.id==='show1')")
    st=await pg.evaluate(f"(()=>{{const s=__map.STEPS[{k}];return {{time:s.time,meta:String(s.meta),badge:s.badge}}}})()")
    await ctx.close();return st,errs
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        st,e=await run(b,'10:00',['11:10','12:40','14:10','15:40']);print(' ',st)
        ok(any(f'Show at {t}' in st['meta'] for t in ('11:10 AM','12:40 PM','2:10 PM','3:40 PM')) and '~' not in st['meta'].split('Show at')[1][:2],'the show is planned at one of the posted times, no ~')
        ok(not e,f'no page errors {e[:2]}')
        st,e=await run(b,'16:00',['11:10','12:40','14:10','15:40']);print(' ',st)
        ok('No more shows today' in st['meta'] and st['time']=='','after the last posted show: no made-up later show')
        ok(not e,f'no page errors {e[:2]}')
        st,e=await run(b,'10:00',None);print(' ',st)
        ok('Show at ~' in st['meta'],'no times in the feed: an estimate, marked ~')
        ok(not e,f'no page errors {e[:2]}')
        await b.close()
    print('FAILED' if fails else 'All show time checks passed');sys.exit(1 if fails else 0)
asyncio.run(main())
