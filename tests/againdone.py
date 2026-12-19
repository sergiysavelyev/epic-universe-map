# Riding a ride again later in the day (Sergiy 2026-12-19): ticking an earlier ride of it as done must not touch the
# next one. Search + on a ride you already did adds ride 2, not done, later than now; ride 2 can be done and ride 3 added the
# same way; a removed done repeat doesn't come back already ticked when added again.
# Run from tests/ with the site served at :8765.
import asyncio,json,datetime,sys
from helpers import route,SEED,mday,GO
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
D='2026-12-19'
fails=[]
def ok(c,msg):
    print(('PASS ' if c else 'FAIL ')+msg)
    if not c: fails.append(msg)
async def r(rt):
    u=rt.request.url
    if 'api.weather.gov' in u or 'themeparks.wiki' in u: return await rt.abort()
    return await route(rt)
INIT=("localStorage.setItem('parkSetup:epic-universe:"+D+"',JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null}));"
      "localStorage.setItem('parkSetupSplit:epic-universe','1');localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'"+D+"',askedOn:'"+D+"'}));"
      "localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'"+D+"',park:'epic-universe'}]}));localStorage.setItem('parkVisitsSeeded','1');")
ST="__map.STOPS.map((s,i)=>s.id+(__map.MARK&&0||'')+':'+(__map.dayList()[i].done?'done':'')+':'+__map.STEPS[i].time)"
async def addFromSearch(pg,name):
    await pg.evaluate("document.getElementById('lyFind').click()");await pg.wait_for_timeout(400)
    await pg.fill('#fq',name);await pg.wait_for_timeout(500)
    await pg.locator('#fres .fr').filter(has_text=name).first.locator('button[data-add]').click();await pg.wait_for_timeout(1200)
    await pg.evaluate("document.getElementById('findX').click()");await pg.wait_for_timeout(300)
async def markDone(pg,sid):
    await pg.evaluate(f"__map.pick(__map.STOPS.findIndex(s=>s.id==='{sid}'))");await pg.wait_for_timeout(300)
    await pg.click('#done');await pg.wait_for_timeout(1200)
def row(st,sid): return next((x for x in st if x.split(':')[0]==sid or x.rsplit(':',2)[0]==sid),None)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},has_touch=True,is_mobile=True,timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T10:30:00-05:00'))
        await pg.add_init_script(SEED);await pg.add_init_script("if(!sessionStorage.getItem('s')){sessionStorage.setItem('s','1');"+INIT+"}")
        await pg.route('**/*',r);await pg.goto(URL)
        for i in range(80):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(1500)
        await pg.evaluate("__map.closeSetup&&__map.closeSetup()");await pg.wait_for_timeout(300)
        ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
        rid=next(i for i in ids if i=='mario') if 'mario' in ids else ids[1]
        name=await pg.evaluate(f"__map.PACK.attractions.find(a=>a.id==='{rid}').name")
        await markDone(pg,rid)
        done=await pg.evaluate("Object.keys(JSON.parse(localStorage.getItem('parkDone:epic-universe:"+D+"')||'{}'))")
        ok(done==[rid],f'{rid} is done ({done})')
        await addFromSearch(pg,name.split(':')[0].split('™')[0])
        ids=await pg.evaluate("__map.STOPS.map(s=>s.id)");a2=f'again:{rid}:2'
        ok(a2 in ids,f'ride 2 added ({[i for i in ids if rid in i]})')
        dl=await pg.evaluate("__map.dayList()");k2=ids.index(a2)
        ok(not dl[k2]['done'],'ride 2 is not done because ride 1 was')
        ok(all(dl[k]['done'] or k==0 for k in range(k2) if ids[k]==rid),'ride 2 comes after ride 1')
        await markDone(pg,a2)
        await addFromSearch(pg,name.split(':')[0].split('™')[0])
        ids=await pg.evaluate("__map.STOPS.map(s=>s.id)");a3=f'again:{rid}:3';dl=await pg.evaluate("__map.dayList()")
        ok(a3 in ids and not dl[ids.index(a3)]['done'],'ride 3 added, not done, after rides 1 and 2 were done')
        # remove ride 3, tick... a removed repeat added again starts fresh
        await pg.evaluate(f"localStorage.setItem('parkDone:epic-universe:{D}',JSON.stringify(Object.assign(JSON.parse(localStorage.getItem('parkDone:epic-universe:{D}')),{{'again:{rid}:4':700}})))")
        await pg.evaluate("location.reload()");await pg.wait_for_timeout(500)
        for i in range(80):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(1500)
        await addFromSearch(pg,name.split(':')[0].split('™')[0])
        ids=await pg.evaluate("__map.STOPS.map(s=>s.id)");a4=f'again:{rid}:4';dl=await pg.evaluate("__map.dayList()")
        ok(a4 in ids and not dl[ids.index(a4)]['done'],'ride 4 starts not done even if an old tick for that number was saved')
        # the same through My day > Rides and shows: the ride-again button on a ride that is done
        await markDone(pg,a4)
        await pg.evaluate("document.getElementById('toast').classList.remove('show')")
        await pg.click('#lySetup');await pg.wait_for_timeout(400);await mday(pg,'rides')
        row=pg.locator(f'#setupBody label.sit:has(input[data-id="{rid}"])')
        print('  row:',(await row.inner_text()).replace('\n',' | '),'| buttons:',await row.locator('button').count())
        await row.locator(f'button[data-rep="{rid}"]').click();await pg.wait_for_timeout(300)
        await pg.click('#setupBack');await pg.wait_for_timeout(300)
        await pg.evaluate("__map.closeSetup&&__map.closeSetup()");await pg.wait_for_timeout(1500)
        ids=await pg.evaluate("__map.STOPS.map(s=>s.id)");dl=await pg.evaluate("__map.dayList()")
        print('  stops:',[(i,dl[k]['done'],dl[k]['time']) for k,i in enumerate(ids)][:12])
        a5=f'again:{rid}:5'
        ok(a5 in ids and not dl[ids.index(a5)]['done'],f'ride 5 from My day added, not done')
        lastdone=max(k for k in range(len(dl)) if dl[k]['done'])
        ok(a5 in ids and ids.index(a5)>lastdone,'ride 5 comes after everything already done')
        # tapping ride-again past the most it can plan goes back to the rides done so far, never fewer
        await pg.click('#lySetup');await pg.wait_for_timeout(400);await mday(pg,'rides')
        for i in range(3):
            await pg.locator(f'#setupBody button[data-rep="{rid}"]').click();await pg.wait_for_timeout(250)
        await pg.click('#setupBack');await pg.wait_for_timeout(300)
        await pg.evaluate("__map.closeSetup&&__map.closeSetup()");await pg.wait_for_timeout(1500)
        ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
        reps=sorted(i for i in ids if i.startswith(f'again:{rid}:'))
        ok(reps==[a2,a3,a4],f'the done rides 2 to 4 stay when the count wraps around ({reps})')
        done=await pg.evaluate("Object.keys(JSON.parse(localStorage.getItem('parkDone:epic-universe:"+D+"')||'{}'))")
        ok(all(x in done for x in (rid,a2,a4)),'their done ticks are kept')
        ok(not errs,f'no page errors {errs[:2]}')
        await ctx.close();await b.close()
    print('FAILED' if fails else 'All ride-again checks passed');sys.exit(1 if fails else 0)
asyncio.run(main())
