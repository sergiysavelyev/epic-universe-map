# Sergiy 2026-12-19, 4th report: "still my location is not centered". His screenshot (Curse of the Werewolf, compass on)
# shows the compass button lit but Find me NOT lit: following had been switched off by a touch (tapping a stop in the
# strip, prev/next, a double tap or a one-finger drag) and nothing ever brought it back, so the map stayed wherever it
# was while he walked and turned. Rule now: exploring only pauses following; ~20 s after your last touch the map
# comes back to you by itself (compass on or off).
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
ORI="(a=>window.dispatchEvent(new DeviceOrientationEvent('deviceorientationabsolute',{alpha:a,beta:0,gamma:0,absolute:true})))"
PTR=("((type,id,x,y)=>{const c=document.getElementById('map');c.dispatchEvent(new PointerEvent(type,{pointerId:id,clientX:x,clientY:y,"
     "bubbles:true,pointerType:'touch',isPrimary:id===1}))})")
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York',permissions=['geolocation'],
                                geolocation={'latitude':28.4370,'longitude':-81.4440,'accuracy':6},has_touch=True,is_mobile=True)
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T16:20:00-05:00'))
        await pg.add_init_script(INIT);await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(7000)
        await pg.evaluate("__map.markDone(0)");await pg.wait_for_timeout(300)
        lab=lambda:pg.get_attribute('#loc','aria-label')
        here=[300,560]
        await ctx.set_geolocation(dict(await pg.evaluate(f"__map.toLL({here[0]},{here[1]})"),accuracy=6));await pg.wait_for_timeout(2000)
        await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(2000)
        # compass on, phone pointing south (his screenshot: north at the bottom)
        await pg.click('#compass');
        for a in (180,182,181): await pg.evaluate(f"{ORI}({a})");await pg.wait_for_timeout(100)
        await pg.wait_for_timeout(1200)
        off=await pg.evaluate("__map.meOff()");print('following, compass on: off',off,await lab())
        check(await lab()=='Following you' and off is not None and off<=3,'compass on, following: you sit in your spot')
        async def walk(dx,dy,turn):
            await ctx.set_geolocation(dict(await pg.evaluate(f"__map.toLL({here[0]+dx},{here[1]+dy})"),accuracy=6))
            await pg.evaluate(f"{ORI}({turn})")
        # tap the next stop in the strip to look at it (what turned following off on his phone)
        await pg.evaluate("document.querySelector('#strip .cap:not(.on)').click()");await pg.wait_for_timeout(1500)
        check(await lab()=='Find me','looking at another stop pauses following')
        await walk(-6,4,175);await pg.wait_for_timeout(800)
        off=await pg.evaluate("__map.meOff()");print('while looking: off',off)
        check(off is None or off>40,'right after the tap the map stays on the stop you picked (no snapping back)')
        # then he walks on and turns without touching the screen
        for k in range(1,6):
            await pg.clock.fast_forward(5000);await walk(-6-k*3,4+k*2,175-k*8);await pg.wait_for_timeout(500)
        await pg.wait_for_timeout(1500)
        off=await pg.evaluate("__map.meOff()");print('25 s later: off',off,await lab())
        check(await lab()=='Following you' and off is not None and off<=3,'about 20 s after the last touch the map is back on you')
        # the same after a one-finger drag, with the compass still turning the map
        P=lambda t,i,x,y:pg.evaluate(f"{PTR}('{t}',{i},{x},{y})")
        await P('pointerdown',1,200,400)
        for k in range(1,9): await P('pointermove',1,200+k*12,400);await pg.wait_for_timeout(16)
        await P('pointerup',1,296,400);await pg.wait_for_timeout(500)
        check(await lab()=='Find me','a one-finger drag pauses following')
        for k in range(1,6):
            await pg.clock.fast_forward(5000);await walk(-20-k*3,14+k*2,140-k*6);await pg.wait_for_timeout(500)
        await pg.wait_for_timeout(1500)
        off=await pg.evaluate("__map.meOff()");print('after drag + 25 s: off',off,await lab())
        check(await lab()=='Following you' and off is not None and off<=3,'and comes back to you after it too')
        # Home in between: the map is on you when it opens again
        await pg.evaluate("document.querySelector('#strip .cap:not(.on)').click()");await pg.wait_for_timeout(800)
        await pg.evaluate("document.getElementById('lyHome').click()");await pg.clock.fast_forward(30000);await pg.wait_for_timeout(500)
        await pg.evaluate("HOME.toMap()");await walk(-38,26,120);await pg.wait_for_timeout(2500)
        off=await pg.evaluate("__map.meOff()");print('back from Home: off',off,await lab())
        check(await lab()=='Following you' and off is not None and off<=3,'back from Home after a while: the map is on you')
        check(not errs,'no page errors '+str(errs[:2]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
