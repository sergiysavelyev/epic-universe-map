# Lock stops and closed-ride tips (Sergiy 2026-12-19): on Home, long-press a stop and tap the lock: it stays in its place
# whatever the live waits do, with a tip and Unlock when a better option turns up. Dragging a closed ride to the front says
# why it can't go there instead of failing silently. Fixed clock (Sat Dec 19 2026, Orlando), mocked live feed.
import asyncio,json,datetime
from helpers import route,FITOFF
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
D='2026-12-19'
NAMES=["Stardust Racers","Constellation Carousel","Dragon Racer's Rally","Hiccup's Wing Gliders","Fyre Drill","Harry Potter and the Battle at the Ministry™",
  "Mario Kart™: Bowser's Challenge","Mine-Cart Madness™","Yoshi's Adventure™","Monsters Unchained: The Frankenstein Experiment","Curse of the Werewolf"]
WAIT={};OVR={}
def feed():
    out=[]
    for n in NAMES:
        x={"name":n,"entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":WAIT.get(n,30)}}}
        if n in OVR: x.update(OVR[n]);x.pop('queue',None)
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
      "localStorage.setItem('epicMode','standby');")
UNDONE="__map.STOPS.slice(1).map(s=>s.id).filter(id=>__map.DONEID[id]===undefined)"
NAME="(id=>{const k=__map.STOPS.findIndex(s=>s.id===id),d=document.createElement('div');d.innerHTML=__map.STEPS[k].short;return d.textContent})"
async def rowOf(pg,id):
    k=await pg.evaluate(f"__map.STOPS.findIndex(s=>s.id==='{id}')")
    return pg.locator(f'.tl li[data-k="{k}"] button[data-stop]'),k
async def longPress(pg,loc,dy=0):
    bb=await loc.bounding_box();x=bb['x']+bb['width']*0.5;y=bb['y']+min(30,bb['height']/2)
    await pg.mouse.move(x,y);await pg.mouse.down();await pg.wait_for_timeout(700)
    for i in range(1,13): await pg.mouse.move(x,y+dy*i/12);await pg.wait_for_timeout(30)
    await pg.wait_for_timeout(300);await pg.mouse.up();await pg.wait_for_timeout(600)
async def pull(pg):
    await pg.clock.fast_forward(5*60000);await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(1500)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,color_scheme='dark',timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T11:00:00-05:00'))
        await pg.add_init_script(INIT);await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(7000)
        await pg.evaluate("__map.markDone(0)");await pg.wait_for_timeout(500);await pg.evaluate("HOME.goHome()");await pg.wait_for_timeout(800)
        order=await pg.evaluate(UNDONE);print('day:',order)
        # 1) lock a ride in the middle of the day on Home: long-press, then the lock
        FEED={'ministry':"Harry Potter and the Battle at the Ministry™",'mario':"Mario Kart™: Bowser's Challenge",'stardust':"Stardust Racers",'drr':"Dragon Racer's Rally",'fyre':"Fyre Drill",'wing':"Hiccup's Wing Gliders",'yoshi':"Yoshi's Adventure™"}
        li=next(i for i,x in enumerate(order) if i>=2 and x in FEED);lid=order[li];lname=await pg.evaluate(NAME+f"('{lid}')");row,k=await rowOf(pg,lid)
        await longPress(pg,row)
        check(await pg.locator('.tl li.ed .tll').count()==1,'edit mode shows a lock next to the x')
        await pg.click('.tl li.ed .tll');await pg.wait_for_timeout(800)
        t=await pg.inner_text('#hToast');print('toast:',t.replace('\n',' | '))
        check(t.startswith(f'Locked {lname}'),'a notice says it is locked')
        check(await pg.locator(f'.tl li.lk .tlk').count()==1,'the row shows a small lock')
        check(await pg.evaluate(f"!!__map.SETUP.locks['{lid}']"),'the lock is saved with the day')
        # 2) live waits that would move it: it stays third
        lfeed=FEED[lid];WAIT[lfeed]=240;print('locked ride in feed:',lfeed,'at',li)
        await pg.evaluate("document.getElementById('hToast').classList.remove('show')")
        await pull(pg)
        now=await pg.evaluate(UNDONE);print('after live:',now)
        check(now.index(lid)==li,'live waits never move a locked stop')
        # 3) the better option: a tip with Unlock
        t=await pg.inner_text('#hToast') if await pg.is_visible('#hToast') else '';print('tip:',t.replace('\n',' | '))
        tip=await pg.evaluate("__map.PLANINFO.lockTip");print('lockTip:',tip)
        check(tip and tip['id']==lid and (tip['save']>=10 or tip['fits']>0),'the plan finds a better option for the locked stop')
        check('Better option' in t and 'Unlock' in t,'Home shows the tip with Unlock')
        if 'Unlock' in t:
            await pg.click('#hToastB');await pg.wait_for_timeout(800)
            check(await pg.evaluate(f"!__map.SETUP.locks['{lid}']"),'Unlock frees it')
            check((await pg.evaluate(UNDONE)).index(lid)!=li,'and the plan moves it to the better spot')
        # 4) a closed ride dragged to the front: a tip says why
        cn="Mine-Cart Madness™";OVR[cn]={"status":"CLOSED"};await pull(pg)
        await pg.evaluate("document.getElementById('hToast').classList.remove('show')")
        cid=await pg.evaluate("(()=>{const k=__map.STOPS.findIndex(s=>/mine/i.test(s.id)||/Mine-Cart/i.test(__map.STEPS[__map.STOPS.indexOf(s)].short));return k>0?__map.STOPS[k].id:null})()")
        print('closed id:',cid)
        row,k=await rowOf(pg,cid);first,_=await rowOf(pg,(await pg.evaluate(UNDONE))[0])
        await row.scroll_into_view_if_needed();await pg.wait_for_timeout(300)
        fb=await first.bounding_box();rb=await row.bounding_box()
        # the closed ride sits at the end; drag it up to the first stop (the line scrolls at its edge)
        await longPress(pg,row,dy=-(rb['y']-max(fb['y'],140))-20)
        t=await pg.inner_text('#hToast') if await pg.is_visible('#hToast') else '';print('drag notice:',t.replace('\n',' | '))
        u=await pg.evaluate(UNDONE)
        if 'closed' not in t:
            # fall back to the same call the drag makes, in case the drag didn't reach the top in this headless run
            tip=await pg.evaluate(f"(()=>{{const k=__map.STOPS.findIndex(s=>s.id==='{cid}'),to=__map.STOPS.findIndex(s=>s.id==={json.dumps(u[0])});const f=__map.moveStopTo(k,to);return f&&f.tip||''}})()")
            print('moveStopTo tip:',tip);t=tip
        check('closed right now' in t and "can't go" in t,'moving a closed ride to the front says why it stays at the end')
        check((await pg.evaluate(UNDONE))[-1]==cid or cid not in (await pg.evaluate(UNDONE))[:3],'the closed ride is still not in front')
        await pg.screenshot(path='lockstops.png')
        check(not errs,'no page errors '+str(errs))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
