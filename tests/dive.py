# The dive from the clouds when a park opens from Home (Sergiy 2026-12-27): the map is reached through its sky, on this page
# or on another park's page; it is short, can be tapped away, never blocks Home, and is off with reduced motion.
# Run from tests/ with the site served at :8765. ONLY=same,hop,slow,off picks parts; VIDEO=dir records the screen.
import asyncio,datetime,json,os
from helpers import route,FITOFF
from playwright.async_api import async_playwright
BASE='http://localhost:8765/';D='2026-12-27';ok=True;ONLY=os.environ.get('ONLY','').split(',') if os.environ.get('ONLY') else None;VIDEO=os.environ.get('VIDEO')
def check(c,m):
    global ok;ok=ok and bool(c);print(('PASS ' if c else 'FAIL ')+m,flush=True)
PARKS=['epic-universe','epcot']
INIT=FITOFF+"if(!localStorage.getItem('parkVisits')){localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'%s',park:'epic-universe'},{date:'2026-12-28',park:'epcot'}]}));localStorage.setItem('parkVisitsSeeded','1');"%D+''.join("localStorage.setItem('parkSetup:%s',JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null}));"%p for p in PARKS)+"}"
# every picture of a flight is noted: how high, and whether the clouds were up
LOG="addEventListener('DOMContentLoaded',()=>{window.__log=[];const r=DIVE.run;DIVE.run=(ms,high,step,end)=>r(ms,high,c=>{step(c);__log.push([ms,c.zoom])},end)});"
async def start(b,vp=(412,915),reduced=False,hold=None,hopw=False):
    kw={'record_video_dir':VIDEO,'record_video_size':{'width':vp[0],'height':vp[1]}} if VIDEO else {}
    ctx=await b.new_context(viewport={'width':vp[0],'height':vp[1]},color_scheme='dark',has_touch=True,is_mobile=True,timezone_id='America/New_York',reduced_motion='reduce' if reduced else 'no-preference',**kw)
    pg=await ctx.new_page();errs=[];n3=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    async def rt(r):
        u=r.request.url
        if 'themeparks.wiki' in u or 'weather.gov' in u or 'ncep' in u: return await r.abort()
        if hold and u.endswith(hold[0]): await hold[1].wait()
        if hold and u.endswith(hold[0]) and hold[2:]: return await r.abort()
        if hopw and 'three.min' in u:
            n3.append(1)
            if len(n3)>1: await asyncio.sleep(2)   # the other park's page: its big script starts late, the clouds must not wait for it
        return await route(r)
    await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T13:00:00-05:00'))
    await pg.add_init_script(INIT+LOG);await pg.route('**/*',rt);await pg.goto(BASE+'index.html');await pg.wait_for_function("window.__map&&!document.getElementById('home').hidden");return pg,errs
UP="DIVE.on&&!document.getElementById('dive').hidden&&document.documentElement.classList.contains('diving')"
CLEAR="!DIVE.on&&document.getElementById('dive').hidden&&!document.documentElement.classList.contains('diving')&&!__map.DV.cam"
loaded=lambda pg:pg.wait_for_function("document.getElementById('loadmsg').style.display==='none'",timeout=60000)
landed=lambda pg:pg.wait_for_function(CLEAR,timeout=60000)
CAM="JSON.stringify([__map.cam.x,__map.cam.y,__map.cam.s,__map.cam.t].map(v=>+v.toFixed(3)))"

async def same(b):
    pg,errs=await start(b);await loaded(pg);await pg.wait_for_timeout(500)
    await pg.evaluate("document.querySelector('#hVis .vgo').click()");check(await pg.evaluate(UP),'the clouds are up at the tap')
    c=await pg.evaluate("document.querySelector('#dive .cl canvas').width");check(c>0,'cloud pictures are drawn')
    await landed(pg);L=await pg.evaluate('__log')
    check(len(L)>2 and L[0][0]==1700 and all(a[1]<=z[1] for a,z in zip(L,L[1:])) and L[0][1]<0.4,f'the camera only comes down ({len(L)} pictures, from {L[0][1]:.2f} of the zoom)')
    check(await pg.evaluate("document.querySelector('#dive .cl canvas').width")==0,'the cloud pictures are let go')
    a=await pg.evaluate(CAM);await pg.wait_for_timeout(700);check(a==await pg.evaluate(CAM),'it lands on the final view')
    check(await pg.evaluate("location.hash==='#map'&&document.getElementById('home').hidden&&getComputedStyle(document.getElementById('map')).opacity==='1'"),'the map is there with its pins')
    f=await pg.evaluate("(()=>{const s=__map;return s.STOPS.filter(x=>x._scr).length})()");check(f>0,f'stops are drawn again ({f})')
    # coming back soon: the short one; a tap ends it
    await pg.click('#lyHome');await pg.wait_for_timeout(500);await pg.evaluate("__log.length=0;document.querySelector('#hVis .vgo').click()");await landed(pg)
    check(await pg.evaluate("__log[0]&&__log[0][0]")==900,'back within half an hour: the short flight')
    await pg.click('#lyHome');await pg.wait_for_timeout(500)
    await pg.evaluate("(()=>{const r=DIVE.run;DIVE.run=(ms,...a)=>r(60000,...a);document.querySelector('#hVis .vgo').click()})()");await pg.wait_for_function('DIVE.flying')
    await pg.touchscreen.tap(200,300);await pg.wait_for_timeout(500);check(await pg.evaluate(CLEAR),'a tap ends the flight');check(await pg.evaluate("getComputedStyle(document.getElementById('pop')).display")=='none','that tap opens nothing on the map')
    # Back in the middle of it
    await pg.click('#lyHome');await pg.wait_for_timeout(500);await pg.evaluate("document.querySelector('#hVis .vgo').click()");await pg.wait_for_function('DIVE.flying')
    await pg.evaluate("history.back()");await pg.wait_for_timeout(600);check(await pg.evaluate(CLEAR+"&&!document.getElementById('home').hidden"),'Back in the middle of it: Home, no clouds left')
    check(not errs,'no page errors '+str(errs[:2]));await pg.context.close()

