# A ride in the day goes down or closes for now (Sergiy 2026-12-18): the plan moves it, the visitor is told where to go
# instead on the screen they are on (Home or the map) and, with the app in the background and alerts on, on the phone;
# a posted opening time ("opens at") is used when the feed has one; a day the visitor arranged keeps its order around it.
# Fixed clock: Sat Dec 19 2026 in Orlando, a mocked live feed and a fake ParkAlerts plugin (as in alerts.py).
import asyncio,json,datetime
from helpers import route,FITOFF
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
D='2026-12-19'
T=lambda h,m=0:f"{D}T{h:02d}:{m:02d}:00-05:00"
NAMES=["Stardust Racers","Constellation Carousel","Dragon Racer's Rally","Hiccup's Wing Gliders","Fyre Drill","Harry Potter and the Battle at the Ministry™",
  "Mario Kart™: Bowser's Challenge","Mine-Cart Madness™","Yoshi's Adventure™","Monsters Unchained: The Frankenstein Experiment","Curse of the Werewolf"]
FAKE="""
window.__pa={calls:[],events:[],L:{},st:{notify:false,location:false,precise:false,running:false,stopped:''}};
const cp=()=>Promise.resolve(Object.assign({},__pa.st));
window.Capacitor={isNativePlatform:()=>true,Plugins:{ParkAlerts:{
  addListener:(n,f)=>{(__pa.L[n]=__pa.L[n]||[]).push(f);return Promise.resolve({remove(){}})},
  status:()=>cp(),
  requestNotify:()=>{__pa.calls.push(['requestNotify']);__pa.st.notify=true;return cp()},
  requestLocation:()=>{__pa.calls.push(['requestLocation']);__pa.st.location=true;__pa.st.precise=true;return cp()},
  start:c=>{__pa.calls.push(['start',c]);__pa.last=c;__pa.st.running=!!c.watch;return cp()},
  stop:()=>{__pa.calls.push(['stop']);__pa.st.running=false;return cp()},
  notify:o=>{__pa.calls.push(['notify',o]);return Promise.resolve()},
  takeDone:()=>{const l=__pa.events;__pa.events=[];return Promise.resolve({list:l})},
  openSettings:()=>Promise.resolve()}}};
window.__fire=(n,d)=>(__pa.L[n]||[]).forEach(f=>f(d||{}));
"""
OVR={}   # name -> extra fields for the feed (status, operatingHours)
def feed():
    out=[]
    for n in NAMES:
        x={"name":n,"entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":40}}}
        if n in OVR: x.update(OVR[n]);x.pop('queue',None) if x['status']!='OPERATING' else None
        out.append(x)
    return {"liveData":out}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki/v1/entity' in u and u.endswith('/live'): return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(feed()),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov' in u or 'themeparks.wiki' in u: return await rt.abort()
    return await route(rt)
INIT=(FITOFF+"localStorage.setItem('parkSetup:epic-universe:"+D+"',JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null}));"
      "localStorage.setItem('parkSetupSplit:epic-universe','1');localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'"+D+"',askedOn:'2026-12-18'}));"
      "localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'"+D+"',park:'epic-universe'}]}));localStorage.setItem('parkVisitsSeeded','1');"
      "localStorage.setItem('epicMode','standby');localStorage.setItem('parkAlerts',JSON.stringify({v:1,tips:true}));")
