# Sergiy 2026-12-20: after Go there, tapping the same place offers "Stop going there", which takes the place back out
# of the day. A ride that was already in the day and was only moved to go next keeps its planned spot.
import asyncio,datetime
from helpers import route2,SEED
from playwright.async_api import async_playwright
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat("2026-12-19T11:00:00-05:00"))
        await pg.add_init_script(SEED);await pg.route('**/*',route2);await pg.goto('http://localhost:8765/index.html#map')
        for i in range(80):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(2500)
        await pg.evaluate("__map.S.wc=true;__map.cam.s=2.2;__map.req()");await pg.wait_for_timeout(300)
        await pg.evaluate("__map.markDone(1)");await pg.wait_for_timeout(800)
        await pg.evaluate("document.getElementById('toast').classList.remove('show')")
        n0=await pg.evaluate("__map.STOPS.length")
        t=await pg.evaluate("__map.TAPS.find(t=>t.k==='Restroom')")
        check(t is not None,'a restroom label is on the map')
        await pg.evaluate("t=>__map.openPlacePop(t)",t);await pg.wait_for_timeout(300)
        check(await pg.is_visible('#popWalk') and not await pg.is_visible('#popStop'),'before: the card offers Go there')
        await pg.click('#popWalk');await pg.wait_for_timeout(1200)
        ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
        check(len(ids)==n0+1 and any(i.startswith('place:') for i in ids),'Go there puts the restroom in the day')
        await pg.evaluate("t=>__map.openPlacePop(t)",t);await pg.wait_for_timeout(300)
        check(await pg.is_visible('#popStop') and 'Stop going there' in await pg.inner_text('#pop'),'tapping it again offers Stop going there')
        await pg.screenshot(path='stopgo.png')
        await pg.click('#popStop');await pg.wait_for_timeout(1200)
        ids2=await pg.evaluate("__map.STOPS.map(s=>s.id)")
        check(len(ids2)==n0 and not any(i.startswith('place:') for i in ids2),'Stop going there takes it out of the day')
        check('Stopped going to' in await pg.inner_text('body'),'and says so')
        await pg.evaluate("t=>__map.openPlacePop(t)",t);await pg.wait_for_timeout(300)
        check(await pg.is_visible('#popWalk'),'the card offers Go there again')
        await pg.evaluate("__map.closeTop();0")
        # a ride already in the day, sent first with Go there: stopping keeps it in the day
        rid=await pg.evaluate("__map.STOPS[4].id");nm=await pg.evaluate("__map.PACK.attractions.find(a=>a.id===__map.STOPS[4].id).name")
        d=await pg.evaluate(f"__map.DEST.find(d=>d.sid==='{rid}')")
        await pg.evaluate("d=>__map.openPlacePop({n:d.n,k:d.k,xy:d.xy})",d);await pg.wait_for_timeout(300)
        if await pg.is_visible('#popWalk'):
            await pg.click('#popWalk');await pg.wait_for_timeout(1200)
        nx=await pg.evaluate("__map.STOPS[__map.S.step].id")
        check(nx==rid,f'Go there routes the map to {nm}')
        await pg.evaluate("d=>__map.openPlacePop({n:d.n,k:d.k,xy:d.xy})",d);await pg.wait_for_timeout(300)
        check(await pg.is_visible('#popStop'),'tapping the ride again offers Stop going there')
        await pg.click('#popStop');await pg.wait_for_timeout(1200)
        ids3=await pg.evaluate("__map.STOPS.map(s=>s.id)")
        check(rid in ids3,'the ride stays in the day')
        check(not errs,f'no page errors {errs[:3]}')
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
