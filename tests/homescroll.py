# Home: the week strip and the park name stay put while only the day's stops scroll.
# Map: coming back from Home shows no card, sheet or message left over from before.
# Run from tests/ with the site served at :8765.
import asyncio,datetime
from helpers import route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html';ok=True
def check(c,m):
    global ok;ok=ok and bool(c);print(('PASS ' if c else 'FAIL ')+m)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch();ctx=await b.new_context(viewport={'width':412,'height':915},has_touch=True,is_mobile=True,timezone_id='America/New_York',reduced_motion='reduce')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-14T10:00:00-05:00'))
        await pg.add_init_script(SEED);await pg.route('**/*',route);await pg.goto(URL);await pg.wait_for_timeout(2500)
        await pg.click('#hAddV');await pg.wait_for_timeout(700);await pg.click('#hPage [data-d="2026-12-19"]');await pg.wait_for_timeout(300)
        await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(1000);await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(1200)
        pos=lambda:pg.evaluate("[document.getElementById('hWeek').getBoundingClientRect().top,document.querySelector('.tlh').getBoundingClientRect().top,document.querySelector('.tl li').getBoundingClientRect().top]")
        a=await pos();await pg.evaluate("document.getElementById('hVis').scrollTop=400");await pg.wait_for_timeout(200);z=await pos()
        check(await pg.evaluate("document.getElementById('hVis').scrollTop")>300,'the stops scroll')
        check(abs(a[0]-z[0])<1 and abs(a[1]-z[1])<1,'week and park name stay put %s -> %s'%(a[:2],z[:2]))
        check(z[2]<a[2]-300,'the first stop scrolled up under them')
        check(await pg.evaluate("document.querySelector('.hmid').scrollTop")==0,'the page itself does not scroll')
        # open the map, leave a stop card, Layers and a message open, go Home, come back
        await pg.click('#hVis .vgo');await pg.wait_for_timeout(2500)
        await pg.evaluate("__map.openPop(2)");await pg.wait_for_timeout(300)
        await pg.evaluate("document.getElementById('toast').classList.add('show')")
        check(await pg.evaluate("document.getElementById('info').classList.contains('open')"),'stop card open before leaving')
        await pg.evaluate("__map.closeTop&&0");await pg.evaluate("history.back()");await pg.wait_for_timeout(900)
        check(await pg.evaluate("!document.getElementById('home').hidden"),'back on Home')
        await pg.click('#hVis .vgo');await pg.wait_for_timeout(1500)
        left=await pg.evaluate("({info:document.getElementById('info').classList.contains('open'),toast:document.getElementById('toast').classList.contains('show'),layers:!document.getElementById('layersP').hidden,setup:!document.getElementById('setup').hidden})")
        check(not any(left.values()),'map opens clean: '+str(left))
        # tapping a stop on Home still opens that stop on the map
        await pg.evaluate("history.back()");await pg.wait_for_timeout(900)
        await pg.click('.tl li [data-stop="3"]');await pg.wait_for_timeout(1500)
        check(await pg.evaluate("document.getElementById('home').hidden"),'a stop on Home opens the map')
        check(not errs,'no page errors '+str(errs[:3]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
