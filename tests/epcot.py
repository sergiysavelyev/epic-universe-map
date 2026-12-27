# EPCOT's own page: the plan in its opening hours with the lake show last, one top ride before the first pass is used, Single Pass,
# arriving at the International Gateway, live waits by name, show times, early entry and evening hours, Premier Pass, preview and the
# screen at phone sizes. Writes epcot_*.png. Run from tests/ with the site served at :8765 (or BASE=...).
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
# names and fields as the feed had them on 2026-12-26
LIVE={"liveData":[W("Guardians of the Galaxy: Cosmic Rewind",85,queue=lane(85,key="PAID_RETURN_TIME")),W("Test Track",75,queue=lane(75,"18:30")),W("Frozen Ever After",70,queue=lane(70,"19:15")),W("Remy's Ratatouille Adventure",65,queue=lane(65,"20:10")),
 W("Soarin' Across America",50,queue=lane(50,"14:40")),W("Living with the Land – Glimmering Greenhouses",30),W("Journey Into Imagination With Figment",15),W("Mission: SPACE",20),W("Spaceship Earth",25),W("Gran Fiesta Tour Starring The Three Caballeros",10),
 {"name":"Luminous The Symphony of Us","entityType":"SHOW","status":"OPERATING","showtimes":[{"startTime":D+"21:00:00-05:00"}]},
 {"name":"The American Adventure","entityType":"SHOW","status":"OPERATING","showtimes":[{"startTime":D+h+":00-05:00"} for h in("13:15","14:45","16:30","18:30")]}]}
ev_=lambda t,a,b,d=None,**k: dict({"date":"2026-12-30","type":t,"openingTime":D+a+":00-05:00","closingTime":D+b+":00-05:00","description":d},**k)
buy=lambda n,c,on=True: {"name":n,"available":on,"price":{"amount":c,"currency":"USD"}}
SCHED={"schedule":[ev_("TICKETED_EVENT","08:00","08:30","Early Entry"),ev_("OPERATING","08:30","21:00",purchases=[buy("Lightning Lane for Guardians of the Galaxy: Cosmic Rewind",2000),buy("Lightning Lane Multi Pass",3500)]),ev_("TICKETED_EVENT","21:00","23:00","Extended Evening")]}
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
    await pg.add_init_script(f"if(!localStorage.getItem('parkSetup:epcot')){{localStorage.setItem('parkSetup:epcot',{json.dumps(json.dumps(setup))});localStorage.setItem('parkDay:epcot',JSON.stringify({{date:'{now[:10]}',askedOn:'{now[:10]}'}}));localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{now[:10]}',park:'epcot'}}]}}))}}")
    pg.live=live
    async def rr(rt):
        return await rt.abort() if not live and 'themeparks.wiki' in rt.request.url else await r(rt)
    await pg.route('**/*',rr);await pg.goto(BASE+'epcot.html'+('' if home else '#map'));await pg.wait_for_function('window.__map');await pg.clock.run_for(1500);await pg.wait_for_timeout(100)
    async def shot(name):
        await pg.evaluate("window.__noDraw=false;__map.req&&__map.req()");await pg.clock.run_for(60);await pg.screenshot(path=f'epcot_{name}.png');await pg.evaluate("window.__noDraw=true")
    pg.shot=shot;return pg
DET="(()=>{const m=__map,I=m.PLANINFO,o={};for(const k in I.det){const id=m.CSTOPS[k].id,d=I.det[k];o[id]=[d.arr,d.start,d.end,d.wait,m.CSTOPS[k].id]}return o})()"
BASEP={"v":1,"rides":None,"stay":"elsewhere","arrival":"drive"}
WORDS=r'Universal(?! Studios)|Nintendo|Berk|Express Pass|Kilimanjaro|Pandora|safari|Slinky|Toy Story|Hollywood Boulevard'
async def plan(b):
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T07:20:00-05:00',BASEP,live=False);ev=pg.evaluate
    d=await ev(DET);n=await ev('__map.STEPS.length-1');nf=await ev("(__map.PLANINFO.nofit||[]).map(k=>__map.CSTOPS[k].id)")
    check(n>=12 and not nf,f'{n} stops planned, left out: {nf}')
    last=max(d,key=lambda k:d[k][1]);check(last=='luminous' and d['luminous'][1]==1275 and d['luminous'][2]<=1305,f"the lake show comes last, at 9:15 PM (its time through December 30, 2026) ({last}, {d['luminous'][1]/60:.1f} h)")
    check(all(v[2]<=1260 for k,v in d.items() if k!='luminous'),'everything else ends by the 9 PM close')
    check('impressions' not in d or 1140<=d['impressions'][1]<=1245,f"the French film in its evening hours ({d.get('impressions')})")
    check('american' not in d or d['american'][1] in (705,750,795,840,885,930,990,1050,1110,1170),f"the American show at a listed time ({d.get('american')})")
    done=max(v[2] for k,v in d.items() if k!='luminous');check(done<=1210,f'the other stops are done by about 8 PM, with time to find a spot for the show ({done/60:.1f} h)')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t) and '$' not in t,'no other park\'s words and no prices on the map screen')
    check(not pg.errs,pg.errs[:2] or 'no script errors');await pg.shot('map_412')
    legs=await ev("__map.LEGS.map(l=>l.m)");check(all(1<x<1700 for x in legs),f'walks between stops {[round(x) for x in legs]}')
    await pg.click('#lyFind');await pg.clock.run_for(600);await pg.shot('find_412');t=await ev("document.body.innerText");check('Restroom' in t or 'Food' in t,'search opens')
