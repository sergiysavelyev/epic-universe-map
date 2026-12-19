# Sergiy 2026-12-19: the lock-screen live card's bar should show two parts, the walk and the time at the stop (green),
# with the figure moving through the second part from when you got there. The web app sends each stop's planned end
# (time at the stop) and, once you arrived, when you got there; the phone draws the bar (AlertStore.live).
import asyncio,datetime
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
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York',permissions=['geolocation'],
                                geolocation={'latitude':28.4370,'longitude':-81.4440,'accuracy':6},has_touch=True,is_mobile=True)
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T11:00:00-05:00'))
        await pg.add_init_script(INIT);await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(7000)
        await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(1000);await pg.evaluate("__map.markDone(0)");await pg.wait_for_timeout(500)
        await pg.evaluate("__map.ALERTS.live=true;0")
        n=await pg.evaluate("__map.STEPS.findIndex((s,k)=>k>0&&__map.DONEID[__map.STOPS[k].id]===undefined)");await pg.evaluate(f"__map.pick({n})")
        st=await pg.evaluate("__map.alertPayload().stops[0]");print({k:st.get(k) for k in ('id','go','join','end','here')})
        check(st.get('end') and st['end']>st['join'],'the card gets the planned time at the stop (its green part)')
        check('here' not in st,'not there yet: no arrival time')
        xy=await pg.evaluate(f"__map.STOPS[{n}].xy");await ctx.set_geolocation(dict(await pg.evaluate(f"__map.toLL({xy[0]+5},{xy[1]+5})"),accuracy=8));await pg.wait_for_timeout(1500)
        st=await pg.evaluate("__map.alertPayload().stops[0]");print({k:st.get(k) for k in ('id','join','end','here')})
        now=await pg.evaluate("Date.now()")
        check(st.get('here') and abs(st['here']-now)<5000,'arrived: the card gets when you got there, so the figure moves on through the green part')
        check(not errs,'no page errors '+str(errs))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
