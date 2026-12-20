# Adding a visit can start from a past visit's picks (Sergiy 2026-12-20): either the order is planned fresh (locks stay behind),
# or the stops keep the exact order they were done in, locked (and each can be unlocked).
# Run from tests/ with the site served at :8765.
import asyncio,datetime,json
from helpers import route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
PAST="localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'2026-12-05',park:'epic-universe'}]}));localStorage.setItem('parkVisitsSeeded','1');localStorage.setItem('parkSetupSplit:epic-universe','1');localStorage.setItem('parkSetup:epic-universe:2026-12-05',JSON.stringify({v:1,rides:['drr','wing','fyre'],arrival:'drive',riderIn:null,locks:{wing:['drr']}}));localStorage.setItem('parkDone:epic-universe:2026-12-05',JSON.stringify({start:Date.parse('2026-12-05T08:50:00-05:00'),fyre:Date.parse('2026-12-05T09:40:00-05:00'),wing:Date.parse('2026-12-05T10:30:00-05:00'),drr:Date.parse('2026-12-05T11:20:00-05:00')}))"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-09T10:00:00-05:00'))
        await pg.add_init_script("if(!sessionStorage.getItem('seeded')){sessionStorage.setItem('seeded','1');"+PAST+"}");await pg.add_init_script(SEED)
        await pg.route('**/*',route);await pg.goto(URL);await pg.wait_for_timeout(2500)
        await pg.click('#hAddV');await pg.wait_for_timeout(700)
        await pg.click('#hPage [data-d="2026-12-23"]');await pg.wait_for_timeout(400)
        n=await pg.locator('#hPage [data-like="2026-12-05"]').count()
        check(n==1 and '3 rides' in await pg.inner_text('#hPage [data-like="2026-12-05"]'),'the park step offers the past visit with its picks')
        await pg.click('#hPage [data-like="2026-12-05"]');await pg.wait_for_timeout(600)
        check(await pg.locator('#hPage [data-likego="plan"]').count()==1 and 'Same order as then' in await pg.inner_text('#hPage') and '3 stops locked' in await pg.inner_text('#hPage'),'it asks: best order for the day, or the same order as then')
        await pg.screenshot(path='pastplan_choice.png')
        await pg.click('#hPage [data-likego="plan"]');await pg.wait_for_timeout(1200)
        v=await pg.evaluate("JSON.parse(localStorage.getItem('parkVisits')).visits.map(x=>x.date)")
        st=json.loads(await pg.evaluate("localStorage.getItem('parkSetup:epic-universe:2026-12-23')") or 'null')
        check('2026-12-23' in v and not await pg.is_visible('#hPage') and not await pg.is_visible('#setup'),'tapping it adds the visit straight away')
        check(st and sorted(st['rides'])==['drr','fyre','wing'] and not st.get('locks'),f'with the same picks and no hand-set order ({st})')
        await pg.click('#hVis .tlh [data-open="2026-12-23/epic-universe"]');await pg.wait_for_timeout(1500)
        ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
        check(await pg.evaluate("__map.VDAY.date")=='2026-12-23' and {'drr','wing','fyre'}<=set(ids) and 'stardust' not in ids,f'the new day plans those rides ({ids})')
        # the same order as then: locked in the order they were finished (fyre, wing, drr), on another day
        await pg.evaluate("HOME.show?HOME.show():0");await pg.goto(URL);await pg.wait_for_timeout(2500)
        await pg.click('#hAddV');await pg.wait_for_timeout(700)
        await pg.click('#hPage [data-d="2026-12-24"]');await pg.wait_for_timeout(400)
        await pg.click('#hPage [data-like="2026-12-05"]');await pg.wait_for_timeout(600)
        await pg.click('#hPage [data-likego="same"]');await pg.wait_for_timeout(1200)
        st=json.loads(await pg.evaluate("localStorage.getItem('parkSetup:epic-universe:2026-12-24')") or 'null')
        check(st and st.get('locks')=={'fyre':[],'wing':['fyre'],'drr':['fyre','wing']},f'"Same order as then" locks the stops in the order they were done ({st and st.get("locks")})')
        await pg.click('#hVis .tlh [data-open="2026-12-24/epic-universe"]');await pg.wait_for_timeout(1500)
        ids=[i for i in await pg.evaluate("__map.STOPS.map(s=>s.id)") if i in ('fyre','wing','drr')]
        check(ids==['fyre','wing','drr'],f'the day keeps that order ({ids})')
        locked=await pg.evaluate("Object.keys(__map.SETUP.locks||{})")
        check(sorted(locked)==['drr','fyre','wing'],'they show as locked stops, which can be unlocked like any lock')
        check(not errs,f'no page errors {errs}')
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
