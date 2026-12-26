# Adding a visit is a guided flow (Sergiy 2026-12-17): after the park, one full-screen step per category (Rides and shows,
# Meal, Extra stops, Getting there, Lines, Alerts in the app), Next to confirm each, Skip on Meal. Home never
# flashes in between, the last step plans the day, and you land on Home whether or not stops had to be skipped.
import asyncio,datetime,sys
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
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for w,h,scheme in ((412,915,'dark'),(375,812,'light')):
            ctx=await b.new_context(viewport={'width':w,'height':h},device_scale_factor=1,timezone_id='America/New_York',color_scheme=scheme)
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            # late on the visit day, as in Sergiy's screenshots
            await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-17T17:38:00-05:00'))
            await pg.add_init_script("localStorage.setItem('epicMode','express')")
            await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(6000)
            await pg.click('#hAddV');await pg.wait_for_timeout(500);await pg.click('[data-d="2026-12-17"]');await pg.wait_for_timeout(400)
            # watch for Home showing its timeline between the park pick and the first step
            await pg.evaluate("""window.__flash=0;const t0=performance.now();(function f(){const s=document.getElementById('setup'),pg=document.getElementById('hPage');
              if(!s.hidden||!pg.hidden){}else window.__flash++;if(performance.now()-t0<1500)requestAnimationFrame(f)})();0""")
            await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(1600)
            check(await pg.evaluate("window.__flash")==0,f'{w}: Home does not flash before the plan steps')
            check(await pg.evaluate("document.getElementById('setup').classList.contains('wiz')") and await pg.inner_text('#setupH')=='Rides and shows','the first step is Rides and shows')
            box=await pg.evaluate("(()=>{const r=document.querySelector('#setup .sbox').getBoundingClientRect();return [r.top,r.height]})()")
            check(box[0]<=1 and box[1]>=h-1,f'the steps are full screen ({box})')
            steps=await pg.evaluate("document.querySelectorAll('#setupSteps i').length")
            check(steps==5,f'5 steps on the web (Alerts only in the app): {steps}')
            check(await pg.inner_text('#setupGo')=='Next' and not await pg.is_visible('#setupSkip'),'rides: Next, no Skip')
            await pg.click('label.sit:has([data-id="carousel"])');await pg.wait_for_timeout(200)
            check(await pg.locator('.seg').count()==0 and 'Plan my day' not in await pg.inner_text('#setup'),'no hub, no extra Plan my day button')
            await pg.click('#setupGo');await pg.wait_for_timeout(300)
            check(await pg.inner_text('#setupH')=='Meal' and await pg.is_visible('#setupSkip'),'meal: has Skip')
            meal=await pg.evaluate("[...document.querySelectorAll('[name=fplace]')].map(x=>x.closest('label').querySelector('b').textContent)")
            await pg.click('[data-addstop="food"]');await pg.wait_for_timeout(300)
            sn=await pg.evaluate("[...document.querySelectorAll('.sres b')].map(x=>x.textContent)")
            check(len(sn)>3 and not (set(meal)&set(sn)),f'snacks and the meal list share no place ({set(meal)&set(sn)})')
            check(not await pg.is_visible('#setupGo'),'the add list has no Next')
            await pg.click('#setupBack');await pg.wait_for_timeout(300)
            check(await pg.inner_text('#setupH')=='Meal','back from the snack list is Meal')
            await pg.click('#setupBack');await pg.wait_for_timeout(300)
            check(await pg.inner_text('#setupH')=='Rides and shows','Back goes to the previous step')
            await pg.click('#setupGo');await pg.wait_for_timeout(300)
            # Skip only where it does something Next doesn't (Sergiy 2026-12-22: "skip and next buttons do the same thing here")
            await pg.click('.swrow:has([data-id="lunch"])');await pg.wait_for_timeout(200)
            check(not await pg.is_visible('#setupSkip'),'meal: switched off, there is nothing left to skip')
            await pg.click('.swrow:has([data-id="lunch"])');await pg.wait_for_timeout(200)
            await pg.click('#setupSkip');await pg.wait_for_timeout(300)
            check(await pg.inner_text('#setupH')=='Extra stops','Skip moves on')
            check(await pg.inner_text('#setupGo')=='Next' and not await pg.is_visible('#setupSkip'),'extra stops: Next only, no Skip')
            # add Starbucks from Extra stops (Sergiy 2026-12-18): pick where it goes, then you're back on Extra stops with it listed
            await pg.click('[data-addstop="place"]');await pg.wait_for_timeout(300)
            await pg.fill('#sq','Starbucks');await pg.wait_for_timeout(300)
            await pg.locator('.sres').first.click();await pg.wait_for_timeout(300)
            check(await pg.inner_text('#setupH')=='Where in your day?','picking a place asks where it goes')
            wl=await pg.evaluate("[...document.querySelectorAll('.wopt b')].map(x=>x.textContent)")
            check(not any('Carousel' in x for x in wl),f'the list has only the stops picked in the steps (Carousel was unpicked): {wl[:4]}')
            check(len(wl)>2 and wl[2].startswith('After 1. '),f'numbered from 1 ({wl[2] if len(wl)>2 else wl})')
            ANCH=await pg.locator('.wopt').nth(2).get_attribute('data-after')
            await pg.locator('.wopt').nth(2).click();await pg.wait_for_timeout(400)
            check(await pg.inner_text('#setupH')=='Extra stops','after choosing, it comes back to Extra stops, not Meal')
            own=await pg.evaluate("[...document.querySelectorAll('#setupBody .own b')].map(x=>x.textContent)")
            check(any('Starbucks' in x for x in own) and await pg.locator('[data-addstop="place"]').count()==1 and await pg.inner_text('#setupGo')=='Next',f'Starbucks is listed there, with Add a stop and Next ({own})')
            await pg.click('#setupGo');await pg.wait_for_timeout(300)
            check(await pg.inner_text('#setupH')=='Getting there' and not await pg.is_visible('#setupSkip'),'Getting there has no Skip')
            arr=await pg.inner_text('[data-arr-at="open"]');check(arr.startswith('Now'),f'late today the arrival choice says Now ({arr})')
            await pg.click('#setupGo');await pg.wait_for_timeout(300)
            check(await pg.inner_text('#setupH')=='Lines' and await pg.inner_text('#setupGo')=='Plan my day','the last step is Lines with Plan my day')
            await pg.screenshot(path=f'guided_lines_{w}.png')
            await pg.click('#setupGo');await pg.wait_for_timeout(1200)
            rides=await pg.evaluate("__map.SETUP.rides")
            check('lunch' not in rides,'skipping Meal leaves the meal out')
            ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
            sb=[i for i,x in enumerate(ids) if 'starbucks' in x]
            check(sb and ids[sb[0]-1]==ANCH and [x for x in ids if not x.startswith('place:')][1]==ANCH,f'Starbucks comes right after the ride picked, and that ride stays first ({ids[:4]})')
            check(await pg.is_visible('#home') and await pg.evaluate("location.hash")!='#map','planning lands on Home')
            if await pg.evaluate("__map.fitOpen"):
                check(await pg.evaluate("document.getElementById('fit').classList.contains('over')"),'Not everything fits opens over Home')
                await pg.screenshot(path=f'guided_fit_{w}.png')
                await pg.click('#fitGo');await pg.wait_for_timeout(1000)
                check(await pg.is_visible('#home') and await pg.evaluate("location.hash")!='#map','after skipping you stay on Home')
                check('Skipped' in await pg.inner_text('#hToastT'),'with an Undo note on Home')
            else: check(True,'everything fits')
            # on a planned day Add a visit is up beside the month; the note stays at the bottom, clear of it
            t=await pg.evaluate("(()=>{const a=document.getElementById('hToast').getBoundingClientRect(),b=document.getElementById('hAddV').getBoundingClientRect();return [b.bottom,a.top||innerHeight,a.bottom,innerHeight]})()")
            check(t[0]<t[1] and t[2]<=t[3],f'the note does not cover Add a visit {t}')
            await pg.screenshot(path=f'guided_home_{w}.png')
            # the arrival card no longer says "doors open" once the park is open
            await pg.click('#hVis .tlh [data-open]');await pg.wait_for_timeout(1500);await pg.evaluate("__map.pick(0)");await pg.wait_for_timeout(500)
            card=await pg.evaluate("document.getElementById('infoBody').textContent")
            check('doors open' not in card and 'open until' in card,f'late arrival card: {card[:80]!r}')
            # removing the visit: the note sits above Add a visit too
            await pg.go_back();await pg.wait_for_timeout(600)
            await pg.click('#hVis [data-edit]');await pg.wait_for_timeout(600);await pg.click('[data-del]');await pg.wait_for_timeout(900)
            t=await pg.evaluate("(()=>{const a=document.getElementById('hToast').getBoundingClientRect(),b=document.getElementById('hAddV').getBoundingClientRect();return [a.bottom,b.top]})()")
            check('Removed' in await pg.inner_text('#hToastT') and t[0]<=t[1]+1,f'Removed note does not cover Add a visit {t}')
            await pg.screenshot(path=f'guided_removed_{w}.png')
            # going back on the first step closes the steps; the visit is not saved until its steps are finished
            # (Sergiy 2026-12-20: Back half way had saved a visit with every ride), so the park step opens again
            await pg.click('#hAddV');await pg.wait_for_timeout(500)
            if not await pg.is_visible('[data-pick="epic-universe"]'): await pg.click('[data-d="2026-12-18"]');await pg.wait_for_timeout(400)
            await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(900)
            await pg.click('#setupBack');await pg.wait_for_timeout(800)
            check(not await pg.evaluate("__map.setupOpen") and await pg.is_visible('#home') and await pg.locator('#hVis [data-edit]').count()==0,'Back on the first step returns to Home without saving the visit')
            check(await pg.is_visible('[data-pick="epic-universe"]'),'and the park step is open again')
            check(not errs,f'no page errors {errs[:2]}')
            await ctx.close()
        await b.close()
asyncio.run(main())
sys.exit(0 if ok else 1)
