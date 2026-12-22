# Sergiy 2026-12-19 on build 179 in the park (S25): after the app knew he had arrived it still pointed him to the ride's
# entrance (he was in its queue); the map did not stay on him or zoom in (he zoomed by hand, and on a real phone a pinch
# starts with one finger, which ended Find me); the screen should stay on while the map follows him.
# Fixed clock (visit day), fake GPS, synthetic touch pointers that land one after the other like real fingers.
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
# a fake Screen Wake Lock, to see when the app asks for the screen to stay on
WAKE=("window.__wl={on:0};Object.defineProperty(navigator,'wakeLock',{configurable:true,value:{request(){window.__wl.on++;const l=new EventTarget();l.release=()=>{window.__wl.on--;"
      "l.dispatchEvent(new Event('release'));return Promise.resolve()};return Promise.resolve(l)}}});")
# fingers: [[id,x,y],...] events dispatched on the map canvas
PTR=("((type,id,x,y)=>{const c=document.getElementById('map');c.dispatchEvent(new PointerEvent(type,{pointerId:id,clientX:x,clientY:y,"
     "bubbles:true,pointerType:'touch',isPrimary:id===1}))})")
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York',permissions=['geolocation'],
                                geolocation={'latitude':28.4370,'longitude':-81.4440,'accuracy':6},has_touch=True,is_mobile=True)
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T11:00:00-05:00'))
        await pg.add_init_script(INIT);await pg.add_init_script(WAKE);await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(7000)
        await pg.evaluate("__map.markDone(0)");await pg.wait_for_timeout(500)
        # Find me goes on by itself while Home is still up; then the map opens: you, zoomed in, low on the map
        inside=await pg.evaluate("__map.toLL(627,640)");await ctx.set_geolocation(dict(inside,accuracy=6));await pg.wait_for_timeout(2500)
        await pg.evaluate("__map.cam.s=1.2");await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(2500)
        lab=lambda:pg.get_attribute('#loc','aria-label')
        s=await pg.evaluate("__map.cam.s");off=await pg.evaluate("__map.meOff()");print('zoom',s,'off',off,await lab())
        check(await lab()=='Following you' and abs(s-3.2)<0.05 and off is not None and off<=3,'opening the map in the park: zoomed in on you, in your spot')
        check(await pg.evaluate("window.__wl.on")==1 and await pg.evaluate("__map.AWAKE"),'the screen is kept on while the map follows you')
        # a real pinch: one finger lands and moves before the second one
        P=lambda t,i,x,y:pg.evaluate(f"{PTR}('{t}',{i},{x},{y})")
        await P('pointerdown',1,200,500)
        for k in range(1,6): await P('pointermove',1,200-k*8,500-k*8);await pg.wait_for_timeout(16)
        await P('pointerdown',2,260,560)
        for k in range(1,8): await P('pointermove',2,260+k*10,560+k*10);await P('pointermove',1,160-k*10,460-k*10);await pg.wait_for_timeout(16)
        await P('pointerup',2,330,630);await P('pointerup',1,90,390);await pg.wait_for_timeout(800)
        s2=await pg.evaluate("__map.cam.s");off2=await pg.evaluate("__map.meOff()");print('after pinch zoom',round(s2,2),'off',off2,await lab())
        check(await lab()=='Following you','a pinch whose first finger moves first keeps following')
        check(s2>s+0.3 and off2<=3,'your zoom stays and you are back in your spot')
        # GPS moves while a finger is down: the map doesn't jump under the finger, it catches up when you let go
        await P('pointerdown',1,200,500);await pg.wait_for_timeout(50)
        mv=await pg.evaluate("__map.toLL(632,642)");await ctx.set_geolocation(dict(mv,accuracy=6));await pg.wait_for_timeout(1500)
        await P('pointerup',1,200,500);await pg.wait_for_timeout(500)
        check(await lab()=='Following you' and await pg.evaluate("__map.meOff()")<=3,'a tap keeps following and you are in your spot after it')
        # a one-finger drag is you exploring: following stops when you let go
        await P('pointerdown',1,200,500)
        for k in range(1,9): await P('pointermove',1,200+k*12,500);await pg.wait_for_timeout(16)
        await P('pointerup',1,296,500);await pg.wait_for_timeout(500)
        check(await lab()=='Find me','a one-finger drag stops following')
        await pg.click('#loc');await pg.wait_for_timeout(1500)
        # arrive at your next stop, then walk into its queue (70 m away): the line stays away
        k=await pg.evaluate("__map.S.step");xy=await pg.evaluate(f"__map.STOPS[{k}].xy");print('stop',k,xy)
        await ctx.set_geolocation(dict(await pg.evaluate(f"__map.toLL({xy[0]+10},{xy[1]+6})"),accuracy=6));await pg.wait_for_timeout(1500)
        check(await pg.evaluate(f"__map.legPath({k-1}).length")==0 and await pg.evaluate("!!__map.hereKey()"),'arrived: no line')
        await ctx.set_geolocation(dict(await pg.evaluate(f"__map.toLL({xy[0]+60},{xy[1]+35})"),accuracy=8));await pg.wait_for_timeout(1500)
        check(await pg.evaluate(f"__map.legPath({k-1}).length")==0,'70 m into the queue: still no line to the entrance')
        await ctx.set_geolocation(dict(await pg.evaluate(f"__map.toLL({xy[0]+30},{xy[1]+20})"),accuracy=90));await pg.wait_for_timeout(1500)
        check(await pg.evaluate(f"__map.legPath({k-1}).length")==0,'weak GPS under the roof: still no line (not the planned walk either)')
        gw=await pg.evaluate("document.querySelector('.gw')&&document.querySelector('.gw').textContent");print('card says:',gw)
        check(not gw or 'walk' not in gw,'the stop card no longer says walk from you')
        # a restart keeps it
        await pg.reload();await pg.wait_for_timeout(7000);await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(2000)
        await ctx.set_geolocation(dict(await pg.evaluate(f"__map.toLL({xy[0]+60},{xy[1]+35})"),accuracy=8));await pg.wait_for_timeout(1500)
        k2=await pg.evaluate("__map.S.step");print('after restart step',k2)
        check(k2==k and await pg.evaluate(f"__map.legPath({k-1}).length")==0,'after a restart you are still at the stop: no line')
        # even 150 m away with good GPS the stop stays arrived (Sergiy: no walk to it again until it's done)
        await ctx.set_geolocation(dict(await pg.evaluate(f"__map.toLL({xy[0]-150},{xy[1]+40})"),accuracy=6));await pg.wait_for_timeout(2000)
        ln=await pg.evaluate(f"__map.legPath({k-1}).length");print('away: line points',ln)
        check(ln==0 and await pg.evaluate("__map.hereKey()"),'150 m away (GPS drift or a walk): still no line until you mark it done')
        # a re-plan from scratch (new picks, waits, mode) keeps the stop you are at next; only your own choice moves you on
        # (the restart used to forget it: the plan picked another first stop, with a walk away from the line you were in)
        sid=await pg.evaluate(f"__map.STOPS[{k}].id");first=lambda:pg.evaluate("__map.STOPS[__map.STOPS.findIndex((s,i)=>i>0&&__map.DONEID[s.id]===undefined)].id")
        await pg.evaluate("__map.setMode('express')");m1=await first();await pg.evaluate("__map.setMode('standby')");m2=await first()
        check(m1==sid and m2==sid and await pg.evaluate("!!__map.hereKey()"),f'planning again from scratch keeps {sid} next ({m1}, {m2})')
        await pg.evaluate(f"void(window.__undo=__map.moveStopTo({k},{k}+1))");mv=await first()
        check(mv!=sid and not await pg.evaluate("__map.hereKey()") and await pg.evaluate("__map.legPath(__map.S.step-1).length")>0,f'putting another stop first yourself moves you on, with a line to it ({mv})')
        await pg.evaluate("window.__undo()");check(await first()==sid and await pg.evaluate("!!__map.hereKey()"),'Undo puts you back at the stop')
        # Home lets the screen sleep
        await pg.evaluate("HOME.goHome()");await pg.wait_for_timeout(800)
        check(await pg.evaluate("window.__wl.on")==0 and not await pg.evaluate("__map.AWAKE"),'on Home the screen can sleep again')
        check(not errs,'no page errors '+str(errs))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
