# Tidy stop card + slow lines: the stop card keeps only the stop's own text; the day summary, live-data credit and weather
# note sit at the top of My day; Mark done is an SVG ring check; a climbing posted wait and a slow line you are standing in
# both offer a plan change (estimates), and the day's pace from your own timing scales the plan.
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
W={}
def feed():
    return {"liveData":[{"name":n,"entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":W.get(n,30)}}} for n in NAMES]}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u: return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(feed()),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov' in u: return await rt.abort()
    return await route(rt)
async def load(pg):
    await pg.goto(URL)
    for i in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    await pg.wait_for_timeout(3000)
NEXT="(()=>{const S=__map.STEPS;for(let k=1;k<S.length;k++){if(__map.DONEID[__map.STOPS[k].id]===undefined)return k}return -1})()"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,color_scheme='dark',timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(T(11)))
        await pg.add_init_script(SEED);await pg.add_init_script("localStorage.setItem('epicMode','standby')")
        await pg.route('**/*',r);await load(pg)
        hide="document.getElementById('toast').classList.remove('show')"
        await pg.evaluate(hide)
        # 1) the stop card keeps only the stop
        await pg.evaluate("__map.pick(1)");await pg.wait_for_timeout(300)
        card=await pg.inner_text('#infoBody')
        check('Powered by' not in card and 'Weather' not in card and 'Live data' not in card,'stop card has no credit or weather line')
        check(await pg.locator('#info #plan').count()==0,'stop card has no whole-day summary')
        check(await pg.locator('#done svg .dtick').count()==1 and '✓' not in await pg.inner_text('#done'),'Mark done is an SVG ring check, not a text tick')
        # 1b) tapping a stop in the list keeps the card open on that stop, actions included
        await pg.click('#now');await pg.wait_for_timeout(500)
        await pg.click('#list li#l3');await pg.wait_for_timeout(700)
        t3=await pg.evaluate("__map.STEPS[3].title")
        check(await pg.evaluate("document.getElementById('info').classList.contains('open')") and t3 in await pg.inner_text('#infoBody h2'),'list tap keeps the card open and shows that stop')
        check(await pg.evaluate("document.getElementById('info').scrollTop")<5 and await pg.is_visible('#infoBody [data-adj=now]'),'the card scrolls up to the stop and its buttons')
        await pg.click('#infoX') if await pg.is_visible('#infoX') else await pg.evaluate("document.getElementById('info').classList.remove('open')")
        # 2) My day carries the summary, the linked credit and the weather source
        await pg.evaluate("__map.openSetup(false)");await pg.wait_for_timeout(400)
        s=await pg.inner_text('#setupBody #plan');print('My day summary:',s.replace('\n',' | ')[:400])
        check('Sat, Dec 19' in s or 'Today' in s,'My day summary shows the date')
        check(await pg.locator('#setupBody #plan a[href="https://themeparks.wiki/"]').count()==1,'My day shows the linked Powered by ThemeParks.wiki credit')
        await pg.keyboard.press('Escape');await pg.wait_for_timeout(300)
        # 3) the next ride's posted wait climbs: offer another ride first
        n=await pg.evaluate(NEXT);nid=await pg.evaluate(f"__map.STOPS[{n}].id");name=await pg.evaluate(f"__map.STEPS[{n}].title")
        print('next stop:',nid,name)
        full=[x for x in NAMES if x.startswith(name.split(':')[0][:12])]
        await pg.clock.fast_forward(10*60000);await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(800);await pg.evaluate(hide)
        for x in full: W[x]=95
        await pg.clock.fast_forward(10*60000);await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(1500)
        t=await pg.inner_text('#toast');print('toast:',t.replace('\n',' | '))
        check('Line climbing' in t and 'Up from 30 to 95 min' in t,'climbing wait nudge names the ride and the climb')
        btn=await pg.inner_text('#toastU')
        if btn=='Switch':
            await pg.click('#toastU');await pg.wait_for_timeout(1200)
            n2=await pg.evaluate(NEXT);check(await pg.evaluate(f"__map.STOPS[{n2}].id")!=nid,'Switch puts another ride first')
        else:
            check(btn=='Skip it' and 'Still your best next ride' in t,'when nothing beats it, the nudge says so and offers to skip')
        await pg.evaluate(hide);n2=await pg.evaluate(NEXT)
        for x in full: W[x]=30
        await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(800);await pg.evaluate(hide)
        # 4) standing in a slow line: location says you reached the entrance, the posted wait was 30, 55 min later still there
        k=n2;xy=await pg.evaluate(f"__map.STOPS[{k}].xy");await pg.evaluate(f"__map.pick({k})")
        await pg.evaluate(f"__map.S.gps={{x:{xy[0]+10},y:{xy[1]},acc:10}};__map.lineWatch()")
        j=await pg.evaluate("__map.LINE.join");print('join:',j)
        check(j and j['posted']==30,'reaching the entrance starts the line timer with the posted wait')
        f0=await pg.evaluate("__map.PLANINFO.finish")
        await pg.clock.fast_forward(40*60000);await pg.evaluate(hide);await pg.evaluate("__map.lineWatch()");await pg.wait_for_timeout(300)
        check('Slow line' not in await pg.inner_text('#toast') or not await pg.is_visible('#toast'),'40 min for a posted 30 is not called slow')
        await pg.clock.fast_forward(15*60000);await pg.evaluate(hide);await pg.evaluate("__map.lineWatch()");await pg.wait_for_timeout(500)
        t=await pg.inner_text('#toast');print('toast:',t.replace('\n',' | '))
        check('Slow line' in t and 'posted 30' in t and 'estimate' in t,'slow-line nudge after 55 min, labelled an estimate')
        await pg.click('#toastU');await pg.wait_for_timeout(1500)
        pc=await pg.evaluate("__map.LINE.pace");f1=await pg.evaluate("__map.PLANINFO.finish");print('pace',pc,'finish',f0,'->',f1)
        check(pc and pc>1.5,'Re-plan sets the day pace from your time in line')
        check('slower than posted' in await pg.evaluate("__map.planText()"),'My day says the plan uses the slower pace (estimate)')
        LJ=json.dumps(await pg.evaluate("__map.LINE"));check(not any(k in LJ for k in ['"x"','"lat"','"lon"']),'no positions are stored, only times')
        # 5) finishing the ride adds a timed sample
        jid=j['id'];await pg.evaluate(hide);await pg.evaluate(f"__map.pick(__map.STOPS.findIndex(s=>s.id==='{jid}'))");print('join before done:',await pg.evaluate("__map.LINE.join"));await pg.click('#done');await pg.wait_for_timeout(1200)
        sm=await pg.evaluate("__map.LINE.samples");print('samples:',sm)
        check(len(sm)==1 and sm[0]['posted']==30 and sm[0]['waited']>=45,'Mark done records your real wait')
        # 6) Use posted waits in My day turns it off
        await pg.evaluate(hide);await pg.evaluate("__map.openSetup(false)");await pg.wait_for_timeout(400)
        await pg.click('[data-pace]');await pg.wait_for_timeout(800)
        check(not await pg.evaluate("__map.LINE.pace"),'Use posted waits clears the pace')
        await pg.screenshot(path='/tmp/shot-myday.png')
        check(not errs,'no page errors '+str(errs[:3]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
