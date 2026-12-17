# Each visit keeps its own picks (Sergiy, 2026-12-17): changing one visit's rides leaves the other visit alone,
# removing a visit takes its picks and progress with it (Undo puts them back), and adding that date again
# starts a fresh plan with nothing locked. Run from tests/ with the site served at :8765.
import asyncio,json,datetime,sys
from helpers import mday,route
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u or 'api.weather.gov' in u: return await rt.abort()
    return await route(rt)
A,B='2026-12-20','2026-12-22'
SEED=("if(!localStorage.getItem('t_seeded')){localStorage.setItem('t_seeded','1');"
      "localStorage.setItem('parkSetup:epic-universe',JSON.stringify({v:1,rides:['start','carousel','yoshi','mine','mario'],arrival:'drive',riderIn:null}));"
      f"localStorage.setItem('parkDay:epic-universe',JSON.stringify({{v:1,date:'{A}',askedOn:'2026-12-17'}}));"
      f"localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{A}',park:'epic-universe'}},{{date:'{B}',park:'epic-universe'}}]}}));localStorage.setItem('parkVisitsSeeded','1')}}")
RIDES="__map.SETUP.rides.filter(x=>x!=='start')"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,has_touch=True,is_mobile=True,timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-17T10:00:00-05:00'))
        await pg.add_init_script(SEED);await pg.route('**/*',r);await pg.goto(URL+'#map')
        for i in range(60):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(600)
        got=await pg.evaluate("[JSON.parse(localStorage.getItem('parkSetup:epic-universe:"+A+"')).rides,JSON.parse(localStorage.getItem('parkSetup:epic-universe:"+B+"')).rides]")
        check(got[0]==got[1] and 'yoshi' in got[0],'picks saved before this change become each visit\'s own picks')
        # change visit A: drop Yoshi, mark the first stop done
        await pg.evaluate("__map.openSetup()");await pg.wait_for_timeout(300);await mday(pg,'rides')
        await pg.click('label.sit:has([data-id="yoshi"])');await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(1500)
        await pg.evaluate("localStorage.setItem('parkDone:epic-universe:"+A+"',JSON.stringify({carousel:600}))")
        a=await pg.evaluate(RIDES);check('yoshi' not in a,f'visit A drops Yoshi ({a})')
        # visit B still has its own picks
        await pg.evaluate(f"__map.openDay('{B}')");await pg.wait_for_timeout(600)
        bb=await pg.evaluate(RIDES);check('yoshi' in bb,f'visit B keeps Yoshi ({bb})')
        check(await pg.evaluate("__map.VDAY.date")==B,'the map shows visit B')
        await pg.evaluate(f"__map.openDay('{A}')");await pg.wait_for_timeout(600)
        check('yoshi' not in await pg.evaluate(RIDES),'back on visit A, its own picks come back')
        # remove visit A from the calendar
        await pg.evaluate("HOME.goHome()");await pg.wait_for_timeout(800)
        await pg.click(f'#hVis [data-edit="{A}/epic-universe"]');await pg.wait_for_timeout(600)
        await pg.click('#hPage [data-del]');await pg.wait_for_timeout(600)
        keys=await pg.evaluate(f"[localStorage.getItem('parkSetup:epic-universe:{A}'),localStorage.getItem('parkDone:epic-universe:{A}')]")
        check(keys==[None,None],'removing visit A deletes its picks and progress')
        check('yoshi' in json.loads(await pg.evaluate(f"localStorage.getItem('parkSetup:epic-universe:{B}')"))['rides'],'visit B is not touched by the removal')
        await pg.click('#hToastB');await pg.wait_for_timeout(500)
        keys=await pg.evaluate(f"[localStorage.getItem('parkSetup:epic-universe:{A}'),localStorage.getItem('parkDone:epic-universe:{A}')]")
        check(keys[0] and 'yoshi' not in json.loads(keys[0])['rides'] and keys[1],'Undo puts visit A\'s picks and progress back')
        check('yoshi' not in await pg.evaluate(RIDES) and await pg.evaluate("Object.keys(__map.DONEID||{}).length")>=0,'and the open plan is visit A again')
        # remove again, then add the same date: a fresh plan
        await pg.click(f'#hVis [data-edit="{A}/epic-universe"]');await pg.wait_for_timeout(600)
        await pg.click('#hPage [data-del]');await pg.wait_for_timeout(800)
        await pg.click('#hAddV');await pg.wait_for_timeout(700)
        if not await pg.is_visible('[data-pick="epic-universe"]'):await pg.click(f'#hPage [data-d="{A}"]');await pg.wait_for_timeout(300)
        check(A[-2:] in await pg.inner_text('#hPageB'),'the add page is on the removed date')
        await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(1500)
        check(await pg.evaluate("__map.setupOpen"),'adding the date again opens Plan your day')
        go=await pg.inner_text('#setupGo');check('Plan my day' in go,f'it is a new plan ({go})')
        await mday(pg,'rides')
        locked=await pg.evaluate("[...document.querySelectorAll('#setup input[data-id]')].filter(x=>x.disabled).map(x=>x.dataset.id)")
        check(not locked,f'nothing is locked as finished ({locked})')
        y=await pg.evaluate("(document.querySelector('#setup input[data-id=\"yoshi\"]')||{}).checked")
        check(y is True,'the old visit\'s picks are gone (Yoshi is back on by default)')
        await pg.click('label.sit:has([data-id="mine"])');await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(1500)
        check('mine' not in await pg.evaluate(RIDES),'and its rides can be changed')
        check('yoshi' in json.loads(await pg.evaluate(f"localStorage.getItem('parkSetup:epic-universe:{B}')"))['rides'],'visit B still has its own picks')
        check(not errs,f'no page errors {errs[:2]}')
        await b.close()
asyncio.run(main())
sys.exit(0 if ok else 1)
