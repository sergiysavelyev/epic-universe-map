"""Android Back on the map: closes the open pop-up or sheet first, one per press, and only leaves the map
(to the calendar) when nothing is open; on the calendar it closes My day / the visit page, then exits.
The APK's Back comes from @capacitor/app; here a fake Capacitor App plugin captures the listener."""
import asyncio, sys
from helpers import route2, SEED
from playwright.async_api import async_playwright

FAKE = ("window.Capacitor={isNativePlatform:()=>false,Plugins:{App:{addListener:(e,f)=>{if(e==='backButton')window.__back=f},"
        "exitApp:()=>{window.__exit=(window.__exit||0)+1}}}};")

async def main():
    ok = True
    def check(c, m):
        nonlocal ok
        print(('PASS ' if c else 'FAIL ') + m); ok = ok and bool(c)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 412, 'height': 915}, has_touch=True, is_mobile=True, color_scheme='dark')
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script(SEED); await pg.add_init_script(FAKE)
        await pg.route('**/*', route2); await pg.goto('http://localhost:8765/index.html#map')
        for _ in range(80):
            await pg.wait_for_timeout(500)
            if not await pg.is_visible('#loadmsg'): break
        back = lambda: pg.evaluate("window.__back({canGoBack:true});0")
        async def press(): await back(); await pg.wait_for_timeout(250)
        mapOn = lambda: pg.evaluate("document.getElementById('home').hidden")
        check(await pg.evaluate("typeof window.__back==='function'"), 'the app registers a Back listener')
        check(await mapOn(), 'starts on the map')

        # stop sheet
        await pg.click('#now'); await pg.wait_for_timeout(300)
        check(await pg.evaluate("document.getElementById('info').classList.contains('open')"), 'stop sheet opens')
        await press()
        check(not await pg.evaluate("document.getElementById('info').classList.contains('open')") and await mapOn(), 'Back closes the stop sheet and stays on the map')

        # find
        await pg.click('#lyFind'); await pg.wait_for_timeout(300)
        check(await pg.is_visible('#find'), 'find opens')
        await press()
        check(not await pg.is_visible('#find') and await mapOn(), 'Back closes find and stays on the map')
        check(await pg.get_attribute('#lyFind', 'aria-pressed') == 'false', 'the find chip is no longer pressed')

        # layers
        await pg.click('#lyLayers'); await pg.wait_for_timeout(300)
        check(await pg.is_visible('#layersP'), 'layers panel opens')
        await press()
        check(not await pg.is_visible('#layersP') and await mapOn(), 'Back closes the layers panel and stays on the map')

        # stop pop-up from a pin (opened directly: pin taps need the WebGL raycast)
        await pg.evaluate("document.getElementById('pop').style.display='block';0")
        await press()
        check(not await pg.is_visible('#pop') and await mapOn(), 'Back closes a pin pop-up and stays on the map')

        # two things open: one press each
        await pg.click('#lyLayers'); await pg.wait_for_timeout(200)
        await pg.evaluate("document.getElementById('pop').style.display='block';0")
        await press()
        check(not await pg.is_visible('#pop') and await pg.is_visible('#layersP'), 'with two open, the first press closes only the top one')
        await press()
        check(not await pg.is_visible('#layersP') and await mapOn(), 'the second press closes the other')

        # My day: Back steps back a page, then closes it
        await pg.click('#lySetup'); await pg.wait_for_timeout(400)
        check(await pg.is_visible('#setup'), 'My day opens')
        sub = await pg.evaluate("(()=>{const b=document.querySelector('#setup [data-go]');if(!b)return '';b.click();return b.dataset.go})()")
        await pg.wait_for_timeout(300)
        if sub:
            await press()
            check(await pg.is_visible('#setup') and await pg.evaluate("(document.getElementById('setup').dataset.page||'hub')==='hub'"), 'Back in a My day page returns to the My day hub')
        await press()
        check(not await pg.is_visible('#setup') and await mapOn(), 'Back closes My day and stays on the map')

        # nothing open: Back leaves the map for the calendar, then exits the app
        await press(); await pg.wait_for_timeout(400)
        check(not await mapOn(), 'with nothing open, Back goes to the calendar')
        await press()
        check(await pg.evaluate("window.__exit||0") == 1, 'Back on the calendar exits the app')

        # a pop-up left open behind the calendar does not swallow a press there
        await pg.evaluate("window.__exit=0;0")
        await pg.evaluate("document.getElementById('pop').style.display='block';0")
        await press()
        check(await pg.evaluate("window.__exit||0") == 1, 'on the calendar, a hidden map pop-up does not use up the press')

        check(not errs, 'no page errors ' + ' | '.join(errs[:3]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED'); sys.exit(0 if ok else 1)

asyncio.run(main())
