# Single rider lines (Smart standby only): My day switch; on the day the live feed says which lines are open and any
# posted single rider wait, else the plan assumes about a third of standby (estimate); the group-split note shows.
# Also: Mark done is a plain tick (no ring).
import asyncio,json,datetime
from helpers import route,SEED,mday
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
W={"Stardust Racers":70,"Constellation Carousel":15,"Dragon Racer's Rally":30,"Hiccup's Wing Gliders":45,"Fyre Drill":5,"Harry Potter and the Battle at the Ministry™":90,
   "Mario Kart™: Bowser's Challenge":65,"Mine-Cart Madness™":50,"Yoshi's Adventure™":40,"Monsters Unchained: The Frankenstein Experiment":15,"Curse of the Werewolf":25}
SR={"Harry Potter and the Battle at the Ministry™":None,"Mine-Cart Madness™":10,"Curse of the Werewolf":None}
def feed():
    out=[]
    for n,w in W.items():
        q={"STANDBY":{"waitTime":w},"PAID_STANDBY":{"waitTime":None}}
        if n in SR: q["SINGLE_RIDER"]={"waitTime":SR[n]}
        out.append({"name":n,"entityType":"ATTRACTION","status":"OPERATING","queue":q})
    return {"liveData":out}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u and '/live' in u: return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(feed()),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov' in u or 'themeparks.wiki' in u: return await rt.abort()
    return await route(rt)
