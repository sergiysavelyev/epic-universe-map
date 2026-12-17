import asyncio
from helpers import route2,SEED
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        pg=await b.new_page(viewport={'width':412,'height':915})
        errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('console',lambda m: errs.append(m.text) if m.type=='error' else None)
        await pg.add_init_script(SEED);await pg.route('**/*',route2);await pg.goto('http://localhost:8765/index.html#map');await pg.wait_for_timeout(4000);print(errs[:5]);await b.close()
asyncio.run(main())
