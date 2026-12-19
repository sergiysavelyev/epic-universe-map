# Finished stops can't be changed on Home (Sergiy 2026-12-19): a long-press on a done stop does not start editing;
# stops still to come do. (Home doesn't show visit days that are over, and the long-press ignores them too.) Setup as in homeedit.py.
# Home edit (Sergiy 2026-12-17, refined on build 164): long-press a stop on Home's day line and only that stop can be dragged
# (the line scrolls at its edges) or removed with its x; the rest of the day re-plans around each change, with Undo. Done (or Back) leaves edit mode.
import asyncio,datetime,sys,json
from helpers import route,FITOFF
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html';ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    u=rt.request.url
    if 'api.weather.gov' in u or 'themeparks.wiki' in u: return await rt.abort()
    return await route(rt)
D='2026-12-18'
INIT=(FITOFF+"localStorage.setItem('parkSetup:epic-universe:"+D+"',JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null}));"
      "localStorage.setItem('parkSetupSplit:epic-universe','1');localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'"+D+"',askedOn:'2026-12-17'}));"
      "localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'"+D+"',park:'epic-universe'}]}));localStorage.setItem('parkVisitsSeeded','1');")
IDS="__map.STOPS.map(s=>s.id)"

async def press(pg,k):
    bt=pg.locator(f'.tl li button[data-stop="{k}"]');await bt.scroll_into_view_if_needed();bb=await bt.bounding_box()
    await pg.mouse.move(bb['x']+bb['width']/2,bb['y']+20);await pg.mouse.down();await pg.wait_for_timeout(700)
    n=await pg.locator('.tl li.ed').count();await pg.mouse.up();await pg.wait_for_timeout(300);return n
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for clock,label in (('2026-12-18T11:00:00-05:00','visit day'),):
            ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.clock.install(time=datetime.datetime.fromisoformat(clock))
            await pg.add_init_script(INIT+"localStorage.setItem('epicMode','standby');"
              "if(!sessionStorage.getItem('dn')){sessionStorage.setItem('dn','1')}")
            await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(6000)
            ids=await pg.evaluate(IDS)
            await pg.evaluate("ids=>localStorage.setItem('parkDone:epic-universe:2026-12-18',JSON.stringify({[ids[1]]:560}))",ids)
            await pg.reload();await pg.wait_for_timeout(6000)
            if label=='day after':
                await pg.evaluate("document.querySelector('#hWeek [data-day=\"2026-12-18\"]').click()");await pg.wait_for_timeout(600)
            check(await pg.locator('.tl li.dn[data-k="1"]').count()==1,f'[{label}] stop 1 shows as done')
            check(await press(pg,1)==0,f'[{label}] long-press on a done stop does not edit it')
            if await pg.evaluate("location.hash")=='#map':
                await pg.goto(URL);await pg.wait_for_timeout(5000)
                if label=='day after':
                    await pg.evaluate("document.querySelector('#hWeek [data-day=\"2026-12-18\"]').click()");await pg.wait_for_timeout(600)
            n=await press(pg,3)
            if label=='visit day': check(n==1,f'[{label}] a stop still to come can be edited')
            else: check(n==0,f'[{label}] no stop of a finished visit day can be edited')
            check(not errs,f'[{label}] no page errors {errs[:2]}')
            await ctx.close()
        await b.close()
    print('All checks passed' if ok else 'FAILED');sys.exit(0 if ok else 1)
asyncio.run(main())