async def hop(b):
    pg,errs=await start(b,(915,412),hopw=True);await loaded(pg)
    await pg.evaluate("document.querySelector('#hPeek').click()");await pg.wait_for_timeout(500)
    await pg.evaluate("document.querySelector('#hPage [data-peek=\"epcot\"]').click()");check(await pg.evaluate(UP),'another park: the clouds come up on this page')
    await pg.wait_for_url('**/epcot.html*',timeout=20000,wait_until='commit');await pg.wait_for_function("typeof DIVE!=='undefined'");check(await pg.evaluate("DIVE.on&&!window.__map&&getComputedStyle(document.querySelector('#dive .air')).visibility==='visible'"),'and are up from the start on its own page')
    await pg.wait_for_function("window.__map&&window.HOME");await landed(pg);L=await pg.evaluate('__log')
    check(len(L)>1 and L[0][0]==1700,f'then it flies down ({len(L)} pictures)');check(await pg.evaluate("__map.S.pre&&location.hash==='#preview'&&document.getElementById('home').hidden"),'into the preview')
    check(await pg.evaluate("sessionStorage.getItem('parkGo')")is None,'nothing is left for the next page')
    check(await pg.evaluate("(()=>{const p=__map.PRE.pins.filter(a=>a._pc&&a._pc[0]>0&&a._pc[0]<innerWidth&&a._pc[1]>0&&a._pc[1]<innerHeight).length;return p===__map.PRE.pins.length})()"),'every ride is on the screen (sideways)')
    check(not errs,'no page errors '+str(errs[:2]));await pg.context.close()

async def slow(b):
    ev=asyncio.Event();pg,errs=await start(b,(375,667),hold=('park.json',ev))
    await pg.evaluate("document.querySelector('#hVis .vgo').click()");await pg.wait_for_timeout(1500)
    check(await pg.evaluate(UP+"&&!DIVE.flying"),'the park is still loading: the clouds wait');check(await pg.is_visible('#loadmsg'),'and say so')
    await pg.wait_for_timeout(1500);r=await pg.evaluate("(()=>{const q=document.getElementById('lyHome').getBoundingClientRect(),e=document.elementFromPoint(q.x+q.width/2,q.y+q.height/2);return !!e.closest('#lyHome')})()")
    check(r,'after a while the menu is in front of them');await pg.click('#lyHome');await pg.wait_for_timeout(500);check(await pg.evaluate(CLEAR+"&&!document.getElementById('home').hidden"),'Home works while it loads')
    await pg.evaluate("document.querySelector('#hVis .vgo').click()");ev.set();await loaded(pg);await landed(pg);check(len(await pg.evaluate('__log'))>1,'it flies as soon as the park is there')
    check(not errs,'no page errors '+str(errs[:2]));await pg.context.close()
    ev=asyncio.Event();pg,errs=await start(b,hold=('park.json',ev,1));await pg.evaluate("document.querySelector('#hVis .vgo').click()");await pg.wait_for_timeout(300);ev.set();await pg.wait_for_selector('#loadRetry');await pg.wait_for_timeout(500)
    check(await pg.evaluate(CLEAR),"the park didn't load: the clouds clear for the message");await pg.context.close()

async def off(b):
    pg,errs=await start(b,reduced=True);await loaded(pg)
    await pg.evaluate("document.querySelector('#hVis .vgo').click()");check(await pg.evaluate("!DIVE.on&&document.getElementById('dive').hidden&&document.getElementById('home').hidden"),'reduced motion: straight to the map')
    await pg.evaluate("HOME.goHome()");await pg.wait_for_timeout(500);check(not errs,'no page errors '+str(errs[:2]));await pg.context.close()
    pg,errs=await start(b);await loaded(pg);await pg.evaluate("HOME.toMap()");check(await pg.evaluate("!DIVE.on"),'a notice that opens the map goes straight there');await pg.context.close()

async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for n,f in (('same',same),('hop',hop),('slow',slow),('off',off)):
            if not ONLY or n in ONLY: await f(b)
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED');raise SystemExit(0 if ok else 1)
asyncio.run(main())
