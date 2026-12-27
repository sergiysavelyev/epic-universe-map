# Home calendar: add a visit (full-screen page), park icon on the day, open the map, back to home, edit and remove a visit, swipe pop-ups away.
# Future-day plan: at 8:23 PM with tonight's rides closed, a visit next week plans from opening (or the
# arrival time) with typical waits, not from the clock. AR shows a dark loading screen until the camera runs.
# Run from tests/ with the site served at :8765. Writes home_*.png.
import asyncio,json,datetime
from helpers import mday,route,SEED,GO
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
NAMES=["Stardust Racers","Constellation Carousel","Dragon Racer's Rally","Hiccup's Wing Gliders","Fyre Drill","Harry Potter and the Battle at the Ministry™","Mario Kart™: Bowser's Challenge","Mine-Cart Madness™","Yoshi's Adventure™","Monsters Unchained: The Frankenstein Experiment","Curse of the Werewolf"]
# tonight: everything closed except Stardust and the carousel (as in the screenshot that reported the bug)
LIVE={"liveData":[{"name":n,"entityType":"ATTRACTION","status":"OPERATING" if n in NAMES[:2] else "CLOSED","queue":{"STANDBY":{"waitTime":10}}} for n in NAMES]}
SCHED={"schedule":[{"date":"2026-12-19","type":"OPERATING","openingTime":"2026-12-19T09:00:00-05:00","closingTime":"2026-12-19T21:00:00-05:00"}]}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u:
        body=SCHED if '/schedule' in u else LIVE
        return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(body),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov' in u: return await rt.abort()
    return await route(rt)
async def swipe(pg,sel,dx,dy):
    await pg.evaluate('''([sel,dx,dy])=>{const el=document.querySelector(sel),r=el.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+20;
      const T=(cx,cy)=>new Touch({identifier:1,target:el,clientX:cx,clientY:cy});
      el.dispatchEvent(new TouchEvent('touchstart',{bubbles:true,cancelable:true,touches:[T(x,y)],changedTouches:[T(x,y)]}));
      for(let i=1;i<=8;i++)el.dispatchEvent(new TouchEvent('touchmove',{bubbles:true,cancelable:true,touches:[T(x+dx*i/8,y+dy*i/8)],changedTouches:[T(x+dx*i/8,y+dy*i/8)]}));
      el.dispatchEvent(new TouchEvent('touchend',{bubbles:true,cancelable:true,touches:[],changedTouches:[T(x+dx,y+dy)]}))}''',[sel,dx,dy])
def mins(t):
    h,m=t.split(' ')[0].split(':');return int(h)%12*60+int(m)+(720 if t.endswith('PM') else 0)
