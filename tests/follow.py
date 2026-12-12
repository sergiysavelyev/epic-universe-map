"""Locate me / Follow me / Unfollow: Unfollow puts the map back exactly where it was, and a new GPS fix
does not turn following back on by itself."""
import asyncio, sys
from helpers import route2,SEED
from playwright.async_api import async_playwright
LAT, LON = 28.438753857145443, -81.44515765966317   # inside the park, near security
CAM = "(()=>{const c=__map.cam;return [c.x,c.y,c.s,c.a,c.t].map(v=>Math.round(v*100)/100)})()"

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
        start = await pg.evaluate(CAM)
        await pg.click('#loc'); await pg.wait_for_timeout(1500)               # first fix: follows you
        l1 = await pg.get_attribute('#loc','aria-label'); following = await pg.evaluate(CAM)
        await pg.click('#loc'); await pg.wait_for_timeout(1500)               # Unfollow: back to the start view
        l2 = await pg.get_attribute('#loc','aria-label'); back = await pg.evaluate(CAM)
        await ctx.set_geolocation({'latitude': LAT + 0.0001, 'longitude': LON, 'accuracy': 6}); await pg.wait_for_timeout(1500)
        l3 = await pg.get_attribute('#loc','aria-label'); still = await pg.evaluate(CAM)       # a new fix must not re-follow
        await pg.evaluate("__map.cam.s=Math.min(9,__map.cam.s*1.4);__map.req();0"); await pg.wait_for_timeout(300); zoomed = await pg.evaluate(CAM)
        await pg.click('#loc'); await pg.wait_for_timeout(1200); l4 = await pg.get_attribute('#loc','aria-label')
        await pg.click('#loc'); await pg.wait_for_timeout(1500); back2 = await pg.evaluate(CAM)
        print({'start': start, 'following': following, 'back': back, 'labels': [l1, l2, l3, l4], 'still': still, 'zoomed': zoomed, 'back2': back2, 'errors': errs[:3]})
        ok = (l1 == 'Unfollow' and l2 == 'Follow me' and l3 == 'Follow me' and l4 == 'Unfollow' and following != start
              and back == start and still == start and back2 == zoomed and not errs)
        await b.close()
    print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
asyncio.run(main())
