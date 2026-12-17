# Home edit mode (Sergiy 2026-12-17): long-press a stop on Home's day line, then drag stops to swap places or tap x to
# remove one; the rest of the day re-plans around each change, with Undo. Done (or Back) leaves edit mode.
import asyncio,datetime,sys,json
from helpers import route,FITOFF
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html';ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    u=rt.request.url
    if 'api.weather.gov' in u or 'themeparks.wiki' in u: return await rt.abort()
    return await route(rt)
D='2026-12-18'
INIT=(FITOFF+"localStorage.setItem('parkSetup:epic-universe:"+D+"',JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null}));"
      "localStorage.setItem('parkSetupSplit:epic-universe','1');localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'"+D+"',askedOn:'2026-12-17'}));"
      "localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'"+D+"',park:'epic-universe'}]}));localStorage.setItem('parkVisitsSeeded','1');")
IDS="__map.STOPS.map(s=>s.id)"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for mode,w,h,scheme in (('express',412,915,'dark'),('standby',375,812,'light')):
            ctx=await b.new_context(viewport={'width':w,'height':h},device_scale_factor=1,timezone_id='America/New_York',color_scheme=scheme)
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-17T08:00:00-05:00'))
            await pg.add_init_script(INIT+f"localStorage.setItem('epicMode','{mode}')")
            await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(6000)
            ids0=await pg.evaluate(IDS)
            check(await pg.locator('.tl li button[data-stop]').count()>5,f'[{mode}] Home shows the day line')
            # a plain tap still opens the map; a long-press enters edit mode instead
            bt=pg.locator('.tl li button[data-stop="2"]');bb=await bt.bounding_box()
            await pg.mouse.move(bb['x']+bb['width']/2,bb['y']+20);await pg.mouse.down();await pg.wait_for_timeout(700)
            check(await pg.locator('.tle').count()==1,f'[{mode}] long-press opens edit mode')
            await pg.mouse.up();await pg.wait_for_timeout(300)
            check(await pg.is_visible('#home') and await pg.evaluate("location.hash")!='#map',f'[{mode}] the long-press does not open the map')
            check(await pg.locator('.tle .tlx').count()==len(ids0)-1 and await pg.locator('[data-editdone]').count()==1,f'[{mode}] every stop but the arrival has an x, and there is Done')
            await pg.screenshot(path=f'homeedit_{mode}.png')
            # drag stop 2 down two rows by its grip
            g=pg.locator('.tle li[data-k="2"] .grip');gb=await g.bounding_box();rh=await pg.evaluate("(()=>{const a=document.querySelectorAll('.tle li');return a[2].getBoundingClientRect().top-a[1].getBoundingClientRect().top})()")
            x0,y0=gb['x']+gb['width']/2,gb['y']+gb['height']/2
            await pg.mouse.move(x0,y0);await pg.mouse.down()
            for i in range(1,11): await pg.mouse.move(x0,y0+rh*2.1*i/10);await pg.wait_for_timeout(20)
            await pg.screenshot(path=f'homeedit_drag_{mode}.png')
            await pg.mouse.up();await pg.wait_for_timeout(800)
            ids1=await pg.evaluate(IDS)
            moved=ids0[2]
            check(ids1.index(moved)==4,f'[{mode}] the dragged stop is now 4th ({ids1.index(moved)})')
            check(await pg.evaluate("__map.SETUP.keep")[-1:]==[moved] if False else (await pg.evaluate("__map.SETUP.keep"))[-1]==moved,f'[{mode}] the plan keeps the order up to it')
            t=await pg.evaluate("__map.dayList().map(x=>x.time)")
            check('Moved' in await pg.inner_text('#hToastT') and await pg.inner_text('#hToastB')=='Undo',f'[{mode}] a note with Undo')
            await pg.click('#hToastB');await pg.wait_for_timeout(600)
            check(await pg.evaluate(IDS)==ids0,f'[{mode}] Undo puts the day back')
            # remove a stop with its x
            n0=len(await pg.evaluate(IDS));name=await pg.inner_text('.tle li[data-k="3"] b')
            await pg.click('.tle li[data-k="3"] .tlx');await pg.wait_for_timeout(600)
            check(len(await pg.evaluate(IDS))==n0-1 and 'Removed' in await pg.inner_text('#hToastT'),f'[{mode}] x removes {name}')
            check(await pg.locator('.tle').count()==1,f'[{mode}] still editing after a remove')
            await pg.click('#hToastB');await pg.wait_for_timeout(600)
            check(len(await pg.evaluate(IDS))==n0,f'[{mode}] Undo brings it back')
            await pg.click('[data-editdone]');await pg.wait_for_timeout(400)
            check(await pg.locator('.tle').count()==0 and await pg.locator('.tl').count()==1,f'[{mode}] Done goes back to the day line')
            # Escape (like Back) also leaves edit mode
            bt=pg.locator('.tl li button[data-stop="3"]');bb=await bt.bounding_box()
            await pg.mouse.move(bb['x']+bb['width']/2,bb['y']+20);await pg.mouse.down();await pg.wait_for_timeout(700);await pg.mouse.up();await pg.wait_for_timeout(200)
            await pg.keyboard.press('Escape');await pg.wait_for_timeout(300)
            check(await pg.locator('.tle').count()==0,f'[{mode}] Back leaves edit mode')
            await pg.locator('.tl li button[data-stop="1"]').click();await pg.wait_for_timeout(1200)
            check(await pg.evaluate("location.hash")=='#map',f'[{mode}] a tap on a stop still opens the map')
            check(not errs,f'[{mode}] no page errors {errs[:2]}')
            await ctx.close()
        await b.close()
asyncio.run(main())
sys.exit(0 if ok else 1)
