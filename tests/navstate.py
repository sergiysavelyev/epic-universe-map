# Sergiy 2026-12-19 on build 177: going between Home and the map must not reset Find me or the compass; in the park Find me
# starts by itself; once you are inside, the walk to the entrance is no longer drawn. Fixed clock (visit day), fake GPS and compass.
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
# a compass that reports heading 90 (east) every 200 ms
COMPASS="setInterval(()=>{const e=new Event('deviceorientationabsolute');e.alpha=270;e.beta=0;e.gamma=0;e.absolute=true;window.dispatchEvent(e)},200);"
def ll(x,y): return {'latitude':28.4435-(y-180)/111320*0+0,'longitude':0}
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        # outside the park first (the parking lot side of security)
        ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York',permissions=['geolocation'],
                                geolocation={'latitude':28.4370,'longitude':-81.4440,'accuracy':6},has_touch=True,is_mobile=True)
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T10:05:00-05:00'))
        await pg.add_init_script(INIT);await pg.add_init_script(COMPASS);await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(7000)
        await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(2500)
        lab=lambda:pg.get_attribute('#loc','aria-label')
        g0=await pg.evaluate("__map.S.gps&&[Math.round(__map.S.gps.x),Math.round(__map.S.gps.y)]");print('outside at',g0,await lab())
        check(g0 is not None,'location starts by itself when it is already allowed')
        check(await lab()=='Find me','outside the park it does not move the map yet')
        check(await pg.evaluate("__map.S.step")==0 and await pg.evaluate("__map.LEGS.length>0"),'Security is the open stop')
        # walk in past the turnstiles (a point inside the OSM park grounds, Celestial Park)
        inside=await pg.evaluate("__map.toLL(627,640)");await ctx.set_geolocation(dict(inside,accuracy=6));await pg.wait_for_timeout(2500)
        print('inside:',await lab(),await pg.evaluate("__map.S.step"))
        check(await lab()=='Following you','in the park Find me turns on by itself')
        step=await pg.evaluate("__map.S.step");check(step>0,'the map moves on from Security to your first stop')
        lp=await pg.evaluate(f"__map.legPath({step-1})");g=await pg.evaluate("[__map.S.gps.x,__map.S.gps.y]")
        check(lp and math.dist(lp[0],g)<25,'its walk starts where you are')
        await pg.evaluate("__map.pick(0)");await pg.wait_for_timeout(600)
        pp=await pg.evaluate("(()=>{const c=__map.cam;return 0})()")
        check(await pg.get_attribute('#loc','aria-label')=='Following you','picking a stop from code keeps following')
        # compass on, then Home and back (tap a stop on Home)
        await pg.click('#compass');await pg.wait_for_timeout(800)
        check(await pg.get_attribute('#compass','aria-pressed')=='true','compass on')
        await pg.evaluate("HOME.goHome()");await pg.wait_for_timeout(1200)
        await pg.locator('.tl li button[data-stop]').nth(2).click();await pg.wait_for_timeout(2500)
        off=await pg.evaluate("__map.meOff()");print('you are',off,'px from your follow spot')
        check(await lab()=='Following you' and off is not None and off<=3,'back on the map from Home: still following you, low on the map')
        check(await pg.get_attribute('#compass','aria-pressed')=='true','back on the map from Home: compass still on')
        # the app restarts: the compass comes back on
        await pg.reload();await pg.wait_for_timeout(7000);await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(2500)
        check(await pg.get_attribute('#compass','aria-pressed')=='true','after a restart the compass is back on')
        check(await lab()=='Following you','after a restart Find me is on again in the park')
        check(not errs,'no page errors '+str(errs))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
