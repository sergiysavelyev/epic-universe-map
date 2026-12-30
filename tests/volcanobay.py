# Volcano Bay's own page: a water park day in its opening hours, Express only where it is offered, live waits by the feed's names, early entry,
# the lockers and other words found by search, the weeks the whole park is shut (Home, adding a visit, My day), a day that goes on here by
# shuttle, the lit waterfalls after dark, preview and the screen at phone sizes. Writes vb_*.png. Run from tests/ with the site served at
# :8765 (or BASE=...).
import asyncio,datetime,json,os,re,sys
from helpers import route,FITOFF
from twoparks import NODRAW
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/');ID='volcano-bay';US='universal-studios-florida'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
def W(n,m,s="OPERATING"): return {"name":n,"entityType":"ATTRACTION","status":s,"queue":{"STANDBY":{"waitTime":m}}}
D='2027-04-14T'
# names as the feed had them on 2026-12-29
LIVE={"liveData":[W("Krakatau Aqua Coaster",75),W("Ko'okiri Body Plunge",50),W("Kala & Tai Nui Serpentine Body Slides",45),W("Punga Racers",20),W("Honu of Honu ika Moana",35),W("ika Moana of Honu ika Moana",25),W("Maku of Maku Puihi Round Raft Rides™",30),W("Puihi of Maku Puihi Round Raft Rides™",40),W("Taniwha Tubes™",15),W("Ohyah of Ohyah & Ohno Drop Slides",10),W("Ohno of Ohyah & Ohno Drop Slides",5)]}
WANT={'krakatau':75,'kookiri':50,'kala':45,'punga':20,'honu':35,'ikamoana':25,'maku':30,'puihi':40,'taniwha':15,'ohyah':10,'ohno':5}
ev_=lambda t,a,b,d=None: {"date":"2027-04-14","type":t,"openingTime":D+a+":00-04:00","closingTime":D+b+":00-04:00","description":d}
SCHED={"schedule":[ev_("EXTRA_HOURS","09:30","10:00","Early Entry"),ev_("OPERATING","10:00","18:00")]}
async def page(b,vp,scheme,now,setup,home=False,live=True,mode='standby',visits=None,pid=ID,more=None):
    ctx=await b.new_context(viewport=vp,device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York')
    pg=await ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)));day=now[:10]
    await pg.clock.install(time=datetime.datetime.fromisoformat(now));await pg.add_init_script(NODRAW);await pg.add_init_script(FITOFF)
    keep={'parkSetup:'+pid:json.dumps(setup),'parkDay:'+pid:json.dumps({'date':day,'askedOn':day}),'parkVisits':json.dumps({'v':1,'visits':visits if visits is not None else [{'date':day,'park':pid}]}),'parkMode:'+pid:mode,**(more or {})}
    await pg.add_init_script("try{if(!localStorage.getItem('parkVisits'))for(const [k,v] of Object.entries(%s))localStorage.setItem(k,v)}catch(e){}"%json.dumps(keep))
    async def rr(rt):
        u=rt.request.url
        if 'weather.gov' in u or 'themeparks.wiki' in u and not live: return await rt.abort()
        if 'themeparks.wiki' not in u: return await route(rt)
        o=LIVE if u.endswith('/live') else SCHED if '/schedule' in u and '2027/04' in u else {"schedule":[]}
        await rt.fulfill(status=200,content_type='application/json',body=json.dumps(o),headers={'access-control-allow-origin':'*'})
    await pg.route('**/*',rr);await pg.goto(BASE+('index' if pid=='epic-universe' else pid)+'.html'+('' if home else '#map'));await pg.wait_for_function('window.__map');await pg.clock.run_for(1500);await pg.wait_for_timeout(100)
    async def shot(name):
        await pg.evaluate("window.__noDraw=false;__map.req&&__map.req()");await pg.clock.run_for(60);await pg.screenshot(path=f'vb_{name}.png');await pg.evaluate("window.__noDraw=true")
    pg.shot=shot;return pg
