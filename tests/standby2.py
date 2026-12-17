import asyncio
from helpers import route,SEED
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York')
        pg=await ctx.new_page()
        async def r(rq):
            if 'themeparks' in rq.request.url: return await rq.abort()
            await route(rq)
        await pg.add_init_script(SEED);await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map')
        for i in range(80):
            await pg.wait_for_timeout(500)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(1500);await pg.evaluate("__map.setMode('standby')");await pg.wait_for_timeout(1500)
        await pg.click('#now');await pg.wait_for_timeout(400)
        print('NO-LIVE plan:',await pg.evaluate("__map.planText()"));print('list:',(await pg.evaluate("__map.dayList().map(x=>x.time+' '+x.k+'. '+x.short+(x.live?' '+x.live:'')).join('\\n')")).replace('\n',' | '))
        await b.close()
asyncio.run(main())
