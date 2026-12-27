# Magic Kingdom's own page: the plan in its opening hours with the fireworks last, the seasonal shows on their dates only, Lightning Lane
# passes, live waits and show times by the feed's names, early entry, the way in across the lagoon (ferry or monorail), preview and the
# screen at phone sizes. Writes mk_*.png. Run from tests/ with the site served at :8765 (or BASE=...). ONLY=plan,live,... runs parts.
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
PK='magic-kingdom'
def T(d,n,*h): return {"name":n,"entityType":"SHOW","status":"OPERATING","showtimes":[{"startTime":d+'T'+x+":00-05:00"} for x in h]}
# names and fields as the feed had them on 2026-12-27
def feed(d): return {"liveData":[W("Seven Dwarfs Mine Train",70),W("Peter Pan's Flight",65),W('"it\'s a small world"',45),W("TRON Lightcycle / Run",85),W("Space Mountain",45),W("Tiana's Bayou Adventure",75),W("Big Thunder Mountain Railroad",65),W("Jingle Cruise",60),
 W("Buzz Lightyear\u2019s Space Ranger Spin",55),W("Haunted Mansion",35),W("Under the Sea - Journey of The Little Mermaid",35),W("Tomorrowland Transit Authority PeopleMover",15),T(d,"Mickey's Magical Friendship Faire",'10:00','11:10','12:50','14:00','16:10'),
 T(d,"Mickey's Once Upon a Christmastime Parade",'12:00','15:00'),T(d,"Disney Starlight: Dream the Night Away",'18:45','21:45'),T(d,"Minnie's Wonderful Christmastime Fireworks",'20:00')]}
def ev_(d,t,a,b,desc=None): return {"date":d,"type":t,"openingTime":d+'T'+a+":00-05:00","closingTime":d+'T'+b+":00-05:00","description":desc}
SCHED={"schedule":[x for d in ('2026-12-28','2026-12-29') for x in (ev_(d,"TICKETED_EVENT","07:30","08:00","Early Entry"),ev_(d,"OPERATING","08:00","23:00"))]}
async def page(b,vp,scheme,now,setup,home=False,live=True,date=None):
    ctx=await b.new_context(viewport={'width':vp[0],'height':vp[1]},device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York')
    pg=await ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)));d=date or now[:10]
    await pg.clock.install(time=datetime.datetime.fromisoformat(now));await pg.add_init_script(NODRAW);await pg.add_init_script(FITOFF)
    await pg.add_init_script(f"if(!localStorage.getItem('parkVisits')){{localStorage.setItem('parkSetup:{PK}',{json.dumps(json.dumps(setup))});localStorage.setItem('parkDay:{PK}',JSON.stringify({{date:'{d}',askedOn:'{now[:10]}'}}));localStorage.setItem('parkVisitsSeeded','1');localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{d}',park:'{PK}'}}]}}))}}")
    async def rr(rt):
        u=rt.request.url
        if 'themeparks.wiki' in u:
            if not live: return await rt.abort()
            return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(feed(now[:10]) if u.endswith('/live') else SCHED if '2026/12' in u else {"schedule":[]}),headers={'access-control-allow-origin':'*'})
        return await rt.abort() if 'weather.gov' in u else await route(rt)
    await pg.route('**/*',rr);await pg.goto(BASE+PK+'.html'+('' if home else '#map'));await pg.wait_for_function('window.__map');await pg.clock.run_for(1500);await pg.wait_for_timeout(100)
    async def shot(name):
        await pg.evaluate("window.__noDraw=false;__map.req&&__map.req()");await pg.clock.run_for(60);await pg.screenshot(path=f'mk_{name}.png');await pg.evaluate("window.__noDraw=true")
    pg.shot=shot;return pg
