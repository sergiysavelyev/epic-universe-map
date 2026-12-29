# Late arrival and fitting the day (Sergiy 2026-12-17): arriving after opening, nothing is planned in the past; the stops that
# don't fit before close are listed after a "won't fit" row on Home and in a sheet with a switch per stop; skipping re-plans.
import asyncio,json,datetime,sys
from helpers import route
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html';ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    u=rt.request.url
    if 'api.weather.gov' in u or 'themeparks.wiki' in u: return await rt.abort()
    return await route(rt)
def location_ok(h): return h!='#map'
def mn(t):
    h,m=t.split(' ')[0].split(':');return int(h)%12*60+int(m)+(720 if t.endswith('PM') else 0)
INIT=("localStorage.setItem('parkSetup:epic-universe',JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null}));"
      "localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'2026-12-17',askedOn:'2026-12-17'}));"
      "localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'2026-12-17',park:'epic-universe'}]}));localStorage.setItem('parkVisitsSeeded','1');")
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for mode in ('express','standby'):
            ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,timezone_id='America/New_York')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-17T15:16:00-05:00'))
            await pg.add_init_script(INIT+f"localStorage.setItem('epicMode','{mode}')")
            await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(6000)
            st=await pg.evaluate("__map.STEPS.map(s=>({t:s.time,n:s.short,nf:!!s.nofit}))")
            check(st[0]['t']=='3:16 PM',f'[{mode}] late arrival: Security is now, not before opening ({st[0]["t"]})')
            times=[mn(x['t']) for x in st[1:] if not x['nf'] and ':' in x['t']]
            check(times and min(times)>=15*60+16,f'[{mode}] no stop is planned before now')
            check(all(a<=b for a,b in zip(times,times[1:])),f'[{mode}] times stay in order')
            nf=[x['n'] for x in st if x['nf']]
            check(len(nf)>=1,f'[{mode}] some stops don\'t fit before the 10 PM close: {nf}')
            fin=await pg.evaluate("__map.PLANINFO.finish")
            check(fin is not None and fin<=22*60,f'[{mode}] the stops that fit end by close')
            row=pg.locator('.nfh button')
            check(await row.count()==1 and "won't fit" in await row.inner_text(),f'[{mode}] Home shows a won\'t fit row')
            await row.scroll_into_view_if_needed();await row.click();await pg.wait_for_timeout(2500)
            check(await pg.evaluate("__map.fitOpen"),f'[{mode}] Choose opens the fit sheet')
            offs=await pg.locator('#fit input[data-fk]:not(:checked)').count()
            check(offs==len(nf) and 'Skip' in await pg.inner_text('#fitGo'),f'[{mode}] stops that don\'t fit start switched off ({offs})')
            check('before close' in await pg.inner_text('#fit .fend'),f'[{mode}] the sheet says the day ends before close')
            await pg.locator('#fit input[data-fk]:not(:checked)').first.click();await pg.wait_for_timeout(300)
            e2=await pg.inner_text('#fit .fend')
            await pg.locator('#fit input[data-fk]:checked').first.click();await pg.wait_for_timeout(300)
            check('Skip' in await pg.inner_text('#fitGo'),f'[{mode}] picking and unpicking updates the sheet ({e2})')
            # a small green check or red cross says if the picked stops fit, and stays in view while the list scrolls (Sergiy 2026-12-28)
            MARK="(()=>{const e=document.querySelector('#fit .fend'),c=getComputedStyle(e.querySelector('svg')).color.match(/[\\d.]+/g).map(Number),b=document.querySelector('#fit .rbox'),r=e.getBoundingClientRect(),q=b.getBoundingClientRect();return [e.classList.contains('over')?'over':'fits',c[0]>c[1]?'red':'green',Math.round(e.querySelector('svg').getBoundingClientRect().width),r.top>=q.top&&r.bottom<=q.bottom&&b.scrollTop].join()})()"
            seen=set();on=pg.locator('#fit input[data-fk]:not(:checked)')
            while await on.count(): await on.first.click();await pg.wait_for_timeout(100)
            await pg.evaluate("document.querySelector('#fit .rbox').scrollTop=250");await pg.wait_for_timeout(100);m=await pg.evaluate(MARK);check(m.startswith('over,red,20,') and int(m.split(',')[3])>50 if m.split(',')[3].isdigit() else False,f'[{mode}] too much picked: a small red cross that stays in view ({m})')
            await pg.screenshot(path=f'fit_{mode}_red.png');off=pg.locator('#fit input[data-fk]:checked')
            while await off.count()>1 and (await pg.evaluate(MARK)).startswith('over'): await off.last.click();await pg.wait_for_timeout(100)
            m=await pg.evaluate(MARK);check(m.startswith('fits,green,20,') and not m.endswith('false'),f'[{mode}] enough switched off: a green check ({m})');await pg.screenshot(path=f'fit_{mode}_green.png')
            n0=await pg.evaluate("__map.STOPS.length")
            await pg.click('#fitGo');await pg.wait_for_timeout(800)
            check(not await pg.evaluate("__map.fitOpen") and await pg.evaluate("__map.STOPS.length")<n0,f'[{mode}] Skip removes the switched-off stops from the day')
            # Choose on Home opens the sheet over Home and you stay there, as after planning a new visit (Sergiy 2026-12-17)
            check(await pg.is_visible('#home') and location_ok(await pg.evaluate("location.hash")),f'[{mode}] still on Home after skipping')
            check('Skipped' in await pg.inner_text('#hToastT') and await pg.inner_text('#hToastB')=='Undo',f'[{mode}] with Undo')
            await pg.click('#hToastB');await pg.wait_for_timeout(800)
            check(await pg.evaluate("__map.STOPS.length")==n0,f'[{mode}] Undo brings them back')
            # Keep all: switch every stop on, the plan keeps them and doesn't ask again
            await pg.evaluate("__map.openFit(true)");await pg.wait_for_timeout(300)
            for i in range(await pg.locator('#fit input[data-fk]:not(:checked)').count()):
                await pg.locator('#fit input[data-fk]:not(:checked)').first.click();await pg.wait_for_timeout(150)
            check('after close' in await pg.inner_text('#fit .fend') and await pg.inner_text('#fitGo')=='Keep all',f'[{mode}] all on: ends after close, Keep all')
            await pg.click('#fitGo');await pg.wait_for_timeout(800)
            check(await pg.evaluate("__map.PLANINFO.nofit.length")==0,f'[{mode}] kept stops stay in the day')
            check(not await pg.evaluate("__map.fitPrompt()"),f'[{mode}] and it doesn\'t ask again')
            check(not errs,f'[{mode}] no page errors {errs[:2]}')
            await ctx.close()
        # the question comes by itself when the map opens, but never over a card you opened meanwhile (it closed the card, 2026-12-28)
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,timezone_id='America/New_York')
        pg=await ctx.new_page();await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-17T15:16:00-05:00'))
        await pg.add_init_script(INIT+"localStorage.setItem('epicMode','express')");await pg.route('**/*',r)
        for name,opened,opn,cls in (('stop card',"document.getElementById('info').classList.contains('open')","document.getElementById('now').click()","document.getElementById('now').click()"),
                                    ('Find',"document.getElementById('find').style.display==='flex'","document.getElementById('lyFind').click()","document.getElementById('findX').click()")):
            await pg.goto('about:blank');await pg.goto(URL);await pg.wait_for_timeout(6000)
            await pg.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('parkFit:')).forEach(k=>localStorage.removeItem(k))")
            await pg.evaluate("()=>{HOME.toMap();"+opn+"}")   # open it before the question has had time to come
            await pg.wait_for_timeout(6000)
            check(await pg.evaluate(opened) and not await pg.evaluate("__map.fitOpen"),f'{name}: stays open, the question waits')
            await pg.evaluate("()=>{"+cls+"}");await pg.wait_for_timeout(2500)
            check(await pg.evaluate("__map.fitOpen"),f'{name}: the question comes once it is closed')
        await ctx.close()
        # a future day still starts at the planned arrival, before opening
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,timezone_id='America/New_York')
        pg=await ctx.new_page();await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-16T15:16:00-05:00'))
        await pg.add_init_script(INIT+"localStorage.setItem('epicMode','express')");await pg.route('**/*',r);await pg.goto(URL+'#map');await pg.wait_for_timeout(6000)
        t0=await pg.evaluate("__map.STEPS[0].time")
        check(t0!='3:16 PM' and mn(t0)<10*60,f'tomorrow\'s plan starts at the planned arrival ({t0})')
        await b.close()
    sys.exit(0 if ok else 1)
asyncio.run(main())
