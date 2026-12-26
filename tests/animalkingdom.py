# Animal Kingdom's own page: the plan in its opening hours, live waits by name, shows, closed trails after dark, Premier Pass,
# search, preview, one-tap rows and the screen at phone sizes (412 dark, 375 light, 390, landscape). Writes ak_*.png.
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
# names and fields as the feed had them on 2026-12-22
LIVE={"liveData":[W("Avatar Flight of Passage",85,queue=lane(85,key="PAID_RETURN_TIME")),W("Na'vi River Journey",55,queue=lane(55,"14:30")),W("Kilimanjaro Safaris",45,queue=lane(45,"13:15"),operatingHours=[{"type":"Operating","startTime":D+"08:00:00-05:00","endTime":D+"16:45:00-05:00"}]),
 W("Expedition Everest - Legend of the Forbidden Mountain",30),W("Kali River Rapids",20),W("Zootopia: Better Zoogether!",10),W("Wildlife Express Train",5),
 {"name":"Festival of the Lion King","entityType":"SHOW","status":"OPERATING","showtimes":[{"startTime":D+h+":00-05:00"} for h in("11:00","13:00","15:00","17:00")]}]}
ev_=lambda t,a,b,d=None,**k: dict({"date":"2026-12-30","type":t,"openingTime":D+a+":00-05:00","closingTime":D+b+":00-05:00","description":d},**k)
buy=lambda n,c,on=True: {"name":n,"available":on,"price":{"amount":c,"currency":"USD"}}
SCHED={"schedule":[ev_("TICKETED_EVENT","07:30","08:00","Early Entry"),ev_("OPERATING","08:00","20:00",purchases=[buy("Lightning Lane for Avatar Flight of Passage",2000),buy("Lightning Lane Multi Pass",3500)]),ev_("TICKETED_EVENT","20:00","22:00","Extended Evening")]}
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
    await pg.add_init_script(f"if(!localStorage.getItem('parkSetup:animal-kingdom')){{localStorage.setItem('parkSetup:animal-kingdom',{json.dumps(json.dumps(setup))});localStorage.setItem('parkDay:animal-kingdom',JSON.stringify({{date:'{now[:10]}',askedOn:'{now[:10]}'}}));localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{now[:10]}',park:'animal-kingdom'}}]}}))}}")
    pg.live=live
    async def rr(rt):
        return await rt.abort() if not live and 'themeparks.wiki' in rt.request.url else await r(rt)
    await pg.route('**/*',rr);await pg.goto(BASE+'animal-kingdom.html'+('' if home else '#map'));await pg.wait_for_function('window.__map');await pg.clock.run_for(1500);await pg.wait_for_timeout(100)
    async def shot(name):
        await pg.evaluate("window.__noDraw=false;__map.req&&__map.req()");await pg.clock.run_for(60);await pg.screenshot(path=f'ak_{name}.png');await pg.evaluate("window.__noDraw=true")
    pg.shot=shot;return pg
DET="(()=>{const m=__map,I=m.PLANINFO,o={};for(const k in I.det){const id=m.CSTOPS[k].id,d=I.det[k];o[id]=[d.arr,d.start,d.end,d.wait,m.CSTOPS[k].id]}return o})()"
BASEP={"v":1,"rides":None,"stay":"elsewhere","arrival":"drive"}
async def plan(b):
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T07:20:00-05:00',BASEP,live=False);ev=pg.evaluate
    d=await ev(DET);n=await ev('__map.STEPS.length-1');check(n==13,f'13 stops planned ({n})')
    ends=max(v[2] for v in d.values());check(ends<=1200,f'done by the 8 PM close ({ends/60:.1f} h)')
    check(d['fop'][1]<540 or d['fop'][1]>1020,f"Flight of Passage early or late ({d['fop'][1]/60:.1f} h)")
    check(d['gorilla'][1]>=495 and d['train'][1]>=510 and d['maharajah'][1]>=525,'trails from their opening times')
    check(d['train'][1]<=870 and max(d['gorilla'][1],d['maharajah'][1])<=992 and d['safari'][1]<=1006,'last train, trails and safaris before they close')
    t=await ev("document.body.innerText");check(not re.search(r'Universal|Nintendo|Berk|Express',t),'no other park\'s words on the map screen')
    check(not pg.errs,pg.errs[:2] or 'no script errors');await pg.shot('map_412')
    await pg.click('#lyFind');await pg.clock.run_for(600);await pg.shot('find_412');t=await ev("document.body.innerText");check('Starbucks' in t or 'Restroom' in t or 'Food' in t,'search opens')
    # every pick has a stop on the drawn paths: no leg is a straight jump
    legs=await ev("__map.LEGS.map(l=>l.m)");check(all(1<x<1400 for x in legs),f'walks between stops {[round(x) for x in legs]}')
