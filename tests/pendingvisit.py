# A new visit is kept only after its planning steps are done (Sergiy 2026-12-20: Back in the middle of the ride step
# kept the visit with every ride). Back out of the steps -> no visit, the park step for that day comes back; finish -> kept;
# app closed during the steps -> gone at the next start. Run from tests/ with the site served at :8765.
import asyncio,datetime
from helpers import route,SEED,GO
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
VIS="JSON.parse(localStorage.getItem('parkVisits')||'{\"visits\":[]}').visits.map(v=>v.date)"
async def start(pg):
    await pg.click('#hAddV');await pg.wait_for_timeout(700)
    await pg.click('#hPage [data-d="2026-12-23"]');await pg.wait_for_timeout(300)
    await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(1200)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-09T10:00:00-05:00'))
        await pg.add_init_script(SEED);await pg.route('**/*',route);await pg.goto(URL);await pg.wait_for_timeout(2500)
        await start(pg)
        check(await pg.is_visible('#setup') and await pg.evaluate("document.getElementById('setup').classList.contains('wiz')"),'picking the park opens the planning steps')
        await pg.click('#setupBack');await pg.wait_for_timeout(800)
        check('2026-12-23' not in await pg.evaluate(VIS) and await pg.locator('#hVis [data-open="2026-12-23/epic-universe"]').count()==0,'Back on the first step: the visit is not saved')
        check(await pg.is_visible('#hPage') and await pg.locator('#hPage [data-pick="epic-universe"]').count()==1 and 'December 23' in await pg.inner_text('#hPageB'),'and the park step for that day comes back')
        check(await pg.evaluate("localStorage.getItem('parkSetup:epic-universe:2026-12-23')") is None,'no half-made picks are left for that day')
        await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(1200)
        await pg.evaluate(GO);await pg.wait_for_timeout(1000)
        check('2026-12-23' in await pg.evaluate(VIS) and await pg.locator('#hVis .tlh [data-open="2026-12-23/epic-universe"]').count()==1,'finishing the steps keeps the visit')
        # closed during the steps
        await pg.click('#hAddV');await pg.wait_for_timeout(700)
        await pg.click('#hPage [data-d="2026-12-27"]');await pg.wait_for_timeout(300)
        await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(1200)
        await pg.reload();await pg.wait_for_timeout(2500)
        v=await pg.evaluate(VIS)
        check('2026-12-27' not in v and '2026-12-23' in v,f'app closed during the steps: that visit is gone, the finished one stays ({v})')
        check(not errs,f'no page errors {errs}')
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
