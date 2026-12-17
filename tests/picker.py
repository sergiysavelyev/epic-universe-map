# Ride picker, arrival modes and mid-visit re-planning.
# Run from tests/ with the site served at :8765 (python3 -m http.server 8765 from the repo root).
import asyncio
from helpers import mday,route2,FITOFF
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def loaded(pg):
    for i in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    await pg.wait_for_timeout(1200)
ids=lambda pg: pg.evaluate("__map.STOPS.map(s=>s.id)")
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for name,vp,scheme in [('s25',{'width':412,'height':915},'dark'),('iphone',{'width':390,'height':844},'light')]:
            ctx=await b.new_context(viewport=vp,device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));await pg.add_init_script(FITOFF)
            await pg.route('**/*',route2);await pg.goto(URL);await loaded(pg)
            check(await pg.is_visible('#setup'),f'{name}: first run opens the picker')
            await pg.screenshot(path=f'picker_{name}.png')
            if name=='iphone':
                await pg.evaluate("document.getElementById('setupX').click()");await pg.wait_for_timeout(300)
                check(not await pg.is_visible('#setup'),'closing keeps the default picks')
                await pg.reload();await loaded(pg)
                check(not await pg.is_visible('#setup'),'picker does not nag after closing once')
                check(len(await ids(pg))==15,'default plan has every stop')
                await pg.click('#lySetup');await mday(pg,'arrive');await pg.click('label.sopt:has(input[name="arr"][value="rideshare"])');await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(1500)
                meta=await pg.evaluate("__map.STEPS[0].meta");print('rideshare meta:',meta)
                import re
                check(bool(re.search(r'about \d+ m from the Ride Share area',meta)),'rideshare: walk measured from the mapped Ride Share area')
                await pg.evaluate("__map.pick(0)");await pg.wait_for_timeout(800)
                await pg.screenshot(path='picker_iphone_rideshare.png')
                check(not errs,f'{name}: no page errors {errs[:3]}')
                await ctx.close();continue
            # quick pick + height + arrival + line type
            await mday(pg,'rides');await pg.click('[data-preset="thrills"]');await pg.wait_for_timeout(200)
            summ=await pg.inner_text('#setupSum');check(summ.startswith('8 rides') and 'lunch' in summ,f'Big thrills summary: {summ}')
            await pg.click('[data-h="1"]');await pg.wait_for_timeout(200)  # 40-47 in
            check(await pg.is_disabled('[data-id="stardust"]'),'48 in ride disabled for a 40 in rider')
            summ=await pg.inner_text('#setupSum');check(summ.startswith('5 rides'),f'height filter summary: {summ}')
            await mday(pg,'arrive');await pg.click('label.sopt:has(input[name="arr"][value="helios"])');await mday(pg);await pg.click('.seg label:has(input[value="standby"])');await mday(pg,'rides')
            await pg.screenshot(path=f'picker_{name}_chosen.png',full_page=False)
            await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(2500)
            got=await ids(pg);print('plan:',got)
            check(set(got)=={'start','wing','ministry','mario','mine','werewolf','lunch'},'plan holds exactly the chosen stops')
            check(await pg.evaluate("__map.STOPS[0].xy.join()")=='293,394','starts at the Helios Grand entrance')
            await pg.evaluate("__map.pick(0)");await pg.wait_for_timeout(300)
            body=await pg.inner_text('#infoBody')
            check('Helios Grand hotel entrance' in body and 'Save my car' not in body,'arrival card: hotel entrance, no car button')
            check(await pg.evaluate("localStorage.getItem('epicMode')")=='standby' and 'Smart standby' in await pg.evaluate("__map.planText()"),'line type switched to standby')
            # mid-visit: finish the first ride, then swap rides
            # the first ride (the plan may start with lunch, depending on the time of day the test runs)
            fk=await pg.evaluate("__map.STOPS.findIndex((s,k)=>k>0&&__map.PACK.attractions.some(a=>a.id===s.id&&a.kind==='ride'))")
            await pg.evaluate(f"__map.pick({fk})");await pg.wait_for_timeout(300)
            first=(await ids(pg))[fk];await pg.click('#done');await pg.wait_for_timeout(1500)
            await pg.click('#lySetup');await pg.wait_for_timeout(300);await mday(pg,'rides')
            check(await pg.is_disabled(f'[data-id="{first}"]'),f'finished stop {first} is locked in the picker')
            drop=[x for x in ['mine','mario','werewolf'] if x!=first][0]
            await pg.click(f'label.sit:has([data-id="{drop}"])');await pg.click('label.sit:has([data-id="yoshi"])')
            await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(2500)
            got=await ids(pg);msg=await pg.inner_text('#gpsmsg');print('after swap:',got,'|',msg)
            check(first in got and drop not in got and 'yoshi' in got,'re-planned: kept the finished ride, dropped one, added Yoshi')
            check('Plan updated' in msg,'tells you what changed')
            check(await pg.evaluate("Object.keys(JSON.parse(localStorage.getItem('parkDone:epic-universe:'+__map.VDAY.date))).length")==1,'done history kept')
            # skip from the stop card
            n=await pg.evaluate("__map.dayList().findIndex(x=>x.k>0&&!x.done)")
            sid=(await ids(pg))[n];await pg.evaluate(f"__map.pick({n})");await pg.click('#now');await pg.wait_for_timeout(300)
            await pg.click('[data-adj="rm"]');await pg.wait_for_timeout(1500)
            check(sid not in await ids(pg),f'Skip this stop removed {sid}')
            await pg.evaluate("document.getElementById('infoX').click()")
            # Express plan honours the picks and closes gaps
            await pg.click('#lySetup');await mday(pg,'rides');await pg.click('[data-h="0"]');await pg.click('[data-preset="all"]')
            for x in ['drr','wing']: await pg.click(f'label.sit:has([data-id="{x}"])')
            await mday(pg,'arrive');await pg.click('label.sopt:has(input[name="arr"][value="drive"])');await mday(pg);await pg.click('.seg label:has(input[value="express"])')
            await pg.evaluate("(()=>{const g=document.getElementById('setupGo');if(g&&!g.hidden)g.click();else document.getElementById('setupX').click()})()");await pg.wait_for_timeout(2000)
            got=await ids(pg);check(got[0]=='start' and 'drr' not in got and 'wing' not in got and (first in got),'Express plan drops left-out stops, keeps finished')
            times=await pg.evaluate("__map.STEPS.map(s=>s.time)");print('express times:',list(zip(got,times)))
            def mn(t):
                h,m=t.split(' ')[0].split(':');return int(h)%12*60+int(m)+(720 if t.endswith('PM') else 0)
            # a finished ride keeps its done time; the first stop still to do starts at opening (or now, never in the past)
            fi=next(i for i,x in enumerate(got) if i>0 and ':' in times[i] and x!=first)
            st0=await pg.evaluate("__map.PLANINFO.start")
            check(st0<=mn(times[fi])<=st0+20,f'first stop still to do starts at opening, or now when the day is under way ({times[fi]})')
            check((await pg.evaluate("__map.STEPS[__map.STOPS.findIndex(s=>s.id==='show1')].meta")).startswith('Show at'),'shows are planned at a show time')
            await pg.reload();await loaded(pg)
            check(not await pg.is_visible('#setup') and 'drr' not in await ids(pg),'picks and arrival survive a reload')
            await pg.evaluate("__map.pick(0)");await pg.click('#now');await pg.wait_for_timeout(300)
            check('Save my car' in await pg.inner_text('#infoBody'),'driving brings back Save my car')
            await pg.screenshot(path=f'picker_{name}_plan.png')
            check(not errs,f'{name}: no page errors {errs[:3]}')
            await ctx.close()
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
