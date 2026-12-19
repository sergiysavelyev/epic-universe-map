# Sergiy 2026-12-19, third report (build 181, screenshot at 1:35 PM): inside the Untrainable Dragon theatre the map drew
# a walk from him back to its door. On the way in no GPS fix had landed within 40 m of the door with good accuracy
# (weak signal at the entrance), so the app never knew he had arrived. Rule now: inside the stop's own building, near
# its entrance, or in its line counts as arrived; after that no walk to that stop is drawn again until it is done,
# whatever GPS does (drift, lost fix, restart, re-plan). Only a later visit (ride again) gets a walk again.
import asyncio,datetime,math
from helpers import route,FITOFF
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
D='2026-12-19'
async def r(rt):
    u=rt.request.url
    if 'api.weather.gov' in u or 'themeparks.wiki' in u: return await rt.abort()
    return await route(rt)
INIT=(FITOFF+"localStorage.setItem('parkSetup:epic-universe:"+D+"',JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null}));"
      "localStorage.setItem('parkSetupSplit:epic-universe','1');localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'"+D+"',askedOn:'2026-12-18'}));"
      "localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'"+D+"',park:'epic-universe'}]}));localStorage.setItem('parkVisitsSeeded','1');"
      "localStorage.setItem('epicMode','standby');")
DOOR=[732,566]   # the show's entrance point on the map; the theatre (OSM way/931026593) is south of it
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York',permissions=['geolocation'],
                                geolocation={'latitude':28.4370,'longitude':-81.4440,'accuracy':6},has_touch=True,is_mobile=True)
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T13:20:00-05:00'))
        await pg.add_init_script(INIT);await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(7000)
        await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(1000)
        # everything before the show is done: the show is the next stop
        NX="__map.STEPS.findIndex((s,k)=>k>0&&__map.DONEID[__map.STOPS[k].id]===undefined)"
        await pg.evaluate("__map.markDone(0)");await pg.wait_for_timeout(150)
        for _ in range(20):
            n=await pg.evaluate(NX)
            if await pg.evaluate(f"__map.STOPS[{n}].id")=='show1': break
            await pg.evaluate(f"__map.markDone({n})");await pg.wait_for_timeout(150)
        k=await pg.evaluate("__map.STOPS.findIndex(s=>s.id==='show1')");await pg.evaluate(f"__map.pick({k})");await pg.wait_for_timeout(300)
        nxt=await pg.evaluate("__map.STEPS.findIndex((s,k)=>k>0&&__map.DONEID[__map.STOPS[k].id]===undefined)");print('show at',k,'next',nxt)
        LL=lambda x,y:pg.evaluate(f"__map.toLL({x},{y})")
        async def fix(x,y,acc,wait=1500): await ctx.set_geolocation(dict(await LL(x,y),accuracy=acc));await pg.wait_for_timeout(wait)
        line=lambda:pg.evaluate(f"__map.legPath({k-1}).length")
        # walking up: 46 m from the door with good GPS (not there yet), then weak GPS at the entrance (120 m accuracy)
        await fix(732,520,12);check(await line()>1,'on the way there: a walk to the show')
        await fix(731,570,120);await fix(728,575,140)
        # inside the theatre, good fix, ~50 m from the door point: this is where the walk came back before
        await fix(745,610,15)
        check(await line()==0 and bool(await pg.evaluate("__map.hereKey()")),'inside the theatre: arrived, no walk back to the door')
        await pg.screenshot(path='arrivedin.png')
        # GPS does odd things: drifts far with "good" accuracy, gets lost, comes back
        await fix(560,520,10);check(await line()==0,'GPS drifts 200 m away: still no walk to the show')
        await fix(745,610,400);check(await line()==0,'GPS lost (400 m): no walk either, not the planned one')
        # a re-plan (a ride later in the day is swapped) and a restart keep it
        await pg.evaluate(f"__map.moveStopTo({k+2},{k+1})");await pg.wait_for_timeout(600)
        check(await pg.evaluate("__map.STOPS[__map.S.step].id")=='show1' and await pg.evaluate(f"__map.legPath(__map.S.step-1).length")==0,'after a re-plan: still no walk to the show')
        await pg.reload();await pg.wait_for_timeout(7000);await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(1000)
        await fix(560,520,10)
        k2=await pg.evaluate("__map.S.step");print('after restart step',k2,await pg.evaluate(f"__map.STOPS[{k2}].id"))
        check(await pg.evaluate(f"__map.STOPS[{k2}].id")=='show1' and await pg.evaluate(f"__map.legPath({k2-1}).length")==0,'after a restart: still no walk to the show')
        # mark it done: the walk to the next stop starts from you
        await fix(745,610,15);await pg.evaluate(f"__map.markDone({k2})");await pg.wait_for_timeout(800)
        await fix(746,610,15,2000);n=await pg.evaluate("__map.S.step");lp=await pg.evaluate(f"__map.legPath({n-1})")
        print('next',await pg.evaluate(f"__map.STOPS[{n}].id"),len(lp))
        check(await pg.evaluate(f"__map.STOPS[{n}].id")!='show1' and len(lp)>1 and math.dist(lp[0],[746,610])<30,'after Mark done: a walk from you to the next stop')
        # another case: weak GPS near the door (accuracy 90 m) at 20 m counts as arrived too
        check(not errs,'no page errors '+str(errs))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
