# My day saves as you go: no Update button; Home's timeline follows every change (Sergiy 2026-12-16:
# switching to the hotel and back left "Hotel entrance" as the first stop on Home). Run from tests/ with the site at :8765.
import asyncio,datetime
from helpers import route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html';ok=True
def check(c,m):
    global ok;ok=ok and bool(c);print(('PASS ' if c else 'FAIL ')+m)
FIRST="document.querySelector('#hVis .tl li .tx b').textContent"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch();ctx=await b.new_context(viewport={'width':412,'height':915},has_touch=True,is_mobile=True,timezone_id='America/New_York',reduced_motion='reduce')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-14T10:00:00-05:00'))
        await pg.add_init_script(SEED);await pg.route('**/*',route);await pg.goto(URL);await pg.wait_for_timeout(2500)
        await pg.click('#hAddV');await pg.wait_for_timeout(700);await pg.click('#hPage [data-d="2026-12-19"]');await pg.wait_for_timeout(300)
        await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(1000)
        check(await pg.is_visible('#setupGo'),'the first plan still has its Plan my day button')
        await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(1200)
        check(await pg.evaluate(FIRST)=='Security','Home starts at security')
        for arr,want in (('helios','Hotel entrance'),('drive','Security')):
            await pg.click('#hVis [data-edit="2026-12-19/epic-universe"]');await pg.wait_for_timeout(700)
            await pg.click('.hpage:not([hidden]) >> text=My day');await pg.wait_for_timeout(800)
            check(not await pg.is_visible('#setupGo'),'no Update button in My day')
            await pg.click('[data-go="arrive"]');await pg.wait_for_timeout(400)
            await pg.click(f'label:has([name=arr][value={arr}])');await pg.wait_for_timeout(900)
            check(await pg.evaluate("__map.dayList()[0].short")==want,f'{arr}: the plan changes right away ({want})')
            # leave the sheet (back to the hub, then close), then back to Home
            await pg.evaluate("document.getElementById('setupBack').click()");await pg.wait_for_timeout(300)
            await pg.evaluate("document.getElementById('setupX').click()");await pg.wait_for_timeout(500)
            await pg.click('#hBack');await pg.wait_for_timeout(700)
            check(await pg.evaluate(FIRST)==want,f'{arr}: Home timeline starts at {want}')
        # a change is kept after a reload
        await pg.reload();await pg.wait_for_timeout(2500)
        check(await pg.evaluate(FIRST)=='Security','after a reload Home still starts at security')
        check(not errs,'no page errors '+str(errs[:3]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