DET="(()=>{const m=__map,I=m.PLANINFO,o={};for(const k in I.det){const id=m.CSTOPS[k].id,d=I.det[k];o[id]=[d.arr,d.start,d.end,d.wait]}return o})()"
BASEP={"v":1,"rides":None,"stay":"elsewhere","arrival":"drive"}
WORDS=r'Nintendo|Berk\b|Express Pass|Kilimanjaro|Pandora|safari|Skyliner|Slinky|Universal'
FIRE=('xmasfire','skyfire','fireworks')
async def plan(b):   # three kinds of date: Christmas season, New Year's Eve, a plain winter day
    for i,(d,fire,gone,par) in enumerate((('2026-12-28','xmasfire',('skyfire','fireworks','parade'),'xmasparade'),('2026-12-31','skyfire',('xmasfire','fireworks','xmasparade'),'parade'),('2027-01-20','fireworks',('xmasfire','skyfire','xmasparade'),'parade'))):
        pg=await page(b,(412,915),'dark','2026-12-27T20:00:00-05:00',BASEP,live=False,date=d);ev=pg.evaluate
        q=await ev(DET);n=await ev('__map.STEPS.length-1');nf=await ev("(__map.PLANINFO.nofit||[]).map(k=>__map.CSTOPS[k].id)");close=await ev('__map.HOURS.close');ids=await ev("__map.STOPS.map(s=>s.id)")
        check(n>=15 and len(nf)<=6,f'{d}: {n} stops planned, left out: {nf}');check(fire in ids and par in ids and not any(g in ids for g in gone),f'{d}: {fire} and {par}, none of {gone}')
        ends=max(v[2] for k,v in q.items() if k not in FIRE+('starlight',));check(ends<=close,f'{d}: everything else ends before the {close/60:.1f} h close ({ends/60:.1f} h)')
        check(fire not in nf,f'{d}: the fireworks are never the stop left out');legs=await ev("__map.LEGS.map(l=>l.m)");check(all(1<x<1500 for x in legs[1:]),f'{d}: walks {[round(x) for x in legs]}')
        t=await ev("document.body.innerText");check(not re.search(WORDS,t) and '$' not in t,'no other park\'s words and no prices on the map screen')
        await ev("__map.openSetup()");await pg.clock.run_for(500);await pg.click('[data-go="rides"]');await pg.clock.run_for(400);t=await pg.inner_text('#setupBody');N={'xmasfire':"Minnie's Wonderful",'skyfire':'Fantasy In The Sky','fireworks':'Happily Ever After','parade':'Festival of Fantasy','xmasparade':'Once Upon a Christmastime'}
        check(N[fire] in t and N[par] in t and not any(N[g] in t for g in gone),f'{d}: the list to pick from has only that day\'s shows')
        await ev(f"[...document.querySelectorAll('#setupBody *')].filter(e=>e.textContent.includes({json.dumps(N[fire])})).pop().scrollIntoView({{block:'center'}})");await pg.shot('pick_'+d)
        check(not pg.errs,pg.errs[:2] or 'no script errors');await pg.context.close()
async def passes(b):
    pg=await page(b,(390,844),'dark','2026-12-27T20:00:00-05:00',dict(BASEP,**{"pass":{"on":["multi","single"],"at":{}}}),live=False,date='2026-12-28');ev=pg.evaluate
    m=await ev("Object.fromEntries(__map.STEPS.map((s,k)=>[__map.STOPS[k].id,s.badge+' | '+s.meta]))");await pg.shot('passes_map');await ev("__map.openSetup()");await pg.clock.run_for(500);await pg.click('[data-go="lines"]');await pg.clock.run_for(400);t=await pg.inner_text('#setupBody')
    check(all(x in t for x in ('Multi Pass','Single Pass','Premier Pass')) and '$' not in t and not re.search(WORDS,t),'the three passes, no prices');await pg.shot('passes_390');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def early(b):
    pg=await page(b,(375,667),'light','2026-12-28T06:50:00-05:00',dict(BASEP,stay='disney',arrival='monorail',extra={"early":True}));ev=pg.evaluate
    h=await ev('[__map.HOURS.open,__map.HOURS.close]');check(h[1]==1380,f'open until 11 PM by the feed ({h})');d=await ev(DET);first=min(v[1] for v in d.values());check(first<=500,f'first stop {first/60:.2f} h');await pg.shot('early_375')
    check(not pg.errs,pg.errs[:2] or 'no script errors')