def done(pg): check(not pg.errs,pg.errs[:2] or 'no script errors')
DET="(()=>{const m=__map,I=m.PLANINFO,o={};for(const k in I.det){const d=I.det[k];o[m.CSTOPS[k].id]=[d.arr,d.start,d.end]}return o})()"
BASEP={"v":1,"rides":None,"stay":"elsewhere","arrival":"drive"}
WORDS=r'Nintendo|Berk\b|Lightning Lane|Multi Pass|Kilimanjaro|Pandora|safari|Skyliner|Slinky|Gringotts|Hagrid|Hogwarts|Grinch|TapuTapu'
NOW='2027-04-14T09:10:00-04:00'
async def plan(b):
    pg=await page(b,{'width':412,'height':915},'dark',NOW,BASEP,live=False);ev=pg.evaluate
    d=await ev(DET);n=await ev('__map.STEPS.length-1');nf=await ev("(__map.PLANINFO.nofit||[]).map(k=>__map.CSTOPS[k].id)");close=await ev('__map.HOURS.close')
    check(12<=n<=16 and len(nf)<=n*.4,f'{n} stops planned, left out: {nf}');ends=max(v[2] for k,v in d.items() if k not in nf);check(ends<=close+15,f'the day ends by the {close/60:.0f} h close ({ends/60:.1f} h)')
    check({'krakatau','kookiri','kala','honu','maku','waturi'}<=set(d),'the top slides and the wave pool are in the day')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t) and '$' not in t,"no other park's words and no prices on the map screen")
    legs=await ev("__map.LEGS.map(l=>l.m)");check(all(0<x<900 for x in legs),f'walks between stops {[round(x) for x in legs]}');await pg.shot('map_412')
    await pg.click('#lyFind');await pg.clock.run_for(600)
    for q,want,k in (('locker','Lockers',4),('taco','Feasting Frog',1),('restroom','Restroom',1)):
        await pg.fill('#find input',q);await pg.clock.run_for(400);t=await pg.inner_text('#find');check(t.count(want)>=k,f'search finds {q} ({t.count(want)}: {t[:90]!r})')
        if q=='locker': await pg.shot('find_412')
    done(pg)
async def summer(b):   # storm season: more slides before the storm hours, and My day says why; none of it in spring
    n={}
    for day in ('2027-07-14','2027-04-14'):
        pg=await page(b,{'width':412,'height':915},'dark',day+'T09:10:00-04:00',BASEP,live=False);ev=pg.evaluate
        d=await ev(DET);n[day]=sum(1 for k,v in d.items() if 840<=v[1]<1080 and k!='lunch')
        await ev("__map.openSetup()");await pg.clock.run_for(500);t=await pg.inner_text('#setup');check(('afternoons often bring storms' in t)==(day[5:7]=='07'),f'{day}: the storm note');done(pg)
    check(n['2027-07-14']<=n['2027-04-14'],f'stops in the storm hours: {n}')
async def express(b):
    pg=await page(b,{'width':390,'height':844},'dark',NOW,BASEP,live=False,mode='express');ev=pg.evaluate
    m=await ev("Object.fromEntries(__map.STEPS.map((s,k)=>[__map.STOPS[k].id,s.badge+'']))");q=[k for k,v in m.items() if v.startswith('Express')]
    check(len(q)>=6 and 'krakatau' in q and not {'kookiri','kala','ohyah','ohno','teawa','waturi'}&set(q),f'Express on the slides that have it ({q})')
    await ev("__map.openSetup()");await pg.clock.run_for(500);t=await pg.inner_text('#setup');check('$' not in t and not re.search(WORDS,t),"no prices and no other park's words in My day");await pg.shot('myday_390')
    await pg.click('[data-go="rides"]');await pg.clock.run_for(400);t=await pg.inner_text('#setupBody');check('48 in' in t and '300 lb' in t and 'Not a strong swimmer' in t,'heights, weight limits and the swimmer choice are in the ride list');await pg.shot('rides_390');done(pg)
async def early(b):
    pg=await page(b,{'width':375,'height':667},'light',NOW,dict(BASEP,stay='cabana',arrival='cabana',extra={"early":True}));ev=pg.evaluate
    d=await ev(DET);k=min(d,key=lambda q:d[q][1]);check(d[k][1]<600 and k in('krakatau','kookiri','honu','ikamoana'),f'early entry starts with {k} at {d[k][1]/60:.2f} h');check(await ev("!__map.HOURS.closed&&__map.HOURS.close===1080"),"the feed's hours");await pg.shot('early_375');done(pg)
async def live(b):
    pg=await page(b,{'width':412,'height':915},'dark','2027-04-14T12:50:00-04:00',BASEP);ev=pg.evaluate
    st=await ev("(()=>{const m=__map,o={};for(const k in m.PLANINFO.st)o[m.CSTOPS[k].id]=m.PLANINFO.st[k];return o})()")
    w={k:((st.get(k) or {}).get('base') or {}).get('w') for k in WANT if k in st};check(len(w)>=10 and all(WANT[k]==v for k,v in w.items()),f'waits found by the names in the feed {w}');done(pg)