NEXT="(()=>{const k=__map.STEPS.findIndex((s,k)=>k>0&&__map.DONEID[__map.STOPS[k].id]===undefined);return k>0?{id:__map.STOPS[k].id,name:(d=>{d.innerHTML=__map.STEPS[k].short;return d.textContent})(document.createElement('div'))}:null})()"
UNDONE="__map.STOPS.slice(1).map(s=>s.id).filter(id=>__map.DONEID[id]===undefined)"
async def nextRide(pg):
    n=await pg.evaluate(NEXT)
    feedName=next((x for x in NAMES if n['name'].replace('™','').lower() in x.replace('™','').lower()),None)
    return n,feedName
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,color_scheme='dark',timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(T(11)))
        await pg.add_init_script(INIT);await pg.add_init_script(FAKE);await pg.add_init_script("__pa.st.running=true;__pa.st.notify=true")
        await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(7000)
        check(await pg.is_visible('#home') and await pg.locator('.tl li button[data-stop]').count()>5,'Home shows the day')
        # 1) on Home: the next ride goes down
        a,fa=await nextRide(pg)
        for i in range(4):   # a show may come first: mark stops done until a ride is next
            if fa: break
            await pg.evaluate(f"__map.markDone(__map.STOPS.findIndex(s=>s.id==='{a['id']}'))");await pg.wait_for_timeout(500);a,fa=await nextRide(pg)
        await pg.evaluate("HOME.goHome()");await pg.wait_for_timeout(800);print('next:',a,fa)
        check(fa is not None,'the next stop is a ride in the feed')
        OVR[fa]={"status":"DOWN"};await pg.clock.fast_forward(5*60000);await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(1200)
        t=await pg.inner_text('#hToast') if await pg.is_visible('#hToast') else '';print('home notice:',t)
        n1,f1=await nextRide(pg)
        check(n1['id']!=a['id'],'the plan moves the ride that went down')
        n1x=n1
        check(f"{a['name']} is down" in t and f"Go to {n1x['name']} next" in t and 'estimate' in t,'Home tells you it is down and where to go instead')
        first=await pg.evaluate("(()=>{const b=[...document.querySelectorAll('.tl li button[data-stop]')].find(b=>!b.closest('li').classList.contains('dn')&&!/\\bGate\\b/.test(b.innerText));return b?b.innerText:''})()")
        print('Home first row:',first.replace('\n',' | '))
        check(n1x['name'] in first,'Home redraws after the live check: the new next stop is on top')
        # 2) a posted opening time: the new next ride closes "until 11:50" (a show may be next: mark stops done until a ride is)
        for i in range(4):
            if f1: break
            await pg.evaluate(f"__map.markDone(__map.STOPS.findIndex(s=>s.id==='{n1['id']}'))");await pg.wait_for_timeout(500);n1,f1=await nextRide(pg)
        OVR[f1]={"status":"CLOSED","operatingHours":[{"type":"OPERATING","startTime":T(11,50),"endTime":None}]}
        await pg.clock.fast_forward(5*60000);await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(1200)
        t=await pg.inner_text('#hToast');print('home notice:',t)
        check(f"{n1['name']} is down" in t and 'Opens again 11:50 AM' in t,'a posted opening time is used and named')
        pt=await pg.evaluate("__map.planText()")
        check('when the park says it opens again' in pt,'the plan notes say the time comes from the park')
        n2,f2=await nextRide(pg)
        # 3) on the map, with a day the visitor arranged: the order is kept around the ride that went down
        await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(1500)
        await pg.evaluate(f"__map.SETUP.keep={UNDONE};__map.setPace(null)");await pg.wait_for_timeout(500)
        before=await pg.evaluate(UNDONE);c,fc=await nextRide(pg);print('arranged:',before[:6],'next:',c['id'])
        OVR[fc]={"status":"DOWN"};await pg.evaluate("document.getElementById('toast').classList.remove('show')")
        await pg.clock.fast_forward(5*60000);await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(1200)
        after=await pg.evaluate(UNDONE);out={a['id'],n1['id'],c['id']}
        check(after[0]!=c['id'],'in an arranged day the ride that went down no longer holds up the day')
        check([x for x in before if x not in out]==[x for x in after if x not in out],'the rest keep the arranged order')
        t=await pg.inner_text('#toast');print('map notice:',t.replace('\n',' | '))
        n3,f3=await nextRide(pg)
        check(f"{c['name']} is down" in t and f"Go to {n3['name']} next" in t and 'Show' in t,'the map shows the notice with Show')
        await pg.click('#toastU');await pg.wait_for_timeout(800)
        check(await pg.evaluate("__map.STOPS[__map.S.step].id")==n3['id'],'Show picks the new next stop')
        # 4) in the background with alerts on: a phone notification, and the same notice back in the app
        await pg.evaluate("document.getElementById('toast').classList.remove('show');Object.defineProperty(document,'hidden',{configurable:true,get:()=>true})")
        OVR[f3]={"status":"DOWN"};await pg.clock.fast_forward(5*60000);await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(1200)
        nt=[x[1] for x in await pg.evaluate("__pa.calls") if x[0]=='notify'];print('notify:',nt[-1:] )
        check(nt and nt[-1]['title']==f"{n3['name']} is down" and 'next' in nt[-1]['body'],'a phone notification says the next ride is down and where to go')
        await pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'))");await pg.wait_for_timeout(1500)
        check(f"{n3['name']} is down" in await pg.inner_text('#toast'),'back in the app, the notice is waiting')
        # 5) back up: the first ride runs again
        OVR.pop(fa);await pg.clock.fast_forward(5*60000);await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(1000)
        check(f"{a['name']} is back up" in await pg.inner_text('#gpsmsg'),'a ride back up is told too')
        await pg.screenshot(path='downnext.png')
        check(not errs,'no page errors '+str(errs))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