async def live(b):
    pg=await page(b,(412,915),'dark','2026-12-28T12:20:00-05:00',BASEP);ev=pg.evaluate
    m=await ev("Object.fromEntries(__map.STEPS.map((s,k)=>[__map.STOPS[k].id,s.meta]))")
    check('Show at 8:00' in m['xmasfire'],f"the fireworks at the feed's time ({m['xmasfire']})");check('Show at 3:00' in m['xmasparade'],f"the parade at the feed's next time ({m['xmasparade']})");check(re.search("Show at (6:45|9:45)|Doesn't fit",m['starlight']),m['starlight'])
    st=await ev("(()=>{const m=__map,o={};for(const k in m.PLANINFO.st)o[m.CSTOPS[k].id]=m.PLANINFO.st[k];return o})()")
    w={k:((st.get(k) or {}).get('base') or {}).get('w') for k in ('minetrain','peterpan','smallworld','tron','space','tiana','bigthunder','jungle','buzz','undersea')};check(w=={'minetrain':70,'peterpan':65,'smallworld':45,'tron':85,'space':45,'tiana':75,'bigthunder':65,'jungle':60,'buzz':55,'undersea':35},f'waits found by the names in the feed {w}')
    await ev("(()=>{const k=__map.STOPS.findIndex(s=>s.id==='xmasfire');__map.pick(k)})()");await pg.clock.run_for(700);await pg.shot('fireworks_412');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def move(b):   # a visit moved from the Christmas season to a plain day trades its shows; a day the park closes early has none
    pg=await page(b,(412,915),'dark','2026-12-27T20:00:00-05:00',BASEP,live=False,date='2026-12-28');ev=pg.evaluate;ids="__map.STOPS.map(s=>s.id)"
    check('xmasfire' in await ev(ids),'December 28: the Christmas fireworks')
    for d,a,z in (('2027-01-20','fireworks','xmasfire'),('2027-01-26','parade','fireworks'),('2026-12-30','skyfire','fireworks')):
        await ev(f"__map.openDay('{d}')");await pg.clock.run_for(900);l=await ev(ids);check(a in l and z not in l and True,f'{d}: {a}, no {z}')
    check(not pg.errs,pg.errs[:2] or 'no script errors')
    pg=await page(b,(412,915),'dark','2026-12-27T20:00:00-05:00',BASEP,live=False,date='2026-12-30');await pg.click('#lyFind');await pg.clock.run_for(300);await pg.fill('#find input','fireworks');await pg.clock.run_for(300);t=await pg.inner_text('#find');check('Fantasy In The Sky' in t and "Minnie's Wonderful" not in t,'Find lists only the fireworks of that day');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def wide(b):
    pg=await page(b,(844,390),'dark','2026-12-28T08:20:00-05:00',BASEP);ev=pg.evaluate;await pg.shot('map_landscape');await pg.click('#lyHome');await pg.clock.run_for(900);await pg.shot('home_landscape')
    ov=await ev("document.documentElement.scrollWidth-innerWidth");check(ov<=0,'no sideways scroll');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def look(b):
    pg=await page(b,(390,844),'light','2026-12-28T12:00:00-05:00',BASEP,home=True);ev=pg.evaluate
    await pg.shot('home_390');await pg.click('#hPeek');await pg.clock.run_for(600);t=await pg.inner_text('#hPage');check('Magic Kingdom' in t,'in the list of parks');await pg.shot('peek_390');await pg.click(f'#hPage [data-peek="{PK}"]');await pg.clock.run_for(2500);await pg.shot('preview_390')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t),'preview has no other park\'s words');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def parking(b):   # the car parks and the ticket center across the lagoon, the crossing drawn dashed, the time with ferry or monorail
    pg=await page(b,(412,915),'dark','2026-12-28T07:20:00-05:00',BASEP);ev=pg.evaluate
    L=await ev("__map.PACK.parking.lots.map(l=>l.n)");check(len(L)>=8 and all(L),f'{len(L)} car parks {L}')

    P="(()=>{const p=__map.activePaths()[0];let m=0;for(let i=1;i<p.length;i++)m+=Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]);return [p[0],p[p.length-1],m]})()"
    p0=await ev(P);t=await ev("__map.STEPS[0].meta");check(p0[0][1]>2000 and p0[1][1]<1000 and 1500<p0[2]<3500,f'the way in starts at the ticket center and crosses the lagoon ({p0})');m=re.search(r'About (\d+) min',t);check(m and 15<=int(m[1])<=40 and '{' not in t,t);await pg.shot('parking_412')
    for n,xy in (('far',(640,2900)),('near',(700,2400))):
        await ev(f"q=>localStorage.setItem('parkCar:{PK}:2026-12-28',JSON.stringify({{x:q[0],y:q[1],t:Date.now()}}))",list(xy));await pg.reload();await pg.wait_for_function('window.__map');await pg.clock.run_for(1500);await pg.wait_for_timeout(2000);await pg.clock.run_for(500)
        q=await ev(P);check(((q[0][0]-xy[0])**2+(q[0][1]-xy[1])**2)**.5<3 and q[2]>p0[2],f'{n} car: the line runs from it to the gate ({q[2]:.0f} m)');await pg.shot('parking_car_'+n)
    check(not pg.errs,pg.errs[:2] or 'no script errors')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        F=[f for f in (plan,live,passes,early,move,wide,look,parking) if not os.environ.get('ONLY') or f.__name__ in os.environ['ONLY'].split(',')]
        for i in range(0,len(F),4):
            for x in await asyncio.gather(*[f(b) for f in F[i:i+4]],return_exceptions=True):
                if isinstance(x,Exception): check(False,repr(x)[:600])
        await b.close()
if __name__=='__main__':
    asyncio.run(main());print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
