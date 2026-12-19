# Sergiy 2026-12-19 (build 186): Toadstool Cafe, already done, showed "Down right now. The plan puts it back in when it
# reopens." on Home. Finished stops are never "down" or "later", keep the time they were done, and never come back
# into the plan.
import asyncio,datetime,json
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
ST="JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null,food:{place:'toadstool',slot:'lunch',at:null,ahead:true}})"
INIT=(FITOFF+"localStorage.setItem('parkSetup:epic-universe:"+D+"',"+ST+");localStorage.setItem('parkSetup:epic-universe',"+ST+");"
      "localStorage.setItem('parkSetupSplit:epic-universe','1');localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'"+D+"',askedOn:'2026-12-18'}));"
      "localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'"+D+"',park:'epic-universe'}]}));localStorage.setItem('parkVisitsSeeded','1');"
      "localStorage.setItem('epicMode','standby');")
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York',has_touch=True,is_mobile=True)
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T11:00:00-05:00'))
        await pg.add_init_script(INIT);await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(7000)
        await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(1000);await pg.evaluate("__map.markDone(0)");await pg.wait_for_timeout(300)
        k=await pg.evaluate("__map.STOPS.findIndex(s=>s.id==='lunch')");await pg.evaluate(f"__map.markDone({k})");await pg.wait_for_timeout(300)
        n=await pg.evaluate("__map.STEPS.findIndex((s,k)=>k>0&&__map.DONEID[__map.STOPS[k].id]===undefined)");await pg.evaluate(f"__map.markDone({n})");await pg.wait_for_timeout(300)
        await pg.clock.fast_forward(20*60000);await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(1500)
        L=await pg.evaluate("__map.dayList().filter(x=>x.done).map(x=>[x.short,x.time,x.meta])");print(L)
        check(len(L)>=3 and all('Down' not in m and 'Later' not in t and 'reopens' not in m for _,t,m in L),'done stops are never shown as down or later')
        check(await pg.evaluate("__map.PLANINFO.det&&__map.PLANINFO.det[__map.MCI]===undefined"),'the finished meal is not planned again')
        await pg.evaluate("HOME.goHome()");await pg.wait_for_timeout(1500)
        t=await pg.inner_text('#hVis');check('Down right now' not in t,'Home shows no "Down right now" on a finished stop')
        check(not errs,'no page errors '+str(errs))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