import sys,time
VPS=[({'width':412,'height':915},'dark'),({'width':375,'height':667},'light')][:int(sys.argv[1]) if len(sys.argv)>1 else 2]
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for vp,scheme in VPS:
            ctx=await b.new_context(viewport=vp,device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-09T20:23:00-05:00'))
            await pg.add_init_script(SEED);await pg.add_init_script("localStorage.setItem('epicMode','standby')")
            await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(2500)
            w=vp['width']
            check(await pg.is_visible('#home'),f'{w}: the app starts on the calendar')
            check(await pg.locator('#hCal,#hMon,#hAdd,#hList,#lyMode,#zin,#hHero,#hToday').count()==0,'home has no month grid, date header or duplicate ways in')
            check(await pg.locator('#hVis .tlh').count()==0 and await pg.is_visible('#hAddV'),'empty home shows just Add a visit')
            await pg.screenshot(path=f'home_empty_{w}.png')
            await pg.click('#hAddV');await pg.wait_for_timeout(1000)
            box=await pg.evaluate("(()=>{const r=document.getElementById('hPage').getBoundingClientRect();return [r.left,r.top,r.width,r.height]})()")
            check(await pg.is_visible('#hPage') and [round(x) for x in box]==[0,0,vp['width'],vp['height']],f'Add a visit opens a full-screen page {box}')
            check(await pg.locator('#hPage .hgrid .d:not(.x)').count()==31 and await pg.get_attribute('#hPage [data-d="2026-12-09"]','aria-current')=='date','it shows this month with today marked')
            check(await pg.is_disabled('#hPage [data-d="2026-12-08"]'),'past days cannot be picked')
            grid=await pg.evaluate("document.querySelector('#hPage .hgrid').getBoundingClientRect().height")
            check(grid<vp['width'],f'the calendar is compact, not stretched ({grid}px)')
            check(await pg.locator('#hPage [data-mon]').count()==0,'no month arrows: the month name is the picker')
            await pg.click('#hPage .mpk');await pg.wait_for_timeout(400)
            check(await pg.is_visible('#mDrum') and await pg.locator('#mDrum [data-dm]').count()==24 and 'December' in await pg.inner_text('#mDrum .on'),'tapping the month opens the month drum at this month')
            await pg.evaluate("(()=>{const r=document.querySelector('#mDrum .dr');r.scrollTop=r.querySelector('button').offsetHeight})();0");await pg.wait_for_timeout(500)
            try: await pg.wait_for_function("document.querySelector('#mDrum .on').innerText.includes('January')&&document.querySelector('#hPage .mcal h2').innerText.includes('January')",timeout=4000)   # a busy machine settles the scroll later
            except Exception: pass
            check('January' in await pg.inner_text('#hPage .mcal h2') and 'January' in await pg.inner_text('#mDrum .on'),'rolling the drum shows the next month')
            await pg.click('#mDrum [data-dm="0"]');await pg.wait_for_timeout(800)
            check(not await pg.is_visible('#mDrum') and 'December' in await pg.inner_text('#hPage .mcal h2'),'tapping a month picks it and closes the drum')
            await pg.click('#hPage [data-d="2026-12-19"]');await pg.wait_for_timeout(300)
            check('December 19' in await pg.inner_text('#hPageB') and await pg.locator('[data-pick="epic-universe"]').count()==1,'picking a day asks for the park')
            await pg.screenshot(path=f'home_add_{w}.png')
            await swipe(pg,'#hPage',160,0);await pg.wait_for_timeout(800)
            check(await pg.is_visible('#hPage') and 'Pick a day' in await pg.inner_text('#hPageB'),'swiping right goes back a step, to the calendar')
            await pg.click('#hPage [data-d="2026-12-19"]');await pg.wait_for_timeout(300)
            await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(1600)
            check(not await pg.is_visible('#hPage'),'picking a park closes the page')
            check(await pg.is_visible('#setup') and await pg.inner_text('#setupH')=='Rides and shows' and await pg.is_visible('#setupSteps') and await pg.evaluate("__map.VDAY.date")=='2026-12-19','then plans that visit step by step, starting with Rides and shows')
            await pg.screenshot(path=f'home_plan_{w}.png')
            await pg.evaluate(GO);await pg.wait_for_timeout(900)
            check(not await pg.is_visible('#setup') and await pg.is_visible('#home') and 'Tap it to open your plan' in await pg.inner_text('#hToast'),'Plan my day returns to Home with a note')
            hero=await pg.inner_text('#hVis');check('Epic Universe' in hero and 'in 10 days' in hero.lower(),f'the visit card counts down: {hero!r}')
            await pg.screenshot(path=f'home_added_{w}.png')
            await pg.click('#hAddV');await pg.wait_for_timeout(700);await pg.click('#hPage [data-d="2026-12-19"]');await pg.wait_for_timeout(300)
            check(await pg.is_disabled('[data-pick="epic-universe"]'),'a park already planned that day cannot be added twice')
            await pg.click('#hBack');await pg.wait_for_timeout(300);await pg.click('#hBack');await pg.wait_for_timeout(700)
            check(not await pg.is_visible('#hPage'),'the chevron steps back to home')
            # open the visit
            await pg.click('#hVis [data-open="2026-12-19/epic-universe"]')
            for i in range(60):
                await pg.wait_for_timeout(400)
                if not await pg.is_visible('#loadmsg'): break
            await pg.wait_for_timeout(2500)
            check(not await pg.is_visible('#home') and await pg.evaluate('location.hash')=='#map','tapping the visit opens the map')
            check(await pg.evaluate('__map.VDAY.date')=='2026-12-19','for that visit\'s date')
            h=await pg.evaluate('__map.HOURS')
            check(h['open']==540 and h['close']==1260 and h['src']=='schedule',f'uses the published hours for that date {h}')
            steps=await pg.evaluate("__map.STEPS.map((s,k)=>({id:__map.STOPS[k].id,time:s.time,badge:s.badge}))")
            print('  plan:',' | '.join(s['time']+' '+s['id']+' '+s['badge'] for s in steps[:5]))
            check(steps[0]['time']=='8:00 AM','arrival an hour before the 9 AM opening')
            check(all(mins(s['time'])>=540 and mins(s['time'])<1260+60 for s in steps[1:] if ':' in s['time']),'every stop is within that day\'s hours, not from 8:23 PM')
            check(not any(s['badge'] in ('Closed','Down') for s in steps),'tonight\'s closed rides are not carried into next week')
            await pg.click('#now');await pg.wait_for_timeout(400)
            plan=await pg.evaluate("__map.planText()");print('  ',plan[:330].replace('\n',' '))
            check('crowd ~' in plan and 'done ~' in plan,'plan card shows the crowd and finish, marked ~ as estimates')
            check('from live waits' not in plan,'no live crowd level for a future day')
            await pg.screenshot(path=f'home_map_{w}.png')
            check(not any([await pg.is_visible(x) for x in ['#infoX','#popX','#findX','#setupX']]),'no close buttons: pop-ups swipe away')
            last=await pg.evaluate("(()=>{const r=document.getElementById('lyLayers').getBoundingClientRect();return r.right})()")
            check(last<=vp['width']-4,f'the top buttons fit on screen ({last} of {vp["width"]})')
            ctl=await pg.evaluate("(()=>{const r=document.querySelector('.ctl').getBoundingClientRect();return r.top})()")
            check(ctl>vp['height']*0.35,f'side buttons sit lower right, above the day strip ({ctl})')
            await pg.evaluate("document.getElementById('infoX').click()")
            # search: scrolling the results up must not drag the search box away
            await pg.click('#lyFind');await pg.wait_for_timeout(700)
            top0=await pg.evaluate("document.getElementById('find').getBoundingClientRect().top")
            await swipe(pg,'#fres .fr:nth-child(3) .fgo',0,-200);await pg.wait_for_timeout(500)
            top1=await pg.evaluate("document.getElementById('find').getBoundingClientRect().top")
            check(await pg.is_visible('#find') and abs(top1-top0)<1,f'scrolling the search list leaves the box in place ({top0} -> {top1})')
            await swipe(pg,'#find .frow',0,140);await pg.wait_for_timeout(600)
            check(not await pg.is_visible('#find'),'swiping the search panel down closes it')
            # whole day lives in the layers panel, with a label
            await pg.click('#lyLayers');await pg.wait_for_timeout(200)
            check('All stops' in await pg.inner_text('#layersP'),'whole day is a labelled option under layers')
            await pg.click('#lyAll');await pg.wait_for_timeout(200)
            check(await pg.get_attribute('#lyAll','aria-pressed')=='true','and it toggles')
            await pg.click('#lyAll');await pg.click('#lyLayers');await pg.wait_for_timeout(200)
            # arrival time
            await pg.click('#lySetup');await pg.wait_for_timeout(400)
            await swipe(pg,'#setup .shead',0,200);await pg.wait_for_timeout(1000)
            check(not await pg.is_visible('#setup'),'My day swipes down to close')
            await pg.click('#lySetup');await pg.wait_for_timeout(400)
            await mday(pg,'arrive');await pg.click('[data-arr-at="later"]');await pg.fill('#sArr','12:30');await pg.dispatch_event('#sArr','change');await pg.wait_for_timeout(200)
            await pg.screenshot(path=f'home_arrive_{w}.png')
            await pg.evaluate(GO);await pg.wait_for_timeout(1500)
            steps=await pg.evaluate("__map.STEPS.map(s=>s.time)")
            check(steps[0]=='12:30 PM' and all(mins(t)>=750 for t in steps[1:] if ':' in t),f'a 12:30 PM arrival starts the plan then ({steps[:3]})')
            check(await pg.evaluate("__map.SETUP.arriveAt")==750,'the 12:30 PM arrival is saved')
            # home button, then Back from the map
            await pg.click('#lyHome');await pg.wait_for_timeout(500)
            check(await pg.is_visible('#home') and await pg.evaluate('location.hash')=='','the home button returns to the calendar')
            await pg.click('#hVis .tlh [data-open="2026-12-19/epic-universe"]');await pg.wait_for_timeout(1200)
            check(not await pg.is_visible('#home'),'the visit card opens the map')
            await pg.go_back();await pg.wait_for_timeout(600)
            check(await pg.is_visible('#home'),'the phone\'s Back returns to the calendar')
            # edit: move the date, then remove with undo
            await pg.click('#hVis [data-edit="2026-12-19/epic-universe"]');await pg.wait_for_timeout(600)
            check(await pg.is_visible('#hPage') and 'Remove visit' in await pg.inner_text('#hPageB'),'the pencil opens a full-screen edit page')
            check(await pg.locator('#hPage input[type=date]').count()==0 and await pg.locator('#hPage .hgrid .d.sel[data-d="2026-12-19"]').count()==1,'the date is picked on the same in-app calendar')
            await pg.screenshot(path=f'home_edit_{w}.png')
            # My day from the edit page: the plan sheet opens over the calendar for that visit
            await pg.click('#hPage [data-myday]');await pg.wait_for_timeout(500)
            check(await pg.is_visible('#setup') and await pg.evaluate("document.getElementById('setup').classList.contains('over')") and await pg.evaluate('__map.VDAY.date')=='2026-12-19','My day opens over home for this visit')
            await swipe(pg,'#setup .shead',0,200);await pg.wait_for_timeout(1000)
            check(not await pg.is_visible('#setup') and await pg.is_visible('#hPage'),'swiping My day away returns to the edit page')
            await pg.click('#hPage .hgrid [data-d="2026-12-22"]');await pg.wait_for_timeout(300)
            check(await pg.locator('#hVis .tlh [data-open="2026-12-22/epic-universe"]').count()==1 and await pg.locator('#hVis [data-open="2026-12-19/epic-universe"]').count()==0 and await pg.locator('#hPage .hgrid .d.sel[data-d="2026-12-22"]').count()==1,'changing the date moves the visit')
            check(await pg.evaluate('__map.VDAY.date')=='2026-12-22','and the plan follows it')
            await pg.click('#hPage [data-del]');await pg.wait_for_timeout(600)
            check(await pg.locator('#hVis .tlh').count()==0 and await pg.locator('#hWeek [data-day="2026-12-22"] i span').count()==0 and not await pg.is_visible('#hPage'),'remove takes the visit off home')
            await pg.click('#hToastB');await pg.wait_for_timeout(300)
            check(await pg.locator('#hVis .tlh [data-open="2026-12-22/epic-universe"]').count()==1,'undo brings it back')
            # every visit can be edited: add one next month, edit it from its card
            await pg.click('#hAddV');await pg.wait_for_timeout(700);await pg.click('#hPage .mpk');await pg.wait_for_timeout(300);await pg.click('#mDrum [data-dm="1"]');await pg.wait_for_timeout(300);await pg.click('#hPage [data-d="2027-01-05"]');await pg.wait_for_timeout(300)
            await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(1000)
            await pg.evaluate(GO);await pg.wait_for_timeout(800)
            check(await pg.locator('#hVis .tlh [data-open="2027-01-05/epic-universe"]').count()==1 and await pg.locator('#hWeek [data-day="2027-01-05"] i span').count()==1,'home jumps to the new visit, with a dot on its day')
            await pg.click('#hVis [data-edit="2027-01-05/epic-universe"]');await pg.wait_for_timeout(600)
            check('January 5' in await pg.inner_text('#hPageB') and await pg.locator('#hPage [data-myday]').count()==1,'any visit opens its own edit page with My day')
            await pg.click('#hBack');await pg.wait_for_timeout(600)
            # the week strip walks back to the other visit
            check(await pg.locator('#hWeek [data-wk]').count()==0,'no week arrows on Home: the month name is the picker')
            await pg.click('#hWeek .mpk');await pg.wait_for_timeout(400)
            await pg.click('#mDrum [data-dm="3"]');await pg.wait_for_timeout(400)
            x=await pg.evaluate("(()=>{const wd=document.querySelector('#hWeek .wd'),b=wd.querySelector('[data-day=\"2027-03-01\"]');return b?Math.round(b.offsetLeft-wd.scrollLeft):null})()")
            check(x==0 and 'March' in await pg.inner_text('#hWeek .mpk'),f'picking March on the drum brings March 1 to the start of the strip ({x})')
            await pg.click('#hWeek .mpk');await pg.wait_for_timeout(400)
            await pg.click('#mDrum [data-dm="0"]');await pg.wait_for_timeout(400)
            await pg.click('#hWeek [data-day="2026-12-22"]');await pg.wait_for_timeout(300)
            check(await pg.locator('#hWeek [data-day="2026-12-22"] i span').count()==1 and await pg.locator('#hVis .tlh [data-open="2026-12-22/epic-universe"]').count()==1,'every upcoming visit is on its day in the week strip')
            # reload while on the map stays on the map
            await pg.click('#hVis .tlh [data-open="2026-12-22/epic-universe"]');await pg.wait_for_timeout(800);await pg.reload()
            await pg.wait_for_timeout(3000)
            check(not await pg.is_visible('#home') and await pg.evaluate('__map.VDAY.date')=='2026-12-22','reloading the map keeps the map and the visit')
            # AR: a camera that is slow to start shows a dark loading screen, never the video placeholder
            await pg.evaluate("navigator.mediaDevices.getUserMedia=()=>new Promise(()=>{});0")
            await pg.click('#arB');await pg.wait_for_timeout(500)
            st=await pg.evaluate("({load:getComputedStyle(document.getElementById('arLoad')).display,vid:getComputedStyle(document.getElementById('arV')).opacity,top:getComputedStyle(document.getElementById('arTop')).visibility,poster:document.getElementById('arV').getAttribute('poster').slice(0,15)})")
            check(st['load']!='none' and st['vid']=='0' and st['top']=='hidden' and st['poster'].startswith('data:image/gif'),f'AR waits on a dark loading screen {st}')
            await pg.screenshot(path=f'home_arload_{w}.png')
            await pg.click('#arInfo');await pg.wait_for_timeout(200)
            check(await pg.is_visible('#arMore'),'the AR i button opens its panel')
            await swipe(pg,'#arMore',0,160);await pg.wait_for_timeout(500)
            check(not await pg.is_visible('#arMore'),'the AR info panel swipes away')
            check(await pg.evaluate("document.getElementById('arMore').getAttribute('style')||''")=='','the AR info panel folds away and leaves no styles behind')
            await pg.click('#arX')
            check(errs==[],f'no page errors {errs[:3]}')
            await ctx.close()
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
