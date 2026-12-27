# Hollywood Studios' own page: the plan in its opening hours, one top ride before the first pass is used, Single Pass, live waits by
# name, show times, early entry and evening hours, Premier Pass, preview and the screen at phone sizes. Writes hs_*.png.
# Run from tests/ with the site served at :8765 (or BASE=...).
import asyncio,datetime,json,os,re,sys
from helpers import route,FITOFF
from twoparks import NODRAW
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/')
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
def W(n,m,k='ATTRACTION',**q): return dict({"name":n,"entityType":k,"status":"OPERATING","queue":{"STANDBY":{"waitTime":m}}},**q)
D='2026-12-30T'
def lane(m,ret=None,key="RETURN_TIME"): return {"STANDBY":{"waitTime":m},key:{"state":"AVAILABLE" if ret else "FINISHED","returnStart":D+ret+":00-05:00" if ret else None,"returnEnd":None}}
# names and fields as the feed had them on 2026-12-23
LIVE={"liveData":[W("Star Wars: Rise of the Resistance",80,queue=lane(80,key="PAID_RETURN_TIME")),W("Slinky Dog Dash",90,queue=lane(90,"18:30")),W("Mickey & Minnie's Runaway Railway",45,queue=lane(45,"15:15")),W("Toy Story Mania!",50,queue=lane(50,"13:40")),
 W("The Twilight Zone Tower of Terror™",55),W("Rock ’n’ Roller Coaster Starring The Muppets",65),W("Star Tours – The Adventures Continue",15),W("Alien Swirling Saucers",25),W("Millennium Falcon: Smugglers Run",40),
 {"name":"Fantasmic!","entityType":"SHOW","status":"OPERATING","showtimes":[{"startTime":D+h+":00-05:00"} for h in("19:30","21:00")]},
 {"name":"Indiana Jones™ Epic Stunt Spectacular!","entityType":"SHOW","status":"OPERATING","showtimes":[{"startTime":D+h+":00-05:00"} for h in("13:15","15:00","16:30")]}]}
ev_=lambda t,a,b,d=None,**k: dict({"date":"2026-12-30","type":t,"openingTime":D+a+":00-05:00","closingTime":D+b+":00-05:00","description":d},**k)
buy=lambda n,c,on=True: {"name":n,"available":on,"price":{"amount":c,"currency":"USD"}}
SCHED={"schedule":[ev_("TICKETED_EVENT","08:00","08:30","Early Entry"),ev_("OPERATING","08:30","21:00",purchases=[buy("Lightning Lane for Star Wars: Rise of the Resistance",2000),buy("Lightning Lane Multi Pass",3500)]),ev_("TICKETED_EVENT","21:00","23:00","Extended Evening")]}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u:
        o=LIVE if u.endswith('/live') else SCHED if '/schedule' in u and '2026/12' in u else {"schedule":[]}
        return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(o),headers={'access-control-allow-origin':'*'})
    if 'weather.gov' in u: return await rt.abort()
    return await route(rt)
async def page(b,vp,scheme,now,setup,home=False,live=True):
    ctx=await b.new_context(viewport=vp,device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York')
    pg=await ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat(now));await pg.add_init_script(NODRAW);await pg.add_init_script(FITOFF)
    await pg.add_init_script(f"if(!localStorage.getItem('parkSetup:hollywood-studios')){{localStorage.setItem('parkSetup:hollywood-studios',{json.dumps(json.dumps(setup))});localStorage.setItem('parkDay:hollywood-studios',JSON.stringify({{date:'{now[:10]}',askedOn:'{now[:10]}'}}));localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{now[:10]}',park:'hollywood-studios'}}]}}))}}")
    pg.live=live
    async def rr(rt):
        return await rt.abort() if not live and 'themeparks.wiki' in rt.request.url else await r(rt)
    await pg.route('**/*',rr);await pg.goto(BASE+'hollywood-studios.html'+('' if home else '#map'));await pg.wait_for_function('window.__map');await pg.clock.run_for(1500);await pg.wait_for_timeout(100)
    async def shot(name):
        await pg.evaluate("window.__noDraw=false;__map.req&&__map.req()");await pg.clock.run_for(60);await pg.screenshot(path=f'hs_{name}.png');await pg.evaluate("window.__noDraw=true")
    pg.shot=shot;return pg
DET="(()=>{const m=__map,I=m.PLANINFO,o={};for(const k in I.det){const id=m.CSTOPS[k].id,d=I.det[k];o[id]=[d.arr,d.start,d.end,d.wait,m.CSTOPS[k].id]}return o})()"
BASEP={"v":1,"rides":None,"stay":"elsewhere","arrival":"drive"}
WORDS=r'Universal|Nintendo|Berk|Express Pass|Kilimanjaro|Pandora|safari'
async def plan(b):
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T07:20:00-05:00',BASEP,live=False);ev=pg.evaluate
    d=await ev(DET);n=await ev('__map.STEPS.length-1');nf=await ev("(__map.PLANINFO.nofit||[]).map(k=>__map.CSTOPS[k].id)")
    check(n>=16 and not nf,f'{n} stops planned, left out: {nf}')
    ends=max(v[2] for v in d.values());check(ends<=1320,f'the day ends around the 9 PM close ({ends/60:.1f} h)')
    check(d['fantasmic'][1] in (1110,1200,1290),f"the night show at a listed time ({d['fantasmic'][1]/60:.1f} h)")
    check(d['animation'][1]>=600 and d['animation'][2]<=1110,'the animation exhibit in its own hours')
    check(d['slinky'][1]<600 or d['slinky'][1]>1080 or d['rise'][1]<600,f"a long-line ride early or late (Slinky {d['slinky'][1]/60:.1f}, Rise {d['rise'][1]/60:.1f})")
    t=await ev("document.body.innerText");check(not re.search(WORDS,t) and '$' not in t,'no other park\'s words and no prices on the map screen')
    check(not pg.errs,pg.errs[:2] or 'no script errors');await pg.shot('map_412')
    legs=await ev("__map.LEGS.map(l=>l.m)");check(all(1<x<1400 for x in legs),f'walks between stops {[round(x) for x in legs]}')
    await pg.click('#lyFind');await pg.clock.run_for(600);await pg.shot('find_412');t=await ev("document.body.innerText");check('Restroom' in t or 'Food' in t,'search opens')