async def evening(b):
    # a deluxe hotel by the back gate: the walk starts at the International Gateway and the day runs to 11 PM
    pg=await page(b,{'width':375,'height':667},'light','2026-12-30T17:20:00-05:00',dict(BASEP,stay='boardwalk',arrival='walk',extra={"early":True,"late":True}));ev=pg.evaluate
    h=await ev('__map.HOURS.close');check(h==1380,f'evening hours to 11 PM for a deluxe stay ({h})')
    d=await ev(DET);check(d and all(v[0]>=1035 for v in d.values()),f'nothing is planned before now ({len(d)} stops)')
    gate=json.load(open('../parks/epcot/park.json',encoding='utf-8'));way=[m for m in gate['arrival']['modes'] if m['id']=='walk'][0]['xy']
    p0=await ev("__map.CSTEPS?__map.CSTEPS[0].xy||[__map.CSTEPS[0].x,__map.CSTEPS[0].y]:null");n0=await ev('JSON.stringify(__map.STEPS[0])');check('Gateway' in n0,f'the day starts at the International Gateway ({n0[:120]}, {way}, {p0})')
    check('luminous' not in d or d['luminous'][1]==1260,'the lake show stays at 9:00 PM on an evening-hours day')
    await pg.shot('evening_375');await ev("__map.openSetup()");await pg.clock.run_for(500);await pg.shot('myday_375');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def top(b):
    # before the visit: three return times, only one of them a top ride; then the page says so and does not offer a second one
    pg=await page(b,{'width':390,'height':844},'dark','2026-12-30T07:20:00-05:00',dict(BASEP,**{"pass":{"on":["multi","single"],"at":{}}}));ev=pg.evaluate
    now=await ev('__map.PLANINFO.book.now');tops=[k for k in now if k in ('testtrack','frozen','remy')];multi=[k for k in now if k!='cosmic']
    check(len(tops)==1 and len(multi)==3 and 'cosmic' not in now,f'book first: one top ride and two others, Single Pass sold out today ({now})')
    await ev("__map.openSetup()");await pg.clock.run_for(400);await pg.click('#setupBody [data-go="lines"]');await pg.clock.run_for(400)
    t=await ev("document.getElementById('setupBody').innerText");check('$' not in t and not re.search(WORDS,t),'no prices and no other park\'s words on the passes page');check('top ride' in t,'the page names the top ride rule');await pg.shot('passes_390')
    check(not pg.errs,pg.errs[:2] or 'no script errors')
async def live(b):
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T12:20:00-05:00',dict(BASEP,**{"pass":{"on":["multi","single"],"at":{}}}));ev=pg.evaluate
    m=await ev("__map.STEPS.map(s=>s.short+' | '+s.meta)");check(any(re.search('Show at (1:15|2:45|4:30|6:30)',x) for x in m) or not any('merican' in x for x in m),[x for x in m if 'merican' in x] or 'the American show is not in the late plan')
    check(any('Show at 9:00' in x for x in m),'the lake show at the feed\'s time')
    st=await ev("(()=>{const m=__map,o={};for(const k in m.PLANINFO.st)o[m.CSTOPS[k].id]=m.PLANINFO.st[k];return o})()");b_=await ev('__map.PLANINFO.book')
    want={'testtrack':75,'frozen':70,'remy':65,'soarin':50,'cosmic':85,'livingland':30,'figment':15};w={k:((st.get(k) or {}).get('base') or {}).get('w') for k in want if k in st and k not in b_['now']};check(len(w)>=5 and all(w[k]==want[k] for k in w),f'waits found by the names in the feed {w}')
    check('cosmic' not in b_['now'],f"no Single Pass left today: Cosmic Rewind stays in the regular line ({b_})")
    check(not pg.errs,pg.errs[:2] or 'no script errors')
