"""Find me (Sergiy 2026-12-19): one tap takes the map to you once, then it follows you as you walk. Moving the map yourself
stops following right there: a new GPS fix no longer pulls the map back to you, until you tap Find me again."""
import asyncio, sys
from helpers import route2,SEED
from playwright.async_api import async_playwright
LAT, LON = 28.438753857145443, -81.44515765966317   # inside the park, near security
CAM = "(()=>{const c=__map.cam;return [c.x,c.y].map(v=>Math.round(v*10)/10)})()"
OFF = "__map.meOff()"
GPS = "(()=>{const g=__map.S.gps;return g?[g.x,g.y].map(v=>Math.round(v*10)/10):null})()"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 412, 'height': 915}, has_touch=True, is_mobile=True,
                                  permissions=['geolocation'], geolocation={'latitude': LAT, 'longitude': LON, 'accuracy': 6})
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script(SEED);await pg.route('**/*', route2); await pg.goto('http://localhost:8765/index.html#map')
        for _ in range(80):
            await pg.wait_for_timeout(500)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(1500)
        lab = lambda: pg.get_attribute('#loc', 'aria-label')
        l0 = await lab()
        await pg.click('#loc'); await pg.wait_for_timeout(1800)               # one tap: the map goes to you and follows
        l1 = await lab(); c1 = await pg.evaluate(CAM); g1 = await pg.evaluate(GPS); o1 = await pg.evaluate(OFF)
        await ctx.set_geolocation({'latitude': LAT - 0.0003, 'longitude': LON, 'accuracy': 6}); await pg.wait_for_timeout(1800)
        c2 = await pg.evaluate(CAM); g2 = await pg.evaluate(GPS); o2 = await pg.evaluate(OFF)   # you walk: it follows
        # drag the map away (one finger, like exploring another land)
        await pg.mouse.move(200, 450); await pg.mouse.down(); 
        for k in range(1, 9): await pg.mouse.move(200 + k * 15, 450 + k * 20); await pg.wait_for_timeout(16)
        await pg.mouse.up(); await pg.wait_for_timeout(500)
        l3 = await lab(); c3 = await pg.evaluate(CAM); o3 = await pg.evaluate(OFF)
        await ctx.set_geolocation({'latitude': LAT - 0.0005, 'longitude': LON, 'accuracy': 6}); await pg.wait_for_timeout(1800)
        c4 = await pg.evaluate(CAM)                                              # a new fix must not pull the map back
        await pg.click('#loc'); await pg.wait_for_timeout(1800)                  # Find me again: back to you, following
        l5 = await lab(); c5 = await pg.evaluate(CAM); g5 = await pg.evaluate(GPS); o5 = await pg.evaluate(OFF)
        print({'offsets px': [o1, o2, o3, o5], 'labels': [l0, l1, l3, l5], 'c1': c1, 'g1': g1, 'c2': c2, 'g2': g2, 'c3': c3, 'c4': c4, 'c5': c5, 'g5': g5, 'errors': errs[:3]})
        near = lambda o: o is not None and o <= 3
        ok = (l1 == 'Following you' and near(o1) and near(o2) and g2 != g1
              and l3 == 'Find me' and not near(o3) and c4 == c3 and l5 == 'Following you' and near(o5) and not errs)
        await b.close()
    print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
asyncio.run(main())
