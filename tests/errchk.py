# The map opens without a single page or console error. Every outside service the app calls is mocked here, so the result
# doesn't depend on the network the test runs in; a call to a service that isn't mocked fails the test by name.
import asyncio,json,sys
from urllib.parse import urlparse
from helpers import route2,SEED,LOC
WX={"properties":{"forecastHourly":"https://api.weather.gov/gridpoints/MLB/1,1/forecast/hourly","periods":[]}}
OTHER=set()
async def r(rt):
    u=urlparse(rt.request.url)
    if u.hostname=='api.weather.gov': return await rt.fulfill(status=200,content_type='application/geo+json',body=json.dumps(WX),headers={'access-control-allow-origin':'*'})
    if u.scheme.startswith('http') and u.hostname not in ('localhost','api.themeparks.wiki') and not any(rt.request.url.endswith(k) for k in LOC): OTHER.add(u.hostname)
    return await route2(rt)
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        pg=await b.new_page(viewport={'width':412,'height':915})
        errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('console',lambda m: errs.append(m.text) if m.type=='error' else None)
        await pg.add_init_script(SEED);await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map');await pg.wait_for_timeout(4000);loaded=not await pg.is_visible('#loadmsg');await b.close()
        ok=loaded and not errs and not OTHER
        print('PASS' if ok else 'FAIL','map loaded' if loaded else 'map did not load','errors',errs[:5],'services not mocked',sorted(OTHER));sys.exit(0 if ok else 1)
asyncio.run(main())