async def evening(b):
    pg=await page(b,{'width':375,'height':667},'light','2026-12-30T17:20:00-05:00',dict(BASEP,stay='boardwalk',arrival='walk',extra={"early":True,"late":True}));ev=pg.evaluate
    h=await ev('__map.HOURS.close');check(h==1380,f'evening hours to 11 PM for a deluxe stay ({h})')
    d=await ev(DET);check(all(k not in d or d[k][1]<=1110 for k in ('animation','presents')),f"exhibits that closed are not planned ({({k:d[k] for k in ('animation','presents') if k in d})}")
    await pg.shot('evening_375');await ev("__map.openSetup()");await pg.clock.run_for(500);await pg.shot('myday_375');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def top(b):
    # before the visit: three return times, only one of them a top ride; then the page says so and does not offer a second one
    pg=await page(b,{'width':390,'height':844},'dark','2026-12-30T07:20:00-05:00',dict(BASEP,**{"pass":{"on":["multi","single"],"at":{}}}));ev=pg.evaluate
    now=await ev('__map.PLANINFO.book.now');tops=[k for k in now if k in ('slinky','railway','falcon','rnrc')];multi=[k for k in now if k!='rise']
    check(len(tops)==1 and len(multi)==3 and 'rise' not in now,f'book first: one top ride and two others ({now})')
    await ev("__map.openSetup()");await pg.clock.run_for(400);await pg.click('#setupBody [data-go="lines"]');await pg.clock.run_for(400)
    t=await ev("document.getElementById('setupBody').innerText");check('$' not in t and not re.search(WORDS,t),'no prices and no other park\'s words on the passes page');check('top ride' in t,'the page names the top ride rule');await pg.shot('passes_390')
    check(not pg.errs,pg.errs[:2] or 'no script errors')
async def live(b):
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T12:20:00-05:00',dict(BASEP,**{"pass":{"on":["multi","single"],"at":{}}}));ev=pg.evaluate
    m=await ev("__map.STEPS.map(s=>s.short+' | '+s.meta)");check(any(re.search('Show at (1:15|3:00|4:30)',x) for x in m),[x for x in m if 'tunt' in x])
    check(any(re.search('Show at (7:30|9:00)',x) for x in m),'the night show at the feed\'s time')
    st=await ev("(()=>{const m=__map,o={};for(const k in m.PLANINFO.st)o[m.CSTOPS[k].id]=m.PLANINFO.st[k];return o})()");d=await ev(DET);b_=await ev('__map.PLANINFO.book')
    w={k:((st.get(k) or {}).get('base') or {}).get('w') for k in ('rnrc','startours','railway','rise')};check(w=={'rnrc':65,'startours':15,'railway':45,'rise':80},f'waits found by the names in the feed {w}')
    L=await ev("Object.values(__map.LIVE.map).map(v=>(v.queue&&v.queue.STANDBY||{}).waitTime)");check(55 in L,'Tower of Terror found under its feed name')
    check('rise' not in b_['now'],f"no Single Pass left today: Rise stays in the regular line ({b_})")
    check(not pg.errs,pg.errs[:2] or 'no script errors')
async def premier(b):
    pg=await page(b,{'width':844,'height':390},'dark','2026-12-30T07:20:00-05:00',dict(BASEP,**{"pass":{"on":["premier"],"at":{}}}));ev=pg.evaluate
    n=await ev("__map.STEPS.filter(s=>/Premier Pass/.test(s.meta+s.badge)).length");check(n>=8,f'Premier Pass on the covered rides ({n})');await pg.shot('premier_landscape')
    await pg.click('#lyHome');await pg.clock.run_for(900);await pg.shot('home_landscape')
    ov=await ev("document.documentElement.scrollWidth-innerWidth");check(ov<=0,'no sideways scroll');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def look(b):
    pg=await page(b,{'width':390,'height':844},'light','2026-12-28T12:00:00-05:00',BASEP,home=True);ev=pg.evaluate
    await pg.shot('home_390');await pg.click('#hPeek');await pg.clock.run_for(600);await pg.shot('peek_390');await pg.click('#hPage [data-peek="hollywood-studios"]');await pg.clock.run_for(2500);await pg.shot('preview_390');check(not pg.errs,pg.errs[:2] or 'no script errors')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t),'preview has no other park\'s words')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        res=await asyncio.gather(*[f(b) for f in (plan,live,evening,top,premier,look) if not os.environ.get('ONLY') or f.__name__ in os.environ['ONLY'].split(',')],return_exceptions=True)
        for x in res:
            if isinstance(x,Exception): check(False,repr(x)[:600])
        await b.close()
if __name__=='__main__':
    asyncio.run(main());sys.exit(0 if ok else 1)
