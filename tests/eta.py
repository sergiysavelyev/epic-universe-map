"""Route arrows move in the flat 2D view too, and walk times start from where you are:
- 2D: the white chevrons along the red route animate (overlay canvas changes between frames).
- Next stop: with a GPS fix in the park the bar shows "~N min from you" (walkway route from you), and the
  stop's panel says the same in full.
- Find: a place found before there was a fix re-routes from you once a fix arrives ("... m from you").
- Find list times use walkway distance from you, not a straight-line guess."""
import asyncio, sys
from helpers import route2, SEED
from playwright.async_api import async_playwright
LAT, LON = 28.438753857145443, -81.44515765966317   # inside the park, near security

SNAP = "(()=>{const c=document.getElementById('map');const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let h=0;for(let i=0;i<d.length;i+=16)h=(h*31+d[i]+d[i+3])|0;return h})()"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 412, 'height': 915}, has_touch=True, is_mobile=True,
                                  permissions=['geolocation'], geolocation={'latitude': LAT, 'longitude': LON, 'accuracy': 6})
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script(SEED); await pg.route('**/*', route2); await pg.goto('http://localhost:8765/index.html')
        for _ in range(80):
            await pg.wait_for_timeout(500)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(1000)

        # 1) 2D view: arrows move
        await pg.evaluate("__map.pick(2)"); await pg.wait_for_timeout(1200)
        await pg.click('#tilt'); await pg.wait_for_timeout(1200)
        tilt = await pg.evaluate("__map.cam.t")
        await pg.click('#zin'); await pg.wait_for_timeout(150)
        h1 = await pg.evaluate(SNAP); await pg.wait_for_timeout(350); h2 = await pg.evaluate(SNAP)
        moving2d = tilt < 0.05 and h1 != h2

        # 2) Find before any fix: route starts from the previous stop
        await pg.click('#lyFind'); await pg.wait_for_timeout(300)
        await pg.fill('#fq', 'Constellation'); await pg.wait_for_timeout(300)
        await pg.click('#fres button[data-i="0"]'); await pg.wait_for_timeout(500)
        cust0 = await pg.inner_text('#custT')

        # 3) GPS fix: found place re-routes from you
        await pg.click('#loc'); await pg.wait_for_timeout(2500)
        cust1 = await pg.inner_text('#custT')
        path0 = await pg.evaluate("__map.S.custom.path[0].map(Math.round)")
        gps = await pg.evaluate("[Math.round(__map.S.gps.x),Math.round(__map.S.gps.y)]")
        await pg.click('#custX'); await pg.wait_for_timeout(300)

        # 4) next stop: time from you
        await pg.evaluate("__map.pick(5)"); await pg.wait_for_timeout(800)
        bar = await pg.inner_text('#now .l2')
        await pg.click('#now'); await pg.wait_for_timeout(300)
        panel = await pg.inner_text('#infoBody .gdi')
        await pg.click('#infoX')

        # 5) Find list: walkway minutes from you
        await pg.click('#lyFind'); await pg.wait_for_timeout(300)
        await pg.fill('#fq', 'Stardust'); await pg.wait_for_timeout(300)
        frm = await pg.inner_text('#ffrom'); rt = await pg.inner_text('#fres button[data-i="0"] .rt')
        print({'tilt': tilt, 'moving2d': moving2d, 'cust0': cust0, 'cust1': cust1, 'path0': path0, 'gps': gps,
               'bar': bar, 'panel': panel, 'from': frm, 'rt': rt, 'errors': errs[:3]})
        ok = (moving2d and 'from you' not in cust0 and 'from you' in cust1 and path0 == gps
              and 'from you' in bar and 'From where you are now' in panel
              and frm.startswith('Walking from your location') and rt.startswith('~') and not errs)
        await b.close()
    print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
asyncio.run(main())
