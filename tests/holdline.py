# Morning entry line (Sergiy 2026-12-19, at the park): staff hold everyone on the walk to the Isle of Berk portal before the
# lands open, left lane early entry, right lane regular. The map shows it (park pack `holds`) only around opening time.
import asyncio,datetime,sys
from helpers import route2,SEED
from playwright.async_api import async_playwright
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def at(b,hm):
    ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York');pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat(f'2026-12-19T{hm}:00-05:00'))
    await pg.add_init_script(SEED);await pg.route('**/*',route2);await pg.goto('http://localhost:8765/index.html#map')
    for _ in range(80):
        await pg.wait_for_timeout(500)
        if not await pg.is_visible('#loadmsg'): break
    n=await pg.evaluate("__map.holdsNow().map(h=>h.name+'|'+h.left+'|'+h.right)");reg=await pg.evaluate("__map.HOURS.regOpen");await ctx.close();return n,reg,errs
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        n1,reg,e1=await at(b,'09:30');n2,_,e2=await at(b,'11:30');print(n1,n2,'regular open',reg)
        check(n1==['Entry line|Early entry|Regular'],'shown in the morning before the lands open, with both lanes')
        check(n2==[],'gone later in the day')
        check(not e1 and not e2,'no page errors')
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
asyncio.run(main())
