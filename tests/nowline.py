# Home timeline "Now" line on the visit day (Sergiy 2026-12-19: at 6:51 AM, before reaching the park, the line sat
# after Security). Before the first stop's time the line is above Security; later it sits before the next stop to come.
# Run from tests/ with the site served at :8765.
import asyncio,json,datetime,sys
from helpers import route,SEED,GO
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html'
SCHED={"schedule":[{"date":"2026-12-19","type":"OPERATING","openingTime":"2026-12-19T09:00:00-05:00","closingTime":"2026-12-19T21:00:00-05:00"}]}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u:
        return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(SCHED if '/schedule' in u else {"liveData":[]}),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov' in u: return await rt.abort()
    return await route(rt)
fails=[]
def ok(c,msg):
    print(('PASS ' if c else 'FAIL ')+msg)
    if not c: fails.append(msg)
ORDER="[...document.querySelectorAll('#hVis .tl>li')].map(li=>li.classList.contains('nowl')?'NOW':(li.querySelector('.tm')||{}).textContent||'').filter(x=>x)"
async def at(b,clock):
    ctx=await b.new_context(viewport={'width':412,'height':915},has_touch=True,is_mobile=True,timezone_id='America/New_York',reduced_motion='reduce')
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat(clock))
    await pg.add_init_script(SEED);await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(2000)
    await pg.click('#hAddV');await pg.wait_for_timeout(500)
    await pg.click('#hPage [data-d="2026-12-19"]');await pg.wait_for_timeout(300)
    await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(900)
    await pg.evaluate(GO);await pg.wait_for_timeout(900)
    o=await pg.evaluate(ORDER)
    clip=await pg.evaluate("(()=>{const n=document.querySelector('#hVis .tl>li.nowl span');if(!n)return null;const h=document.querySelector('#hVis .tlh').getBoundingClientRect(),r=n.getBoundingClientRect();return r.top-h.bottom})()")
    await ctx.close();return o,errs,clip
def mins(t):
    h,m=t.split(' ')[0].split(':');return int(h)%12*60+int(m)+(720 if t.strip().endswith('PM') else 0)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        o,e,clip=await at(b,'2026-12-19T06:51:00-05:00');print(o[:4])
        ok(clip is not None and clip>=0,f'the Now pill is not cut off under the park name ({clip} px below it)')
        ok(o and o[0]=='NOW',f'6:51 AM, before Security: Now is above Security ({o[:3]})')
        ok(not e,f'no page errors {e[:2]}')
        o,e,clip=await at(b,'2026-12-19T10:30:00-05:00');print(o[:5])
        i=o.index('NOW') if 'NOW' in o else -1
        ok(i>0 and all(mins(t)<=630 for t in o[:i]) and mins(o[i+1])>630,f'10:30 AM: Now sits between the stops before and after 10:30 ({o[:i+2]})')
        ok(not e,f'no page errors {e[:2]}')
        await b.close()
    print('FAILED' if fails else 'All Now line checks passed');sys.exit(1 if fails else 0)
asyncio.run(main())
