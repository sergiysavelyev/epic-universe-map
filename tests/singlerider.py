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
        await pg.add_init_script(SEED);await pg.add_init_script("localStorage.setItem('epicMode','standby');localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'2026-12-13',askedOn:'2026-12-13'}))")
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
        check(await pg.is_visible('[data-sr]'),'My day shows the Single rider switch under Standby')
        await pg.click('label:has([data-sr])');await pg.wait_for_timeout(200);await pg.click('#setupGo');await pg.wait_for_timeout(1500)
        check(await pg.evaluate("__map.SETUP.single")==True,'switch saved')
        mi=await pg.evaluate(STEP+"('ministry')");mc=await pg.evaluate(STEP+"('mine')");sd=await pg.evaluate(STEP+"('stardust')");print('ministry:',mi['meta']);print('mine:',mc['meta']);print('stardust:',sd['meta'])
        check(mi['badge']=='Single rider' and 'estimate: about a third of standby' in mi['meta'] and 'standby posted 90' in mi['meta'],'no posted single rider wait: about a third of standby, labelled an estimate')
        check(mc['badge']=='Single rider' and 'single rider posted 10' in mc['meta'],'posted single rider wait is used')
        check(sd['badge']=='Standby','a ride whose single rider line is not in the live data today stays standby')
        check('rides separately' in mi['desc'] and 'pre-show' in mi['desc'],'the card says the group is split and the pre-show is skipped')
        # Express: no switch
        await pg.click('#lySetup');await pg.wait_for_timeout(400);await pg.click('label:has([name="q"][value="express"])');await pg.wait_for_timeout(300)
        check(not await pg.is_visible('[data-sr]'),'no Single rider switch with Express')
        await pg.keyboard.press('Escape');await pg.wait_for_timeout(300)
        check(not errs,'no page errors '+str(errs[:3]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