STEP="(id=>{const k=__map.STOPS.findIndex(s=>s.id===id);return k<0?null:{badge:__map.STEPS[k].badge,meta:__map.STEPS[k].meta,desc:__map.STEPS[k].desc}})"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,color_scheme='dark',timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat("2026-12-13T10:30:00-05:00"))
        await pg.add_init_script(SEED);await pg.add_init_script("if(!localStorage.getItem('epicMode'))localStorage.setItem('epicMode','standby');localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'2026-12-13',askedOn:'2026-12-13'}))")
        await pg.route('**/*',r);await pg.goto(URL)
        for i in range(80):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(2500)
        check(await pg.locator('#done svg circle').count()==0 and await pg.locator('#done svg path').count()==1,'Mark done is a plain tick, no ring')
        await pg.evaluate("document.getElementById('toast').classList.remove('show')")
        m0=await pg.evaluate(STEP+"('ministry')")
        check(m0['badge']=='Standby','before: standby lines')
        await pg.click('#lySetup');await pg.wait_for_timeout(400)
        check(await pg.locator('[data-sr]').count()==0,'no all-rides switch in Lines any more')
        await mday(pg,'rides')
        check(await pg.locator('[data-ssr]').count()==6,'Rides and shows: a single rider button on each of the 6 rides with a single rider line')
        check(await pg.locator('[data-ssr="drr"]').count()==0,'no button on a ride without a single rider line')
        for id in ('ministry','mine','stardust'): await pg.click(f'[data-ssr="{id}"]');await pg.wait_for_timeout(120)
        check(await pg.get_attribute('[data-ssr="ministry"]','aria-pressed')=='true','tapping turns it on for that ride')
        await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(1500)
        check(sorted(await pg.evaluate("__map.SETUP.sr"))==['mine','ministry','stardust'],'per-ride choice saved')
        mi=await pg.evaluate(STEP+"('ministry')");mc=await pg.evaluate(STEP+"('mine')");sd=await pg.evaluate(STEP+"('stardust')");ww=await pg.evaluate(STEP+"('werewolf')");print('ministry:',mi['meta']);print('mine:',mc['meta']);print('stardust:',sd['meta'])
        # stop lines are short since the calmer interface: "wait ~N min (N posted now)"; ~ marks an estimate (About says so)
        import re
        wm=re.search(r'wait ~(\d+) min',mi['meta'])
        check(mi['badge']=='Single rider' and wm and int(wm.group(1))<=45 and 'posted' not in mi['meta'],'no posted single rider wait: about a third of the 90 min standby, shown with ~ as an estimate')
        check(mc['badge']=='Single rider' and '(10 posted now)' in mc['meta'],'posted single rider wait is used')
        check(sd['badge']=='Standby','a ride whose single rider line is not in the live data today stays standby')
        check(ww['badge']=='Standby','a ride left off stays standby')
        check('rides separately' in mi['desc'] and 'pre-show' in mi['desc'],'the card says the group is split and the pre-show is skipped')
        # map view stop list: the same choice, one tap per ride
        await pg.evaluate("document.getElementById('toast').classList.remove('show')")
        await pg.evaluate("__map.pick(__map.STOPS.findIndex(s=>s.id==='werewolf'));document.getElementById('info').classList.add('open')")
        check(await pg.locator('#infoBody [data-lsr="werewolf"]').count()==1,'the stop card shows a single rider button on Werewolf')
        await pg.evaluate("document.querySelector('#infoBody [data-lsr=\"werewolf\"]').click()");await pg.wait_for_timeout(800)
        ww=await pg.evaluate(STEP+"('werewolf')")
        check(ww['badge']=='Single rider' and 'werewolf' in await pg.evaluate("__map.SETUP.sr"),'tap in the stop list turns single rider on for that ride and re-plans')
        await pg.evaluate("__map.pick(__map.STOPS.findIndex(s=>s.id==='werewolf'))")
        check(await pg.get_attribute('#infoBody [data-lsr="werewolf"]','aria-pressed')=='true','the card button shows it is on')
        await pg.evaluate("__map.pick(__map.STOPS.findIndex(s=>s.id==='ministry'))");await pg.evaluate("document.querySelector('#infoBody [data-lsr=\"ministry\"]').click()");await pg.wait_for_timeout(800)
        check((await pg.evaluate(STEP+"('ministry')"))['badge']=='Standby','tap again: back to the regular line')
        # Express: first ride uses Express (no button), a repeat can use single rider
        await pg.evaluate("""(()=>{const s=JSON.parse(localStorage.getItem('parkSetup:epic-universe'));s.adds=[{id:'again:mine:2',again:'mine'}];s.sr=[];localStorage.setItem('parkSetup:epic-universe',JSON.stringify(s));localStorage.setItem('epicMode','express')})()""")
        await pg.reload()
        for i in range(80):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(2500)
        await pg.click('#lySetup');await pg.wait_for_timeout(400);await mday(pg,'rides')
        check(await pg.locator('[data-ssr="mine"]').count()==1 and await pg.locator('[data-ssr="ministry"]').count()==0,'Express: single rider button only on rides planned more than once')
        await pg.keyboard.press('Escape');await pg.wait_for_timeout(300)
        await pg.evaluate("document.getElementById('toast').classList.remove('show')")
        await pg.evaluate("__map.pick(__map.STOPS.findIndex(s=>s.id==='mine'))")
        c1=await pg.locator('#infoBody [data-lsr="mine"]').count()
        await pg.evaluate("__map.pick(__map.STOPS.findIndex(s=>s.id==='again:mine:2'))")
        check(c1==0 and await pg.locator('#infoBody [data-lsr="mine"]').count()==1,'Express: a single rider button for Mine-Cart on the repeat only')
        await pg.evaluate("document.querySelector('#infoBody [data-lsr=\"mine\"]').click()");await pg.wait_for_timeout(800)
        m1=await pg.evaluate(STEP+"('mine')");m2=await pg.evaluate(STEP+"('again:mine:2')");print('mine 2:',m2['meta'])
        check(m1['badge']=='Express','first Mine-Cart ride still uses Express')
        check(m2['badge']=='Single rider' and m2['meta'].startswith('Single rider line ~') and 'single rider posted 10' in m2['meta'],'repeat ride uses the single rider line (posted wait today)')
        check(not errs,'no page errors '+str(errs[:3]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
