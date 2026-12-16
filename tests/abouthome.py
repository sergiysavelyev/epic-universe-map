# About this app opens from My day, also when My day was opened from Home (edit visit), and sits on top. Home has no info button.
# Also: the edit visit page fits a phone screen with full-size date cells. Run from tests/ with the site served at :8765.
import asyncio,datetime
from helpers import route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html';ok=True
def check(c,m):
    global ok;ok=ok and bool(c);print(('PASS ' if c else 'FAIL ')+m)
TOP="(()=>{const a=document.getElementById('about');if(a.hidden)return false;const r=a.querySelector('.rbox').getBoundingClientRect();const e=document.elementFromPoint(r.left+r.width/2,r.top+30);return a.contains(e)})()"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch();ctx=await b.new_context(viewport={'width':412,'height':915},has_touch=True,is_mobile=True,timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-14T10:00:00-05:00'))
        await pg.add_init_script(SEED);await pg.route('**/*',route);await pg.goto(URL);await pg.wait_for_timeout(2500)
        check(await pg.evaluate("!document.getElementById('hAbout')"),'Home has no info button')
        await pg.click('#hAddV');await pg.wait_for_timeout(700);await pg.click('#hPage [data-d="2026-12-19"]');await pg.wait_for_timeout(300)
        await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(1000);await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(900)
        await pg.click('#hVis [data-edit="2026-12-19/epic-universe"]');await pg.wait_for_timeout(700)
        cell=await pg.evaluate("(()=>{const d=[...document.querySelectorAll('.hpage .mcal .hgrid .d')].find(x=>x.offsetParent);const r=d.getBoundingClientRect();return [r.width,r.height]})()")
        check(abs(cell[0]-cell[1])<1.5,'edit visit: square date cells '+str(cell))
        rm=await pg.evaluate("(()=>{const e=[...document.querySelectorAll('.hpage button,.hpage .row')].find(x=>/Remove visit/.test(x.textContent)&&x.offsetParent);return e?e.getBoundingClientRect().bottom:9999})()")
        check(rm<915-80,'edit visit: Remove visit on screen without scrolling (bottom %d)'%rm)
        await pg.click('.hpage:not([hidden]) >> text=My day');await pg.wait_for_timeout(800)
        await pg.click('[data-about]');await pg.wait_for_timeout(400)
        check(await pg.evaluate(TOP),'About opens on top of My day opened from Home')
        await pg.mouse.click(200,40);await pg.wait_for_timeout(300)
        check(await pg.evaluate("document.getElementById('about').hidden"),'tap outside closes it')
        check(not errs,'no page errors '+str(errs[:3]))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
