# Copying a past visit with "Best order for this day" plans the day afresh: an order arranged by hand on the old day stays
# behind, so lunch is never the first stop (Sergiy 2026-12-22). A visit an earlier build already copied that way is put
# right once, when the app opens. Run from tests/ with the site served at :8765.
import asyncio,datetime,json
from helpers import route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    if 'themeparks.wiki' in rt.request.url or 'weather.gov' in rt.request.url: return await rt.abort()
    return await route(rt)
P='epic-universe'
RIDES=['lunch','mine','monsters','werewolf','ministry','stardust','mario','yoshi']
def setup(keep): return {'v':1,'rides':RIDES,'arrival':'drive','riderIn':None,'keep':keep,'food':{'place':'toadstool','slot':'lunch','at':None,'ahead':True}}
HAND=['lunch','mine','monsters','werewolf']   # what was left of the old day when a stop was moved by hand
OWN=['yoshi','mario','mine']                  # arranged by hand on the new visit itself
def seed(days,cur):
    j=lambda k,v:f"localStorage.setItem({json.dumps(k)},{json.dumps(json.dumps(v))});"
    s=j('parkVisits',{'v':1,'visits':[{'date':d,'park':P} for d in days]})+"localStorage.setItem('parkVisitsSeeded','1');localStorage.setItem('parkSetupSplit:"+P+"','1');"
    s+=j('parkDay:'+P,{'v':1,'date':cur,'askedOn':'2026-12-22'})+j('parkSetup:'+P,setup(days[cur]))
    for d,k in days.items(): s+=j(f'parkSetup:{P}:{d}',setup(k))
    return "if(!localStorage.getItem('t_seeded')){localStorage.setItem('t_seeded','1');"+s+"}"
async def page(b,days,cur):
    ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York')
    pg=await ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-22T07:10:00-05:00'))
    await pg.add_init_script(seed(days,cur));await pg.add_init_script(SEED);await pg.route('**/*',r);await pg.goto(URL)
    await pg.wait_for_function("window.__map&&__map.copyPlan&&__map.STOPS",timeout=60000);await pg.wait_for_timeout(1500)
    return pg
STOPS="__map.STOPS.map((s,i)=>[s.id,__map.STEPS[i].time])"
KEEP=lambda d:f"(JSON.parse(localStorage.getItem('parkSetup:{P}:{d}'))||{{}}).keep||[]"
def lunch_ok(st):
    i=[x[0] for x in st].index('lunch');t=st[i][1]
    return i>1 and (t.startswith(('11:','12:','1:','2:')))
async def copying(b):
    pg=await page(b,{'2026-12-19':HAND},'2026-12-19')
    await pg.click('#hAddV');await pg.wait_for_timeout(700)
    await pg.click('#hPage [data-d="2026-12-23"]');await pg.wait_for_timeout(400)
    await pg.click('#hPage [data-like="2026-12-19"]');await pg.wait_for_timeout(600)
    await pg.click('#hPage [data-likego="plan"]');await pg.wait_for_timeout(1200)
    check(await pg.evaluate(KEEP('2026-12-23'))==[],'copy: the old hand-set order stays behind')
    check(await pg.evaluate(KEEP('2026-12-19'))==HAND,'copy: the old visit keeps its own')
    await pg.click('#hVis .tlh [data-open="2026-12-23/epic-universe"]');await pg.wait_for_timeout(1500)
    st=await pg.evaluate(STOPS);check(await pg.evaluate("__map.VDAY.date")=='2026-12-23' and lunch_ok(st),f'copy: lunch is at lunch time, after rides ({st})')
    check(sorted(x[0] for x in st)==sorted(RIDES+['start']),'copy: every pick came along')
    check(not pg.errs,f'copy: no page errors {pg.errs}')
async def repair(b):
    pg=await page(b,{'2026-12-19':HAND,'2026-12-23':HAND,'2026-12-26':OWN},'2026-12-23')
    st=await pg.evaluate(STOPS);check(await pg.evaluate("__map.VDAY.date")=='2026-12-23' and lunch_ok(st),f'saved visit: opens with lunch at lunch time ({st})')
    check(await pg.evaluate(KEEP('2026-12-23'))==[],'saved visit: the copied order is gone')
    check(await pg.evaluate(KEEP('2026-12-26'))==OWN and await pg.evaluate(KEEP('2026-12-19'))==HAND,'saved visits: an order arranged on a visit itself is left alone')
    # once only: the same order set by hand later stays
    await pg.evaluate(f"localStorage.setItem('parkSetup:{P}:2026-12-23',JSON.stringify(Object.assign(JSON.parse(localStorage.getItem('parkSetup:{P}:2026-12-23')),{{keep:{json.dumps(HAND)}}})))")
    await pg.reload()
    for _ in range(60):   # polled: wait_for_function stalls after a reload under the fake clock
        if await pg.evaluate("!!(window.__map&&__map.copyPlan)"): break
        await asyncio.sleep(0.5)
    check(await pg.evaluate(KEEP('2026-12-23'))==HAND,'saved visit: corrected once, never again')
    check(not pg.errs,f'saved visit: no page errors {pg.errs}')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        await asyncio.gather(copying(b),repair(b))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
raise SystemExit(0 if ok else 1)
