import asyncio,json,math
from playwright.async_api import async_playwright
from helpers import route,route2,SEED
MOCK=open('shot5.py').read().split('MOCK="""')[1].split('"""')[0]
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1);await ctx.add_init_script(MOCK);pg=await ctx.new_page()
        errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.add_init_script(SEED);await pg.route('**/*',route2);await pg.goto('http://localhost:8765/index.html#map');await pg.wait_for_timeout(3500)
        await pg.evaluate("__setNow(9,10)");await pg.click('#done');await pg.wait_for_timeout(200)
        await pg.evaluate("__setNow(10,30)");await pg.click('#done');await pg.wait_for_timeout(300)
        print('done tracking:',(await pg.inner_text('#now')).replace('\n',' '))
        print('toast:',await pg.inner_text('#toast'));await pg.click('#toastU');await pg.wait_for_timeout(300)
        print('after undo:',(await pg.inner_text('#now')).replace('\n',' '))
        pc=await pg.evaluate("__map.STOPS[2]._pc");await pg.mouse.click(pc[0],pc[1]);await pg.wait_for_timeout(300)
        print('popup:',(await pg.inner_text('#popB')).replace('\n',' ')[:160])
        await pg.click('#popWalk');await pg.wait_for_timeout(800);print('walk here:',await pg.inner_text('#custT'))
        await pg.click('#custX');await pg.click('#compass');await pg.wait_for_timeout(100)
        for i in range(10): await pg.evaluate("window.dispatchEvent(Object.assign(new Event('deviceorientationabsolute'),{alpha:270,absolute:true}))");await pg.wait_for_timeout(20)
        print('compass cam.a deg:',round(math.degrees(await pg.evaluate("__map.cam.a"))))
        await pg.evaluate("__map.S.gps={x:600,y:630,acc:6};__map.req()");await pg.click('#lyFind');await pg.wait_for_timeout(300)
        print('find from:',await pg.inner_text('#ffrom'))
        await pg.screenshot(path='R1.png');print(errs[:5]);await b.close()
asyncio.run(main())
