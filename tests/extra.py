# Early entry in My day: the chip appears for a date with early entry, moves the plan start an hour earlier,
# and rides outside the early-entry lands wait for regular opening. Top menu panels close each other.
# Run from tests/ with the site served at :8765.
import asyncio,datetime,sys
from helpers import mday,route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    if 'themeparks.wiki' in rt.request.url or 'weather.gov' in rt.request.url: return await rt.abort()
    return await route(rt)
def mins(t):
    h,m=t.split(' ')[0].split(':');return int(h)%12*60+int(m)+(720 if t.endswith('PM') else 0)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,has_touch=True,is_mobile=True,timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-10T10:00:00-05:00'))
        await pg.add_init_script(SEED+";localStorage.setItem('epicMode','standby');localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'2026-12-19',askedOn:'2026-12-10'}))")
        await pg.route('**/*',r);await pg.goto(URL)
        for i in range(60):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(1500)
        # top menu: one panel at a time
        await pg.click('#lyFind');await pg.wait_for_timeout(200);await pg.click('#lyLayers');await pg.wait_for_timeout(200)
        check(await pg.is_visible('#layersP') and not await pg.is_visible('#find'),'opening layers closes search')
        await pg.click('#lyFind');await pg.wait_for_timeout(200)
        check(await pg.is_visible('#find') and not await pg.is_visible('#layersP'),'opening search closes layers')
        await pg.click('#lyFind');await pg.wait_for_timeout(200)
        t0=await pg.evaluate("__map.STEPS.map(s=>s.time)")
        await pg.click('#lySetup');await pg.wait_for_timeout(400);await mday(pg,'arrive')
        check(await pg.locator('[data-extra="early"]').count()==0 and 'Early entry from 9:00 AM is for Universal hotel guests' in await pg.inner_text('#setupBody'),'staying somewhere else: no early entry, a note says who gets it')
        check(await pg.locator('[name="stay"]').count()==5,'five places to stay')
        await pg.click('[name="stay"][value="universal"]',force=True);await pg.wait_for_timeout(200)
        check(await pg.locator('[data-extra="early"]').count()==1 and await pg.locator('[data-extra="late"]').count()==0,'a Universal hotel gets early entry; no late hours without a scheduled event')
        txt=await pg.inner_text('#setupBody');check('Universal hotel guests' in txt and 'Dark Universe from 10:00 AM' in txt,'it says who can use it and what opens later')
        check(await pg.get_attribute('[data-extra="early"]','aria-pressed')=='true' and 'Before opening · 8:00 AM' in txt,'picking the hotel turns it on and moves the arrival an hour earlier')
        check(await pg.is_checked('[name="arr"][value="shuttle"]'),'and suggests the hotel shuttle')
        await pg.click('[name="stay"][value="helios"]',force=True);await pg.wait_for_timeout(200)
        check(await pg.is_checked('[name="arr"][value="helios"]'),'Helios Grand: its own entrance')
        await pg.click('[name="stay"][value="elsewhere"]',force=True);await pg.wait_for_timeout(200)
        check(await pg.locator('[data-extra="early"]').count()==0 and not await pg.is_checked('[name="arr"][value="helios"]'),'leaving the hotel drops early entry and its entrance')
        await pg.click('[name="arr"][value="helios"]',force=True);await pg.wait_for_timeout(200)
        check(await pg.is_checked('[name="stay"][value="helios"]') and await pg.get_attribute('[data-extra="early"]','aria-pressed')=='true','choosing the hotel entrance means a Helios Grand guest with early entry')
        await pg.click('[name="stay"][value="universal"]',force=True);await pg.wait_for_timeout(200)
        await pg.click('[name="arr"][value="drive"]',force=True);await pg.wait_for_timeout(200)
        await pg.screenshot(path='extra_setup.png')
        await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(1500)
        steps=await pg.evaluate("__map.STEPS.map((s,k)=>({id:__map.STOPS[k].id,time:s.time}))")
        print('  before:',t0[:4],' after:',[s['time']+' '+s['id'] for s in steps[:6]])
        check(mins(steps[1]['time'])<600,'the first ride is before regular opening')
        dark=[s for s in steps if s['id'] in ('monsters','werewolf')]
        check(all(mins(s['time'])>=600 for s in dark),f'Dark Universe waits for regular opening {dark}')
        check(await pg.evaluate("__map.SETUP.extra.early")==True,'the choice is saved')
        check(await pg.evaluate("__map.SETUP.stay")=='universal','where you stay is saved')
        # 2D: the route arrows move
        await pg.evaluate("__map.cam.t=0;__map.req();0");await pg.mouse.click(200,400);await pg.wait_for_timeout(300)
        f1=await pg.evaluate("document.getElementById('map').toDataURL().length+':'+document.getElementById('map').toDataURL().slice(-200)")
        await pg.wait_for_timeout(700)
        f2=await pg.evaluate("document.getElementById('map').toDataURL().length+':'+document.getElementById('map').toDataURL().slice(-200)")
        check(f1!=f2,'in 2D the arrows on the red route move')
        # walk time from where you are
        await ctx.grant_permissions(['geolocation']);await ctx.set_geolocation({'latitude':28.438753857145443,'longitude':-81.44515765966317,'accuracy':6})
        await pg.click('#loc');await pg.wait_for_timeout(1500);await pg.evaluate("__map.pick(2);0");await pg.wait_for_timeout(400)
        gw=await pg.inner_text('#now');print('  bar:',gw.replace('\n',' '))
        check('from you' in gw,'the next stop shows the walk from your position')
        await pg.click('#lyFind');await pg.wait_for_timeout(500)
        check('your location' in await pg.inner_text('#ffrom'),'search times are from your position')
        check(errs==[],f'no page errors {errs[:3]}')
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
asyncio.run(main())
