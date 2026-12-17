# Tap a labelled place (food, WC) on the map: Go there adds it right after the last finished stop and routes to it.
import asyncio,datetime
from helpers import route2,SEED
from playwright.async_api import async_playwright
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def run(p,mode):
    b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York')
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat("2026-12-19T11:00:00-05:00"))
    await pg.add_init_script(SEED);await pg.add_init_script(f"localStorage.setItem('epicMode','{mode}')")
    await pg.route('**/*',route2);await pg.goto('http://localhost:8765/index.html#map')
    for i in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    await pg.wait_for_timeout(2500)
    # food and WC labels on, zoomed in a little; finish the first two stops
    await pg.evaluate("__map.S.food=true;__map.S.wc=true;__map.cam.s=2.2;__map.req()");await pg.wait_for_timeout(300)
    await pg.evaluate("__map.markDone(1)");await pg.wait_for_timeout(600);await pg.evaluate("__map.markDone(2)");await pg.wait_for_timeout(800)
    await pg.evaluate("document.getElementById('toast').classList.remove('show')")
    last=await pg.evaluate("__map.STOPS[2].id")
    for kind in ['WC','food']:
        await pg.evaluate("__map.req()");await pg.wait_for_timeout(400)
        t=await pg.evaluate(f"(()=>{{const L=__map.TAPS.filter(t=>{'t.k===\"Restroom\"' if kind=='WC' else 't.k===\"Food\"||(!t.k)'});const W=innerWidth,H=innerHeight;return L.find(t=>t.b[0]>20&&t.b[2]<W-80&&t.b[1]>80&&t.b[3]<H-260)||null}})()")
        if not t:
            await pg.evaluate("const s=__map.STOPS[3].xy;__map.cam.x=s[0];__map.cam.y=s[1];__map.req();0");await pg.wait_for_timeout(500)
            t=await pg.evaluate(f"(()=>{{const L=__map.TAPS.filter(t=>{'t.k===\"Restroom\"' if kind=='WC' else 't.k===\"Food\"||(!t.k)'});const W=innerWidth,H=innerHeight;return L.find(t=>t.b[0]>20&&t.b[2]<W-80&&t.b[1]>80&&t.b[3]<H-260)||null}})()")
        check(t is not None,f'[{mode}] a {kind} label is on screen')
        if not t: continue
        # a label can sit under a stop pin (which opens the stop instead), so try the next one on screen
        cands=await pg.evaluate(f"(()=>{{const L=__map.TAPS.filter(t=>{'t.k===\"Restroom\"' if kind=='WC' else 't.k===\"Food\"||(!t.k)'});const W=innerWidth,H=innerHeight;return L.filter(t=>t.b[0]>20&&t.b[2]<W-80&&t.b[1]>80&&t.b[3]<H-260).slice(0,4)}})()") or [t]
        pop=''
        for t in cands:
            x=(t['b'][0]+t['b'][2])/2;y=(t['b'][1]+t['b'][3])/2
            await pg.mouse.click(x,y);await pg.wait_for_timeout(500)
            pop=await pg.inner_text('#pop') if await pg.is_visible('#pop') else ''
            if 'Go there' in pop: break
            await pg.evaluate("__map.closeTop();__map.closeTop();0");await pg.wait_for_timeout(300)
        print('  card:',pop.replace('\n',' | ')[:200])
        check('Go there' in pop,f'[{mode}] tapping {kind} opens a card with Go there')
        n0=await pg.evaluate("__map.STOPS.length")
        await pg.click('#popWalk');await pg.wait_for_timeout(1200)
        ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
        k=ids.index(last)
        meal=await pg.evaluate("__map.SETUP.food.place")
        if kind=='food' and meal:
            # a restaurant becomes the day's meal (My day > Meal), not an extra stop; the map routes to the meal
            j=ids.index('lunch');check(len(ids)==n0 and not any(i.startswith('place:') and meal in i for i in ids),f'[{mode}] the restaurant became the meal ({meal}), not an extra stop')
            check(mode!='standby' or j in (k+1,k+2),f'[{mode}] smart standby makes the meal next, after a stop pinned there ({ids[k+1:k+3]})')
            check(await pg.evaluate('__map.S.step')==j,f'[{mode}] the map now routes to it')
        else:
            check(len(ids)==n0+1 and ids[k+1].startswith('place:'),f'[{mode}] {kind} goes right after the last finished stop ({ids[k+1]})')
            check(await pg.evaluate('__map.S.step')==k+1,f'[{mode}] the map now routes to it')
    check(not errs,f'[{mode}] no page errors {errs[:3]}')
    await b.close()
async def main():
    async with async_playwright() as p:
        for m in ['standby','express']: await run(p,m)
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