async def premier(b):
    pg=await page(b,{'width':844,'height':390},'dark','2026-12-30T07:20:00-05:00',dict(BASEP,**{"pass":{"on":["premier"],"at":{}}}));ev=pg.evaluate
    n=await ev("__map.STEPS.filter(s=>/Premier Pass/.test(s.meta+s.badge)).length");check(n>=7,f'Premier Pass on the covered rides ({n})');await pg.shot('premier_landscape')
    await pg.click('#lyHome');await pg.clock.run_for(900);await pg.shot('home_landscape')
    ov=await ev("document.documentElement.scrollWidth-innerWidth");check(ov<=0,'no sideways scroll');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def look(b):
    pg=await page(b,{'width':390,'height':844},'light','2026-12-28T12:00:00-05:00',BASEP,home=True);ev=pg.evaluate
    await pg.shot('home_390');await pg.click('#hPeek');await pg.clock.run_for(600);await pg.shot('peek_390');await pg.click('#hPage [data-peek="epcot"]');await pg.clock.run_for(2500);await pg.shot('preview_390');check(not pg.errs,pg.errs[:2] or 'no script errors')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t),'preview has no other park\'s words')
async def films(b):
    # two films share the theater in France: one early and in the evening, the other in between (feed of 2026-12-26)
    part=lambda a_,b_:{"type":"OPERATING","startTime":D+a_+":00-05:00","endTime":D+b_+":00-05:00"}
    LIVE["liveData"]+=[{"name":"Impressions de France","entityType":"ATTRACTION","status":"CLOSED","operatingHours":[part("09:00","09:30"),part("19:00","20:45")]},W("Beauty and the Beast Sing-Along",15,operatingHours=[part("10:00","18:30")])]
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T17:40:00-05:00',dict(BASEP,rides=['impressions','singalong','remy','gran']));ev=pg.evaluate
    d=await ev(DET);s=await ev("__map.STEPS.filter(x=>/film/i.test(x.short)).map(x=>[x.short,x.badge,x.meta])")
    check('impressions' in d and 1140<=d['impressions'][1]<=1245,f"the France film waits for its evening hours ({d.get('impressions')})");check('singalong' in d and d['singalong'][1]<1110,f"the sing-along film goes before 6:30 PM ({d.get('singalong')})")
    check(not any(x[1] in ('Closed','Down') for x in s),f'neither film is called closed or down between its hours ({s})')
    gap="((l)=>{const a=l.find(x=>x.id==='impressions')._pc,b=l.find(x=>x.id==='singalong')._pc;return Math.hypot(a[0]-b[0],a[1]-b[1])})"
    await ev("Object.assign(__map.cam,{x:147,y:915,s:5,a:0,t:.6});window.__noDraw=false;__map.req()");await pg.clock.run_for(80);g=await ev(gap+"(__map.STOPS)");check(g>=28,f'on the day map their pins stand side by side ({g:.0f} px)');await pg.shot('films_day')
    await ev("__map.preview(true)");await pg.clock.run_for(900);await ev("Object.assign(__map.cam,{x:147,y:915,s:5,a:0,t:.6});window.__noDraw=false;__map.req()");await pg.clock.run_for(80)
    g=await ev(gap+"(__map.PRE.pins)");check(g>=28,f'and in the preview ({g:.0f} px)');await pg.shot('films_preview')
    xy=await ev("__map.PRE.pins.find(x=>x.id==='impressions')._pc");await pg.mouse.click(xy[0],xy[1]+await ev("document.getElementById('labels')?0:0"));await pg.clock.run_for(400);t=await ev("document.getElementById('popB').innerText")
    check('Impressions' in t and 'opens 7:00 PM' in t and 'min film' in t,f'its card says when it opens ({t!r})');await pg.shot('films_card');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        res=await asyncio.gather(*[f(b) for f in (plan,live,evening,top,premier,look,films) if not os.environ.get('ONLY') or f.__name__ in os.environ['ONLY'].split(',')],return_exceptions=True)
        for x in res:
            if isinstance(x,Exception): check(False,repr(x)[:600])
        await b.close()
if __name__=='__main__':
    asyncio.run(main());sys.exit(0 if ok else 1)