async def shut(b):   # the whole park closed: said on Home, when a park is picked and in My day; nothing moves; a trial plan is still there
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T10:20:00-05:00',BASEP,home=True,visits=[{'date':'2026-12-30','park':ID}],live=False);ev=pg.evaluate
    t=await pg.inner_text('#hVis');check('Today · Closed until spring' in t,f'Home says the park is closed ({t[:80]!r})');await pg.shot('shut_home')
    check(await ev("__map.rideOn('maku')===false&&__map.rideOn(null)===false"),'nothing moves on the map while the park is shut')
    c=await ev("[__map.crowdFor('2026-12-30'),!!__map.crowdFor('2027-04-14')]");check(c==[None,True],f'no crowd guess for closed days {c}')
    await pg.goto('about:blank');await pg.goto(BASE+ID+'.html#map');await pg.wait_for_function('window.__map');await pg.clock.run_for(1200)
    await ev("__map.openSetup()");await pg.clock.run_for(500);t=await pg.inner_text('#setup');check('reopen on or before April 1, 2027' in t and 'usual hours' in t,'My day explains the closing dates and the trial plan');await pg.shot('shut_day')
    q=await page(b,{'width':412,'height':915},'dark','2027-03-20T10:20:00-04:00',BASEP,home=True,visits=[],live=False)
    for day,shut_ in (('2027-03-25',True),('2027-04-14',False)):
        await q.goto('about:blank');await q.goto(BASE+ID+'.html');await q.wait_for_function('window.__map');await q.clock.run_for(900);await q.click('#hAddV');await q.clock.run_for(700)
        if not shut_: await q.click('#hPage .mpk');await q.clock.run_for(400);await q.click('#mDrum [data-dm="1"]');await q.clock.run_for(600)
        await q.click(f'#hPage [data-d="{day}"]');await q.clock.run_for(500);t=await q.inner_text(f'#hPage [data-pick="{ID}"]')
        check(('Closed until spring' in t)==shut_,f'{day}: the park list says {t!r}')
        if shut_: await q.shot('shut_pick')
    done(pg);done(q)
async def hop(b):   # Universal Studios first, then the shuttle to the water park
    vs=[{'date':'2027-04-14','park':US},{'date':'2027-04-14','park':ID}];go=json.dumps({'v':1,'days':{'2027-04-14':{'order':[ID,US],'go':{}}}})
    pg=await page(b,{'width':412,'height':915},'dark',NOW,BASEP,live=False,visits=vs,more={'parkHops':go});ev=pg.evaluate
    h=await ev("(()=>{const m=__map,o=m.hopOut();return o&&[o.to,o.by,o.leave,o.arrive]})()");check(h and h[0]==US and h[1]=='shuttle' and h[2]<1080,f'the water park first, then the shuttle {h}')
    await ev("(()=>{const k=__map.STOPS.findIndex(s=>s.id==='hop');__map.pick(k)})()");await pg.clock.run_for(500);await pg.shot('hop_412')
    await ev("__map.openSetup()");await pg.clock.run_for(400);await pg.click('[data-go="hop"]');await pg.clock.run_for(300);t=await pg.inner_text('#setupBody');check('Volcano Bay shuttle' in t and 'include the water park' in t and '{' not in t and 'Your car stays at the CityWalk garage' in t,'the way there, the ticket note and where the car is');await pg.shot('hopstep_412');done(pg)
async def night(b):
    for now,lit in (('2027-04-14T21:15:00-04:00',True),('2027-04-14T13:00:00-04:00',False)):
        pg=await page(b,{'width':412,'height':915},'dark',now,BASEP,live=False);v=None
        for i in range(20):   # the light follows the first frames after the model has loaded
            v=await pg.evaluate("(()=>{let r=null;__map.scene.traverse(o=>{for(let a=o;a;a=a.parent)if(a.name==='R_falls'&&o.isMesh&&o.material.emissive)r=o.material.emissive.b});return r})()")
            if v is not None and (v>.1)==lit: break
            await pg.evaluate("window.__noDraw=false;__map.req()");await pg.clock.run_for(100);await pg.wait_for_timeout(200)
        await pg.evaluate("window.__noDraw=true");check(v is not None and (v>.1)==lit,f'{now[:16]}: light in the waterfalls {v}');done(pg)
async def wide(b):
    pg=await page(b,{'width':844,'height':390},'dark',NOW,BASEP);ev=pg.evaluate;await pg.shot('map_landscape')
    await pg.click('#lyHome');await pg.clock.run_for(900);await pg.shot('home_landscape');ov=await ev("document.documentElement.scrollWidth-innerWidth");check(ov<=0,'no sideways scroll');done(pg)
async def look(b):
    pg=await page(b,{'width':390,'height':844},'light','2026-12-28T12:00:00-05:00',BASEP,home=True);ev=pg.evaluate
    await pg.click('#hPeek');await pg.clock.run_for(600);await pg.shot('peek_390');await pg.click(f'#hPage [data-peek="{ID}"]');await pg.clock.run_for(2500);await pg.shot('preview_390')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t) and 'Closed until spring' in t,"preview has no other park's words and says the park is closed");done(pg)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        F=[f for f in (plan,live,express,early,shut,hop,night,wide,look,summer) if not os.environ.get('ONLY') or f.__name__ in os.environ['ONLY'].split(',')]
        for i in range(0,len(F),3):   # three pages at a time, so that a busy machine still opens them in time
            for f,x in zip(F[i:],await asyncio.gather(*[f(b) for f in F[i:i+3]],return_exceptions=True)):
                if isinstance(x,Exception): check(False,f.__name__+' '+repr(x)[:600])
        await b.close()
if __name__=='__main__':
    asyncio.run(main());sys.exit(0 if ok else 1)
