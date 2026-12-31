# The evening's main shows in every park: listed on the dates they run and on no other, picked with a tap, then in the plan at their
# time, even on a day that is too full. Run from tests/ with the site served at :8765 (or BASE=...). Writes fw_*.png.
import asyncio,datetime,json,os,sys
from helpers import FITOFF
from twoparks import NODRAW,r
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/');ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
# park: [(date, [on the list], [not on it])]
P={'epic-universe':[('2026-12-28',['goodnight'],[]),('2027-01-20',['goodnight'],[])],
 'universal-studios-florida':[('2026-12-28',['cinesational'],[]),('2027-01-20',[],['cinesational','parade'])],
 'islands-of-adventure':[('2026-12-28',['grinch','castleshow'],['newyear']),('2026-12-31',['newyear'],[]),('2027-01-20',[],['grinch','castleshow','newyear'])],
 'epcot':[('2026-12-31',['luminous','newyear'],[]),('2027-01-20',['luminous'],['newyear'])],
 'hollywood-studios':[('2026-12-31',['fantasmic','wonderful','newyear'],[]),('2027-01-20',['fantasmic','wonderful'],['newyear']),('2027-01-03',['fantasmic'],['wonderful','newyear'])],
 'magic-kingdom':[('2026-12-28',['xmasfire'],['skyfire','fireworks']),('2026-12-31',['skyfire'],['xmasfire','fireworks']),('2027-01-20',['fireworks'],['xmasfire','skyfire']),('2027-01-26',[],['fireworks','xmasfire','skyfire'])],
 'disneyland':[('2026-12-31',['believe','fantasmic'],['remember','magicparade']),('2027-01-20',['fantasmic'],['believe','remember','xmasparade'])],
 # "World of Color" is also in the name and notes of other things here, so tests/test_setup.mjs checks that it is off in January
 'disney-california-adventure':[('2026-12-31',['seasonlight'],[]),('2027-01-20',[],['seasonlight']),('2027-02-20',['worldofcolor'],['seasonlight'])]}
async def one(b,park,days):
    for d,on,off in days:
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=2,color_scheme='dark',has_touch=True,is_mobile=True,timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));ev=pg.evaluate
        await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-27T20:00:00-05:00'))
        for s in (NODRAW,FITOFF,"if(location.protocol!=='about:'&&!localStorage.getItem('parkVisits')){localStorage.setItem('parkSetup:%s','{\"v\":1,\"rides\":null}');localStorage.setItem('parkVisitsSeeded','1');localStorage.setItem('parkVisits','%s')}"%(park,json.dumps({'v':1,'visits':[{'date':d,'park':park}]}))): await pg.add_init_script(s)
        await pg.route('**/*',r);await pg.goto(BASE+('index' if park=='epic-universe' else park)+'.html#map');await pg.wait_for_function('window.__map');await pg.clock.run_for(1500)
        await ev(f"__map.openDay('{d}')");await pg.clock.run_for(600);await ev("document.getElementById('lySetup').click()");await pg.clock.run_for(500);await pg.click('[data-go="rides"]');await pg.clock.run_for(400)
        name=await ev("Object.fromEntries(__map.PACK.attractions.map(a=>[a.id,a.name]))");t=await pg.inner_text('#setupBody')
        check(all(name[x] in t for x in on) and not any(name[x] in t for x in off),f'{park} {d}: on the list {on}, not {off}')
        for x in on:   # every show of the evening picked with a tap
            c=pg.locator('#setupBody label',has_text=name[x]).first
            if not await c.locator('input').is_checked(): await c.click();await pg.clock.run_for(200)
        if on: await ev(f"[...document.querySelectorAll('#setupBody label')].find(l=>l.textContent.includes({json.dumps(name[on[-1]])})).scrollIntoView({{block:'center'}})");await pg.clock.run_for(100);await pg.screenshot(path=f'fw_{park}_{d}.png')
        await pg.click('#setupBack');await pg.clock.run_for(300)
        await ev("document.getElementById('setupX').click()");await pg.clock.run_for(900)
        q=await ev("Object.fromEntries(__map.STEPS.map((s,k)=>[__map.STOPS[k].id,[!!s.nofit,s.time+' '+s.meta]]))")
        check(all(x in q and not q[x][0] for x in on) and not any(x in q for x in off),f'{park} {d}: in the plan {[q.get(x) for x in on]}');n=sum(v[0] for v in q.values());check(n<=len(q)*.4,f'{park} {d}: {len(q)-n} of {len(q)} stops fit');check(not errs,errs[:2] or 'no script errors');await ctx.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        few=asyncio.Semaphore(3)   # three pages at a time, so that a busy machine still opens them in time
        async def go(k,v):
            async with few: await one(b,k,v)
        for x in await asyncio.gather(*[go(k,v) for k,v in P.items() if not os.environ.get('ONLY') or k in os.environ['ONLY'].split(',')],return_exceptions=True):
            if isinstance(x,Exception): check(False,repr(x)[:700])
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
if __name__=='__main__': asyncio.run(main())
