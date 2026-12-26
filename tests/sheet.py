"""Bottom sheet gestures with real touch input (CDP): tap toggles; swipe up on the stop bar opens,
swipe up again goes full height; swipe down on the sheet goes back and closes. Writes sheet_*.png."""
import asyncio, sys
from helpers import route2,SEED
from playwright.async_api import async_playwright

async def swipe(cdp, x, y0, y1, steps=8):
    await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y0}]})
    for k in range(1, steps + 1):
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x, 'y': y0 + (y1 - y0) * k / steps}]})
        await asyncio.sleep(0.016)
    await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
    await asyncio.sleep(0.4)

async def main():
    ok = True
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        for vp in ({'width': 412, 'height': 915}, {'width': 375, 'height': 667}):
            ctx = await b.new_context(viewport=vp, has_touch=True, is_mobile=True, color_scheme='dark')
            pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.add_init_script(SEED);await pg.route('**/*', route2); await pg.goto('http://localhost:8765/index.html#map')
            for _ in range(80):
                await pg.wait_for_timeout(500)
                if not await pg.is_visible('#loadmsg'): break
            await pg.wait_for_timeout(4000)   # the map's first frames are drawn: a busy page drops the first swipe
            cdp = await ctx.new_cdp_session(pg)
            st = lambda: pg.evaluate("(()=>{const c=document.getElementById('info').classList;return c.contains('full')?'full':c.contains('open')?'open':'closed'})()")
            bar = await pg.evaluate("(()=>{const r=document.getElementById('now').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()")
            seq = []
            await swipe(cdp, bar[0], bar[1], bar[1] - 120); seq.append(await st())           # open
            await pg.screenshot(path=f"sheet_open_{vp['width']}.png")
            await swipe(cdp, bar[0], bar[1], bar[1] - 120); seq.append(await st())           # full
            await pg.screenshot(path=f"sheet_full_{vp['width']}.png")
            top = await pg.evaluate("document.getElementById('info').getBoundingClientRect().top")
            await swipe(cdp, bar[0], top + 30, top + 130); seq.append(await st())             # back to open
            top = await pg.evaluate("document.getElementById('info').getBoundingClientRect().top")
            await swipe(cdp, bar[0], top + 30, top + 160); seq.append(await st())             # closed
            await swipe(cdp, bar[0], bar[1], bar[1] - 120); seq.append(await st())           # open
            await swipe(cdp, bar[0], bar[1], bar[1] + 40); seq.append(await st())            # swipe down on bar closes
            await pg.tap('#now'); await pg.wait_for_timeout(300); seq.append(await st())      # tap still toggles
            await pg.tap('#now'); await pg.wait_for_timeout(300); seq.append(await st())
            want = ['open', 'full', 'open', 'closed', 'open', 'closed', 'open', 'closed']
            print(vp['width'], seq, errs[:3])
            ok = ok and seq == want and not errs
            await ctx.close()
        await b.close()
    print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
asyncio.run(main())
