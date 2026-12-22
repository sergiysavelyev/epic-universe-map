# Phone alerts (My day > Alerts): opt-in switches, permission asks, what the phone is told to watch,
# Mark done from a notification, the in-app "At your stop?" notice, and nudges as notifications in the background.
# The Android side is replaced by a fake ParkAlerts plugin that records calls. Fixed clock: Sat Dec 19 2026, Orlando.
import asyncio,json,datetime
from helpers import route,SEED,mday,GO,visit
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
NAMES=["Stardust Racers","Constellation Carousel","Dragon Racer's Rally","Hiccup's Wing Gliders","Fyre Drill","Harry Potter and the Battle at the Ministry™",
  "Mario Kart™: Bowser's Challenge","Mine-Cart Madness™","Yoshi's Adventure™","Monsters Unchained: The Frankenstein Experiment","Curse of the Werewolf"]
STATE={'mine':90}  # above the other rides' 70, so Mine-Cart isn't the first stop (it is done by the time its line drops)
def feed():
    return {"liveData":[{"name":n,"entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":STATE['mine'] if n.startswith('Mine-Cart') else 70}}} for n in NAMES]}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u: return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(feed()),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov' in u: return await rt.abort()
    return await route(rt)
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
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,color_scheme='dark',timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat("2026-12-19T11:00:00-05:00"))
        await pg.add_init_script(SEED);await pg.add_init_script(visit('2026-12-19'));await pg.add_init_script("localStorage.setItem('epicMode','standby')");await pg.add_init_script(FAKE)
        await pg.route('**/*',r);await pg.goto(URL)
        for i in range(80):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        await pg.clock.fast_forward(4000);await pg.wait_for_timeout(1500)
        calls=await pg.evaluate("__pa.calls.map(c=>c[0])")
        check('start' not in calls and 'requestNotify' not in calls and 'requestLocation' not in calls,'nothing is asked or started before opting in '+str(calls))
        # the Alerts row and page
        await pg.evaluate("__map.openSetup(false)");await pg.wait_for_timeout(400)
        row=await pg.inner_text('[data-go="alerts"]')
        check('Alerts' in row and 'Off' in row,'My day has an Alerts row, Off by default')
        await mday(pg,'alerts')
        txt=await pg.inner_text('#setupBody');print(txt.replace('\n',' | '))
        check('Live card' in txt and 'At your stop' in txt and 'Ride updates' in txt and 'Time to go' in txt,'four switches')
        check(await pg.evaluate("[...document.querySelectorAll('[data-alert]')].every(x=>!x.checked)"),'all off')
        await pg.screenshot(path='/tmp/alerts-off.png')
        # turn on At your stop: asks for notifications, then location, then tells the phone what to watch
        await pg.click('label:has([data-alert="done"])');await pg.wait_for_timeout(400);await pg.clock.fast_forward(300);await pg.wait_for_timeout(300)
        calls=await pg.evaluate("__pa.calls.map(c=>c[0])");print('calls',calls)
        check([c for c in calls if c!='stop'][:2]==['requestNotify','requestLocation'],'asks for notifications, then location while using the app')
        last=await pg.evaluate("__pa.last")
        check(last and last['watch'] and last['done'] and last['restart'],'phone starts watching (restart after Stop)')
        # Security (the arrival stop) comes first until it is marked done (Sergiy 2026-12-19), then the next stop
        nx=await pg.evaluate("(()=>{const k=__map.STEPS.findIndex((s,k)=>__map.DONEID[__map.STOPS[k].id]===undefined);return __map.STOPS[k].id})()")
        check(last['stops'][0]['id']==nx==await pg.evaluate("__map.STOPS[0].id"),'first watched stop is your stop now, Security before you are through: '+nx)
        s0=last['stops'][0];check(28.43<s0['lat']<28.48 and -81.46<s0['lon']<-81.43,'stop has real coordinates in the park '+str((s0['lat'],s0['lon'])))
        check(last['o']['dwellMin']==5 and last['o']['radiusM']==40,'dwell 5 min, 40 m')
        check(last['text'].get('stoppedTitle')=='Stopped for today','Stop for today has its confirmation text')
        check(last['text']['done']=='Mark done' and 'At %s?' in last['text']['atTitle'],'texts for the notification come from the app')
        check(last['until']>await pg.evaluate("Date.now()"),'runs until after closing')
        check(await pg.evaluate("document.querySelector('[data-alert=\"done\"]').checked"),'switch stays on')
        await pg.screenshot(path='/tmp/alerts-on.png')
        await pg.click('#setupBack');await pg.wait_for_timeout(300)
        check('At your stop' in await pg.inner_text('[data-go="alerts"]'),'hub row names what is on')
        await pg.evaluate(GO);await pg.wait_for_timeout(1200)
        # Mark done tapped on the notification while the app was in the background
        date=await pg.evaluate("__map.VDAY.date")
        await pg.evaluate(f"__pa.events.push({{id:'{nx}',park:'epic-universe',date:'{date}',t:Date.now()}});__fire('done')");await pg.wait_for_timeout(800)
        check(await pg.evaluate(f"__map.DONEID['{nx}']!==undefined"),'Mark done from the notification counts in the app')
        await pg.clock.fast_forward(1500);await pg.wait_for_timeout(500)
        last=await pg.evaluate("__pa.last")
        check(all(s['id']!=nx for s in last['stops']),'the phone gets the list without the done stop')
        # At your stop with the app open: a notice in the app with Mark done
        nx2=last['stops'][0]['id']
        await pg.evaluate("document.getElementById('toast').classList.remove('show')")
        await pg.evaluate(f"__fire('at',{{id:'{nx2}'}})");await pg.wait_for_timeout(400)
        t=await pg.inner_text('#toast');print('toast:',t.replace('\n',' | '))
        check('At ' in t and 'Mark done' in t,'in-app "At ...?" notice with Mark done')
        await pg.click('#toastU');await pg.wait_for_timeout(800)
        check(await pg.evaluate(f"__map.DONEID['{nx2}']!==undefined"),'Mark done in the notice works')
        # Shorter line nearby, in the background: the nudge becomes a notification, and shows in the app on return
        await pg.evaluate("__map.openSetup(false)");await pg.wait_for_timeout(300);await mday(pg,'alerts')
        await pg.click('label:has([data-alert="tips"])');await pg.wait_for_timeout(500);await pg.evaluate(GO);await pg.wait_for_timeout(800)
        await pg.evaluate("document.getElementById('toast').classList.remove('show')")
        await pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true})")
        await pg.clock.fast_forward(5*60000);STATE['mine']=20;await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(1200)
        nt=[c[1] for c in await pg.evaluate("__pa.calls") if c[0]=='notify'];print('notify:',nt)
        check(nt and 'Ride now' in nt[-1]['title'] and 'Mine-Cart' in nt[-1]['title'],'line drop goes out as a notification while in the background')
        await pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'))");await pg.wait_for_timeout(1200)
        check('Ride now' in await pg.inner_text('#toast'),'back in the app, the same nudge is waiting with its button')
        # Live card: the next stop with when to leave, when you join the line, and the texts for each step
        await pg.evaluate("__map.openSetup(false)");await pg.wait_for_timeout(300);await mday(pg,'alerts')
        await pg.click('label:has([data-alert="live"])');await pg.wait_for_timeout(400);await pg.clock.fast_forward(300);await pg.wait_for_timeout(300)
        last=await pg.evaluate("__pa.last");s0=last['stops'][0];print('live stop:',{k:s0.get(k) for k in ('name','go','join','t0','t1','t2')})
        check(last['live'] and s0.get('join') and s0['go']<=s0['join'],'live card on: the stop has its leave and line times')
        check(s0.get('t0','').startswith('Leave ~') and 'Walk ~' in s0.get('t1','') and 'Mark done' in s0.get('t2',''),'live card texts come from the app')
        check(last['text']['min']=='%d min','status bar chip text from the app')
        check('<' not in s0['name'],'plain stop name on the card')
        # turning everything off stops the phone
        for k in ('done','tips','live'):
            await pg.click(f'label:has([data-alert="{k}"])');await pg.wait_for_timeout(300)
        await pg.clock.fast_forward(300);await pg.wait_for_timeout(300)
        check(await pg.evaluate("__pa.calls[__pa.calls.length-1][0]")=='stop','all off: the phone stops watching')
        # a new visit's Alerts step: Skip did the same as Plan my day, so it's gone (Sergiy 2026-12-22)
        await pg.evaluate("document.getElementById('setupX').click();__map.openDay('2027-01-05')");await pg.wait_for_timeout(1200);await mday(pg,'alerts')
        check(await pg.inner_text('#setupH')=='Alerts' and await pg.inner_text('#setupGo')=='Plan my day' and not await pg.is_visible('#setupSkip'),'the Alerts step has Plan my day only, no Skip')
        check(not errs,'no page errors '+str(errs[:3]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
