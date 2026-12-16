import asyncio,time
from helpers import route2,SEED
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=2,timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.add_init_script(SEED);await pg.route('**/*',route2);await pg.goto('http://localhost:8765/index.html#map')
        for i in range(80):
            await pg.wait_for_timeout(500)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(2500)
        order=lambda: pg.evaluate("__map.STOPS.map(s=>s.id).join(' > ')")
        print('express:',await order())
        t0=time.time();await pg.evaluate("__map.setMode('standby')");await pg.wait_for_timeout(1500);print('switch took ~',round(time.time()-t0,1),'s')
        print('standby:',await order())
        await pg.click('#now');await pg.wait_for_timeout(500)
        print('plan:',await pg.evaluate("__map.planText()"))
        print('list:',(await pg.evaluate("__map.dayList().map(x=>x.time+' '+x.k+'. '+x.short+(x.live?' '+x.live:'')).join('\\n')")).replace('\n',' | ')[:900])
        print('body:',(await pg.inner_text('#infoBody'))[:300].replace('\n',' | '))
        await pg.evaluate("document.getElementById('infoX').click()")
        await pg.screenshot(path='sb1.png')
        # mark first ride done -> replan
        await pg.evaluate("__map.pick(1)");await pg.wait_for_timeout(600);await pg.click('#done');await pg.wait_for_timeout(1500)
        print('after done:',await order(),'| step',await pg.evaluate("__map.S.step"),'| bar',(await pg.inner_text('#now')).replace('\n',' '))
        await pg.click('#toastU');await pg.wait_for_timeout(800);print('after undo:',await order())
        await pg.reload()
        for i in range(80):
            await pg.wait_for_timeout(500)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(2000);print('after reload mode chip:',await pg.evaluate("localStorage.getItem('epicMode')"),'|',await order())
        await pg.evaluate("__map.setMode('express')");await pg.wait_for_timeout(1200);print('back to express:',await order())
        print(errs[:4]);await b.close()
asyncio.run(main())
