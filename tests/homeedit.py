# Home edit (Sergiy 2026-12-17, refined on build 164): long-press a stop on Home's day line and only that stop can be dragged
# (the line scrolls at its edges) or removed with its x; the rest of the day re-plans around each change, with Undo. Done (or Back) leaves edit mode.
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
            async def press(k,hold=700):
                bt=pg.locator(f'.tl li button[data-stop="{k}"]');await bt.scroll_into_view_if_needed();bb=await bt.bounding_box()
                await pg.mouse.move(bb['x']+bb['width']/2,bb['y']+20);await pg.mouse.down();await pg.wait_for_timeout(hold);return bb['x']+bb['width']/2,bb['y']+20
            # a long-press puts just that stop in edit mode, in the same day line
            x0,y0=await press(2)
            check(await pg.locator('.tl li.ed').count()==1 and await pg.locator('.tl li.ed[data-k="2"] .tlx').count()==1,f'[{mode}] long-press edits only that stop, with an x')
            check(await pg.locator('.tl li button[data-stop]').count()==len(ids0),f'[{mode}] the day line stays as it is')
            await pg.mouse.up();await pg.wait_for_timeout(300)
            check(await pg.is_visible('#home') and await pg.evaluate("location.hash")!='#map',f'[{mode}] the long-press does not open the map')
            anim=await pg.evaluate("getComputedStyle(document.querySelector('.tl li.ed>button[data-stop]')).animationName")
            check(anim=='tlShake',f'[{mode}] the stop shakes a little ({anim})')
            await pg.screenshot(path=f'homeedit_{mode}.png')
            # drag it down past two stops
            bb=await pg.locator('.tl li.ed>button[data-stop]').bounding_box();x0,y0=bb['x']+bb['width']/2,bb['y']+20
            t4=await pg.locator('.tl li[data-k="4"]').bounding_box()
            await pg.mouse.move(x0,y0);await pg.mouse.down()
            ty=t4['y']+t4['height']*0.75
            for i in range(1,13): await pg.mouse.move(x0,y0+(ty-y0)*i/12);await pg.wait_for_timeout(25)
            sh=await pg.evaluate("[...document.querySelectorAll('.tl>li')].filter(el=>!el.classList.contains('drag')&&el.style.transform&&el.style.transform.includes('-')).length")
            check(sh>=2,f'[{mode}] the stops it passes slide up out of its way ({sh} moved)')
            await pg.screenshot(path=f'homeedit_drag_{mode}.png')
            await pg.mouse.up();await pg.wait_for_timeout(800)
            ids1=await pg.evaluate(IDS);moved=ids0[2]
            check(ids1.index(moved)==4,f'[{mode}] the dragged stop is now 4th ({ids1.index(moved)})')
            rest=[x for x in ids0 if x!=moved];rest.insert(4,moved)
            check(ids1==rest,f'[{mode}] the other stops keep their order, only the times change')
            check('Moved' in await pg.inner_text('#hToastT') and await pg.inner_text('#hToastB')=='Undo',f'[{mode}] a note with Undo')
            check(await pg.locator('.tl li.ed').count()==0,f'[{mode}] editing ends after the move')
            await pg.click('#hToastB');await pg.wait_for_timeout(600)
            check(await pg.evaluate(IDS)==ids0,f'[{mode}] Undo puts the day back')
            # remove a stop with its x
            n0=len(ids0);await press(3);await pg.mouse.up();await pg.wait_for_timeout(300)
            await pg.click('.tl li.ed .tlx');await pg.wait_for_timeout(700)
            check(len(await pg.evaluate(IDS))==n0-1 and 'Removed' in await pg.inner_text('#hToastT'),f'[{mode}] x removes it')
            await pg.click('#hToastB');await pg.wait_for_timeout(600)
            check(len(await pg.evaluate(IDS))==n0,f'[{mode}] Undo brings it back')
            # a tap elsewhere ends editing without opening the map
            await press(3);await pg.mouse.up();await pg.wait_for_timeout(300)
            await pg.locator('.tl li button[data-stop="5"]').click();await pg.wait_for_timeout(500)
            check(await pg.locator('.tl li.ed').count()==0 and await pg.evaluate("location.hash")!='#map',f'[{mode}] a tap elsewhere ends editing')
            # Escape (like Back) also ends it
            await press(3);await pg.mouse.up();await pg.wait_for_timeout(200)
            await pg.keyboard.press('Escape');await pg.wait_for_timeout(300)
            check(await pg.locator('.tl li.ed').count()==0,f'[{mode}] Back ends editing')
            # holding a dragged stop at the bottom edge scrolls the day line
            await pg.evaluate("document.getElementById('hVis').scrollTop=0");await pg.wait_for_timeout(200)
            x0,y0=await press(2)
            vb=await pg.evaluate("(()=>{const r=document.getElementById('hVis').getBoundingClientRect();return r.bottom})()")
            for i in range(1,9): await pg.mouse.move(x0,y0+(vb-20-y0)*i/8);await pg.wait_for_timeout(25)
            await pg.wait_for_timeout(900)
            st=await pg.evaluate("document.getElementById('hVis').scrollTop")
            check(st>60,f'[{mode}] the line scrolls while the stop is held at the edge ({st})')
            await pg.mouse.move(x0,y0);await pg.wait_for_timeout(100);await pg.mouse.up();await pg.wait_for_timeout(600)
            await pg.evaluate("document.getElementById('hToastB').click()");await pg.wait_for_timeout(400)
            await pg.keyboard.press('Escape');await pg.evaluate("document.getElementById('hVis').scrollTop=0");await pg.wait_for_timeout(300)
            # an own stop placed first: a ride can still be moved in front of it (it then follows the ride)
            await pg.evaluate("(()=>{const S=__map.SETUP;const d=__map.DEST.find(x=>/Starbucks/.test(x.n));localStorage.setItem('parkSetup:epic-universe:"+D+"',JSON.stringify(Object.assign({},S,{adds:[{id:'place:starbucks@'+Math.round(d.xy[0])+','+Math.round(d.xy[1]),name:d.n,kind:'Food',xy:d.xy,min:20,dining:'starbucks',after:__map.STOPS[0].id}],keep:[]})))})();0")
            await pg.evaluate("__map.openDay('2026-12-19');__map.openDay('"+D+"');__map.HOME_REDRAW=1;window.HOME.redraw();0");await pg.wait_for_timeout(800)
            ids=await pg.evaluate(IDS);print('  ids:',ids[:4])
            check(ids[1].startswith('place:starbucks'),f'[{mode}] Starbucks is first after arriving')
            r2=ids[2];x0,y0=await press(2)
            t1=await pg.locator('.tl li[data-k="1"]').bounding_box()
            for i in range(1,11): await pg.mouse.move(x0,y0+(t1['y']+6-y0)*i/10);await pg.wait_for_timeout(25)
            await pg.mouse.up();await pg.wait_for_timeout(800)
            ids=await pg.evaluate(IDS)
            check(ids[1]==r2 and ids[2].startswith('place:starbucks'),f'[{mode}] a ride moves before Starbucks ({ids[1]}, {ids[2]})')
            # and Starbucks can go after the next ride; nothing else moves
            before=ids[:];x0,y0=await press(2)
            t3=await pg.locator('.tl li[data-k="3"]').bounding_box()
            for i in range(1,11): await pg.mouse.move(x0,y0+(t3['y']+t3['height']*0.8-y0)*i/10);await pg.wait_for_timeout(25)
            await pg.mouse.up();await pg.wait_for_timeout(800)
            ids=await pg.evaluate(IDS);want=before[:];sb=want.pop(2);want.insert(3,sb)
            check(ids==want,f'[{mode}] Starbucks moves one stop later and the rest keep their order ({ids[:5]})')
            await pg.locator('.tl li button[data-stop="1"]').click();await pg.wait_for_timeout(1200)
            check(await pg.evaluate("location.hash")=='#map',f'[{mode}] a tap on a stop still opens the map')
            check(not errs,f'[{mode}] no page errors {errs[:2]}')
            await ctx.close()
            # a phone: hold a stop and keep dragging without lifting the finger
            ctx=await b.new_context(viewport={'width':w,'height':h},device_scale_factor=1,timezone_id='America/New_York',color_scheme=scheme,has_touch=True,is_mobile=True)
            pg=await ctx.new_page();await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-17T08:00:00-05:00'))
            await pg.add_init_script(INIT+f"localStorage.setItem('epicMode','{mode}')");await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(6000)
            ids0=await pg.evaluate(IDS);cdp=await ctx.new_cdp_session(pg)
            bb=await pg.locator('.tl li button[data-stop="2"]').bounding_box();t4=await pg.locator('.tl li[data-k="4"]').bounding_box()
            x0,y0=bb['x']+bb['width']/2,bb['y']+20;ty=t4['y']+t4['height']*0.75
            tp=lambda x,y:[{'x':x,'y':y,'id':1}]
            await cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':tp(x0,y0)});await pg.wait_for_timeout(700)
            for i in range(1,13): await cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':tp(x0,y0+(ty-y0)*i/12)});await pg.wait_for_timeout(30)
            await cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});await pg.wait_for_timeout(900)
            ids1=await pg.evaluate(IDS)
            check(ids1.index(ids0[2])==4,f'[{mode}] touch: hold and drag in one move ({ids1.index(ids0[2])})')
            check(await pg.evaluate("location.hash")!='#map',f'[{mode}] touch: no map opened')
            await ctx.close()
        await b.close()
asyncio.run(main())
sys.exit(0 if ok else 1)