async def evening(b):
    pg=await page(b,{'width':375,'height':667},'light','2026-12-30T17:20:00-05:00',dict(BASEP,stay='lodge',arrival='bus',extra={"early":True,"late":True}));ev=pg.evaluate
    d=await ev(DET);h=await ev('__map.HOURS.close');nf=await ev("(__map.PLANINFO.nofit||[]).map(k=>__map.CSTOPS[k].id)")
    check(h==1320,f'evening hours to 10 PM for a deluxe stay ({h})')
    check('gorilla' not in d or d['gorilla'][1]<=992 or 'gorilla' in nf,f'trails that closed at dark are not planned ({nf})')
    await pg.shot('evening_375');await ev("__map.openSetup()");await pg.clock.run_for(500);await pg.shot('myday_375');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def live(b):
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T12:20:00-05:00',dict(BASEP,**{"pass":{"on":["multi","single"],"at":{}}}));ev=pg.evaluate
    m=await ev("__map.STEPS.map(s=>s.short+' | '+s.meta)");check(any('Lion King' in x and re.search('Show at (1|3|5):00',x) for x in m),[x for x in m if 'Lion' in x])
    L=await ev("(()=>{const m=__map.LIVE.map,o={};for(const k in m)o[k]=(m[k].queue&&m[k].queue.STANDBY||{}).waitTime;return o})()");check(L.get('expedition everest')==30 and L.get('rafiki s planet watch by train')==5,'waits found where the feed uses a longer name')
    st=await ev("(()=>{const m=__map,o={};for(const k in m.PLANINFO.st)o[m.CSTOPS[k].id]=m.PLANINFO.st[k];return o})()");d=await ev(DET);b_=await ev('__map.PLANINFO.book')
    check('fop' not in b_['now'] and st['fop'].get('base',{}).get('w')==85,f"no return times left: Flight of Passage stays in the regular line ({b_})")
    check('safari' in b_['now'] and d['safari'][1]>=795,'a pass is planned no earlier than the next return time on sale')
    check(st['safari'].get('until')==1005,'last safari from the feed')
    await ev("__map.openSetup()");await pg.clock.run_for(400);await pg.click('#setupBody [data-go="lines"]');await pg.clock.run_for(400);t=await ev("document.getElementById('setupBody').innerText")
    check('$' not in t and 'a person' not in t,'no prices on the passes page');check('none left for this day' in t,'Premier Pass not on sale that day');check('Next return 1:15 PM' in t and 'None left today' in t,'next return times');await pg.shot('passes_live_412')
    check(not pg.errs,pg.errs[:2] or 'no script errors')
async def premier(b):
    pg=await page(b,{'width':844,'height':390},'dark','2026-12-30T07:20:00-05:00',dict(BASEP,**{"pass":{"on":["premier"],"at":{}}}));ev=pg.evaluate
    d=await ev(DET);n=await ev("__map.STEPS.filter(s=>/Premier Pass/.test(s.meta+s.badge)).length");check(n>=6,f'Premier Pass on the covered rides ({n})')
    check(max(v[2] for v in d.values())<16.5*60,f"the day ends sooner ({max(v[2] for v in d.values())/60:.1f} h)");await pg.shot('premier_landscape')
    await pg.click('#lyHome');await pg.clock.run_for(900);await pg.shot('home_landscape')
    ov=await ev("document.documentElement.scrollWidth-innerWidth");check(ov<=0,'no sideways scroll');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def look(b):
    pg=await page(b,{'width':390,'height':844},'light','2026-12-28T12:00:00-05:00',BASEP,home=True);ev=pg.evaluate
    await pg.shot('home_390');await ev("__map.preview?1:0")
    await pg.click('#hPeek');await pg.clock.run_for(600);await pg.click('#hPage [data-peek="animal-kingdom"]');await pg.clock.run_for(2500);await pg.shot('preview_390');check(not pg.errs,pg.errs[:2] or 'no script errors')
    t=await ev("document.body.innerText");check(not re.search(r'Universal Orlando|Nintendo|Berk',t),'preview has no other park\'s words')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        res=[]
        for f in (plan,live,evening,premier,look):
            res+=await asyncio.gather(f(b),return_exceptions=True)
        for x in res:
            if isinstance(x,Exception): check(False,repr(x)[:600])
        await b.close()
if __name__=='__main__':
    asyncio.run(main());sys.exit(0 if ok else 1)
