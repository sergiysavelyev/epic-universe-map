# Sergiy 2026-12-19: after Mark done on a notification, the "X done · Next: Y" notice gets Show map, which opens the app
# on the map with the walk to the next stop. Fake ParkAlerts plugin; the Android side (AlertStore.postDone action,
# MainActivity intent -> ParkAlertsPlugin.openMap -> "open" event / takeOpen) is built on GitHub Actions.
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
FAKE="""
window.__pa={events:[],open:null,L:{},st:{notify:true,location:true,precise:true,running:true,stopped:''}};
const cp=()=>Promise.resolve(Object.assign({},__pa.st));
window.Capacitor={isNativePlatform:()=>true,Plugins:{ParkAlerts:{
  addListener:(n,f)=>{(__pa.L[n]=__pa.L[n]||[]).push(f);return Promise.resolve({remove(){}})},
  status:()=>cp(),requestNotify:()=>cp(),requestLocation:()=>cp(),start:()=>cp(),stop:()=>cp(),notify:()=>Promise.resolve(),
  keepAwake:()=>Promise.resolve(),openSettings:()=>Promise.resolve(),
  takeDone:()=>{const l=__pa.events;__pa.events=[];return Promise.resolve({list:l})},
  takeOpen:()=>{const id=__pa.open;__pa.open=null;return Promise.resolve(id===null?{}:{id})}}}};
window.__fire=(n,d)=>(__pa.L[n]||[]).forEach(f=>f(d||{}));
"""
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York',permissions=['geolocation'],
                                geolocation={'latitude':28.4370,'longitude':-81.4440,'accuracy':6},has_touch=True,is_mobile=True)
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T12:00:00-05:00'))
        await pg.add_init_script(INIT);await pg.add_init_script(FAKE);await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(7000)
        await pg.evaluate("__map.markDone(0)");await pg.wait_for_timeout(300)
        ids=await pg.evaluate("__map.STOPS.map(s=>s.id)");k=await pg.evaluate("__map.S.step");print('stops',ids,'step',k)
        # Home is up; Mark done on the card for the current stop, then Show map on the "done" notice
        await pg.evaluate("document.getElementById('lyHome')&&document.getElementById('lyHome').click()");await pg.wait_for_timeout(800)
        cur=await pg.evaluate("(()=>{for(let i=1;i<__map.STOPS.length;i++)if(__map.DONEID[__map.STOPS[i].id]===undefined)return __map.STOPS[i].id})()")
        await pg.evaluate(f"__pa.events.push({{id:'{cur}',park:'epic-universe',date:'{D}',t:Date.now()}})")
        await pg.wait_for_timeout(200)
        nxt=await pg.evaluate(f"(()=>{{const ids=__map.STOPS.map(s=>s.id);for(let i=1;i<ids.length;i++)if(ids[i]!=='{cur}'&&__map.DONEID[ids[i]]===undefined)return ids[i]}})()")
        print('done on the card:',cur,'next:',nxt)
        await pg.evaluate(f"__fire('open',{{id:'{nxt}'}})");await pg.wait_for_timeout(2000)
        st=await pg.evaluate("__map.STOPS[__map.S.step].id");home=await pg.evaluate("!document.getElementById('home').hidden")
        print('map shows',st,'home up',home)
        check(not home,'Show map opens the map (Home goes away)')
        check(await pg.evaluate(f"__map.DONEID['{cur}']!==undefined"),'the stop done on the card is done in the app')
        check(st==nxt,'the map shows the next stop')
        # a cold start from Show map: the app asks takeOpen once it is up
        await pg.evaluate(f"__pa.open='{nxt}'");await pg.reload();await pg.wait_for_timeout(9000)
        st=await pg.evaluate("__map.STOPS[__map.S.step].id");home=await pg.evaluate("!document.getElementById('home').hidden")
        nx2=await pg.evaluate("(()=>{for(let i=1;i<__map.STOPS.length;i++)if(__map.DONEID[__map.STOPS[i].id]===undefined)return __map.STOPS[i].id})()")
        print('cold: map shows',st,'plan next now',nx2)
        check(not home and st in (nxt,nx2),'opened cold from Show map: the map at the next stop ('+str(st)+')')
        check(not errs,'no page errors '+str(errs[:2]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
