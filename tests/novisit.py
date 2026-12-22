# No visit today: the app must not talk about a day nobody planned (Sergiy 2026-12-22: "Running behind: 6 stops won't fit" on an
# empty Home). Checks Home with no visits, with one that was just removed, with a visit on another day and with a past one, in both parks; alerts stay off too.
# With a visit today the same notice still comes. Run from tests/ with the site served at :8765 (or BASE=...).
import asyncio,datetime,json,os,sys
from helpers import route,FITOFF
from twoparks import NODRAW
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/')
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
def feed(down): return {"liveData":[{"name":n,"entityType":"ATTRACTION","status":"DOWN" if n in down else "OPERATING","queue":{"STANDBY":{"waitTime":w}}} for n,w in
 [("Stardust Racers",90),("Harry Potter and the Battle at the Ministry™",180),("Mario Kart™: Bowser's Challenge",95),("Monsters Unchained: The Frankenstein Experiment",80),("Avatar Flight of Passage",120),("Na'vi River Journey",90),("Kilimanjaro Safaris",60)]]}
async def one(b,page,park,visits,want,msg,day=None,remove=False):
    ctx=await b.new_context(viewport={'width':412,'height':915},color_scheme='dark',has_touch=True,is_mobile=True,timezone_id='America/New_York')
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));n=[0]
    async def r(rt):
        u=rt.request.url
        if 'themeparks.wiki' in u and u.endswith('/live'):
            n[0]+=1;return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(feed([] if n[0]<2 else ["Avatar Flight of Passage","Stardust Racers","Mario Kart™: Bowser's Challenge"])),headers={'access-control-allow-origin':'*'})
        if 'themeparks.wiki' in u or 'weather.gov' in u: return await rt.abort()
        return await route(rt)
    await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-22T17:57:00-05:00'));await pg.add_init_script(NODRAW);await pg.add_init_script(FITOFF)
    await pg.add_init_script(f"window.__heard=[];addEventListener('DOMContentLoaded',()=>{{const t=document.getElementById('hToast');new MutationObserver(()=>{{const x=t.textContent.trim();if(x&&!__heard.includes(x))__heard.push(x)}}).observe(t,{{childList:true,subtree:true,characterData:true}})}});if(!localStorage.getItem('t')){{localStorage.setItem('t','1');localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:{json.dumps([dict(date=d,park=park) for d in visits])}}}));localStorage.setItem('parkVisitsSeeded','1');localStorage.setItem('parkAlerts',JSON.stringify({{tips:true,live:true}}));{f"localStorage.setItem('parkDay:{park}',JSON.stringify({{v:1,date:'{day}',askedOn:'{day}'}}));" if day else ''}}}")
    await pg.route('**/*',r);await pg.goto(BASE+page);await pg.wait_for_function('window.__map')
    if remove:   # take the visit off again the way the visitor does: its edit page, Remove visit
        await pg.clock.run_for(1000);await pg.evaluate("document.querySelector('#hVis [data-edit]').click()");await pg.clock.run_for(600);await pg.evaluate("document.querySelector('#hPageB [data-del]').click()");await pg.clock.run_for(600)
        check(await pg.evaluate("JSON.parse(localStorage.getItem('parkVisits')).visits.length")==0,f'{park}: the visit is gone');await pg.evaluate("__heard.length=0")
    for i in range(14): await pg.clock.run_for(60000);await pg.wait_for_timeout(30)
    h=await pg.evaluate("__heard");day_=[x for x in h if 'Running behind' in x or 'down' in x or "won't fit" in x or 'Order' in x or 'line' in x]
    check(bool(day_)==want,f'{park}: {msg} {[x[:70] for x in h]}');check(n[0]>1 and not errs,f'live feed read {n[0]} times, no script errors {errs[:2]}');await ctx.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        E=('index.html','epic-universe');A=('animal-kingdom.html','animal-kingdom');L=[(*E,[],False,'no visits, no notices about a day'),(*E,['2026-12-28'],False,'a visit on another day, nothing about today','2026-12-19'),(*E,['2026-12-19'],False,'only a past visit','2026-12-19'),(*E,['2026-12-22'],True,'a visit today still gets its notices'),(*E,['2026-12-22'],False,'a removed visit for today leaves nothing behind',None,True),(*E,['2026-12-23'],False,'a removed visit for tomorrow leaves nothing behind',None,True),(*A,[],False,'no visits, no notices about a day'),(*A,['2026-12-22'],True,'a visit today still gets its notices')]
        if '205' in sys.argv: L=L[:6]
        await asyncio.gather(*[one(b,*x) for x in L]);await b.close()
if __name__=='__main__':
    asyncio.run(main());sys.exit(0 if ok else 1)
