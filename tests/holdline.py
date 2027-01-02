# The morning holding area (Sergiy 2026-12-19 and 2027-01-02): a mark on the map, never a stop, in every park whose pack has `holds`.
# It shows the area on the way to the day's first ride until you cross it, finish that ride, or the park has been open a while.
import asyncio,datetime,json,os,sys
from helpers import route,FITOFF,visit
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/')
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
IDS="__map.holdsNow().map(h=>h.id)"
async def at(b,when,park='epic-universe',setup=None,day=None,off='-05:00'):
    ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York');pg=await ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)))
    day=day or when[:10];await pg.clock.install(time=datetime.datetime.fromisoformat(when+':00'+off))
    s={'v':1,'rides':None,'arrival':'drive','riderIn':None,**(setup or {})}
    await pg.add_init_script("if(!localStorage.getItem('parkSetup:%s')){localStorage.setItem('parkSetup:%s',%s);localStorage.setItem('parkDay:%s',%s)};%s"%(park,park,json.dumps(json.dumps(s)),park,json.dumps(json.dumps({'date':day,'askedOn':when[:10]})),visit(day,park)))
    await pg.add_init_script(FITOFF)
    async def rr(rt):
        u=rt.request.url
        if 'themeparks.wiki' in u or 'weather.gov' in u: return await rt.abort()
        await route(rt)
    await pg.route('**/*',rr);await pg.goto(BASE+('index' if park=='epic-universe' else park)+'.html#map');await pg.wait_for_function('window.__map&&__map.STOPS.length>1',timeout=90000);await pg.clock.run_for(1500)
    return ctx,pg
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx,pg=await at(b,'2026-12-19T08:30',setup={'rides':['ministry','werewolf']});ev=pg.evaluate
        first=await ev("__map.STOPS[1].id");h=await ev("__map.holdsNow()[0]")
        want={'ministry':'berk-morning','werewolf':'nintendo-morning'}[first]
        check(h and h['id']==want,f'before opening: the area on the way to {first}');check(await ev("__map.STEPS[0].short")=='Gate','the first stop is called Gate')
        check(not await ev("__map.STEPS.some(s=>/holding/i.test(s.short+s.title))"),'it is not a stop in the plan')
        # a fix right at the line changes nothing; one well past it ends it, also after a restart
        pos=lambda m: f"__map.holdPass({h['xy'][0]+h['dir'][0]*m},{h['xy'][1]+h['dir'][1]*m},6)"
        await ev(pos(-15));await ev(pos(3));check(await ev(IDS)==[want],'still there while you wait at it')
        await ev(pos(25));check(await ev(IDS)==[],'gone once you have crossed it')
        await pg.reload();await pg.wait_for_function('window.__map&&__map.STOPS.length>1',timeout=90000);await pg.clock.run_for(1500);check(await ev(IDS)==[],'and still gone after a restart')
        await ev("localStorage.removeItem('parkHeld:epic-universe')");await pg.reload();await pg.wait_for_function('window.__map&&__map.STOPS.length>1',timeout=90000);await pg.clock.run_for(1500)
        check(len(await ev(IDS))==1,'there again on a fresh morning');await ev("__map.markDone(0)");check(len(await ev(IDS))==1,'the gate done: still ahead of you')
        await ev("__map.markDone(1)");check(await ev(IDS)==[],'gone once the first ride is done');check(not pg.errs,pg.errs[:2] or 'no page errors');await ctx.close()
        ctx,pg=await at(b,'2026-12-19T11:30');check(await pg.evaluate(IDS)==[],'not on a day that starts after opening');await ctx.close()
        ctx,pg=await at(b,'2026-12-19T21:00',day='2027-01-20');check(len(await pg.evaluate(IDS))==1,'shown the evening before, for a later visit');await ctx.close()
        # regular and early entry wait in different places; the back entrance has its own
        for name,setup,want in (('regular',{'rides':['testtrack']},'regular'),('hotel guest',{'rides':['testtrack'],'extra':{'early':True},'stay':'disney'},'early'),('by Skyliner',{'rides':['testtrack'],'arrival':'skyliner'},'gateway')):
            ctx,pg=await at(b,'2027-01-12T07:10','epcot',setup);used=await pg.evaluate("(__map.HOURS.used||[]).some(x=>x.when==='morning')")
            check(await pg.evaluate(IDS)==[want],f'EPCOT, {name} (early hour {used}): {want}');await ctx.close()
        ctx,pg=await at(b,'2027-01-12T07:10','blizzard-beach');check(await pg.evaluate(IDS)==[],'none in a park where none is known');check(not pg.errs,pg.errs[:2] or 'no page errors');await ctx.close()
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
asyncio.run(main())
