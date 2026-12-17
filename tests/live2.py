# Live extras: "ride now, the line just dropped", running behind, offline waits, access needs, share this day.
# Fixed clock (Sat Dec 19 2026 in Orlando) and a mocked live feed.
import asyncio,json,datetime
from helpers import route,SEED,mday
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
T=lambda h,m=0:f"2026-12-19T{h:02d}:{m:02d}:00-05:00"
NAMES=["Stardust Racers","Constellation Carousel","Dragon Racer's Rally","Hiccup's Wing Gliders","Fyre Drill","Harry Potter and the Battle at the Ministry™",
  "Mario Kart™: Bowser's Challenge","Mine-Cart Madness™","Yoshi's Adventure™","Monsters Unchained: The Frankenstein Experiment","Curse of the Werewolf"]
STATE={'mine':60,'fail':False}
def feed():
    out=[]
    for n in NAMES:
        w=STATE['mine'] if n.startswith('Mine-Cart') else 70
        out.append({"name":n,"entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":w}}})
    return {"liveData":out}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u:
        if STATE['fail']: return await rt.abort()
        return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(feed()),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov' in u: return await rt.abort()
    return await route(rt)
async def load(pg,again=False):
    await (pg.reload() if again else pg.goto(URL))
    for i in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    await pg.wait_for_timeout(3000)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,color_scheme='dark',timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(T(11)))
        await pg.add_init_script(SEED);await pg.add_init_script("localStorage.setItem('epicMode','standby')")
        await pg.add_init_script("window.__shared=null;navigator.share=t=>{window.__shared=t.text;return Promise.resolve()}")
        await pg.route('**/*',r);await load(pg)
        ab=await pg.evaluate("ABOUT.open(),document.getElementById('aboutB').innerHTML");await pg.evaluate("ABOUT.close()")
        check('Powered by ThemeParks.wiki' in ab and 'href="https://themeparks.wiki/"' in ab and 'ThemeParks' not in await pg.evaluate("__map.liveAgo()"),'live data credit links to ThemeParks.wiki in About, not in the plan')
        # 1) the line drops: 60 -> 20 min five minutes later
        await pg.evaluate("document.getElementById('toast').classList.remove('show')")
        await pg.clock.fast_forward(5*60000);STATE['mine']=20;await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(1200)
        t=await pg.inner_text('#toast');print('toast:',t.replace('\n',' | '))
        check('Ride now' in t and 'Mine-Cart' in t and 'Down from 60 min' in t,'line-drop nudge names the ride and the old wait')
        await pg.click('#toastU');await pg.wait_for_timeout(1200)
        nxt=await pg.evaluate("(()=>{const k=__map.STEPS.findIndex((s,k)=>k>0);return __map.STOPS[1].id})()")
        check(nxt=='mine','Go next makes it the next stop')
        STATE['mine']=15;await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(800)
        check('Ride now' not in await pg.inner_text('#toast') or not await pg.is_visible('#toast'),'no repeat nudge for the same ride')
        # 2) offline: the feed fails after a reload, the saved copy keeps the waits
        STATE['fail']=True;await load(pg,True)
        ago=await pg.evaluate("__map.liveAgo()");print('offline line:',ago)
        check(await pg.evaluate("__map.LIVE.off") and 'Offline: waits from' in ago,'offline: last waits kept and marked')
        check(await pg.evaluate("Object.keys(__map.LIVE.map).length")>=11,'offline: saved feed restored')
        STATE['fail']=False;await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(800)
        check(not await pg.evaluate("__map.LIVE.off"),'back online clears the offline mark')
        # 3) share this day
        await pg.evaluate("__map.openSetup(false)");await pg.wait_for_timeout(400)
        await pg.click('[data-share]');await pg.wait_for_timeout(500)
        sh=await pg.evaluate("window.__shared")or'';print('shared:\n'+sh[:400])
        check(sh.startswith('Universal Epic Universe') and 'Times are estimates' in sh and 'not affiliated' in sh,'share text has the park, the times note and the disclaimer')
        check(' min wait' not in sh and '70' not in sh,'live posted waits are not in the shared text')
        # 4) access needs
        await mday(pg,'rides');await pg.click('[data-need="chair"]');await pg.wait_for_timeout(300)
        row=await pg.evaluate("document.querySelector('[data-id=\"stardust\"]').closest('label').innerText")
        check('Not for your group' in row,'wheelchair need marks a transfer ride')
        car=await pg.evaluate("document.querySelector('[data-id=\"carousel\"]').closest('label').innerText")
        check('Ask the ride attendant' in car,'unclear rides say to ask the attendant')
        await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(1500)
        ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
        check('stardust' not in ids and 'yoshi' in ids,'plan leaves out rides that need a transfer')
        check(await pg.evaluate("__map.SETUP.needs")==['chair'],'needs saved with the picks')
        # 5) running behind: late in the day with everything still to do
        await pg.evaluate("document.getElementById('toast').classList.remove('show')")
        await pg.clock.fast_forward(6*3600000);await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(1500)
        t=await pg.inner_text('#toast');print('toast:',t.replace('\n',' | '))
        check('Running behind' in t and "won't fit" in t and 'Choose' in t,'behind-plan nudge names the stops that no longer fit')
        await pg.evaluate("window.__keepFit=true");n0=await pg.evaluate("__map.STOPS.length");await pg.click('#toastU');await pg.wait_for_timeout(800)
        check(await pg.evaluate("__map.fitOpen"),'Choose opens the fit sheet')
        await pg.click('#fitGo');await pg.wait_for_timeout(1200)
        check(await pg.evaluate("__map.STOPS.length")<n0 and 'Skipped' in await pg.inner_text('#toastT'),'Skip removes those stops')
        check(not errs,'no page errors '+str(errs[:3]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
