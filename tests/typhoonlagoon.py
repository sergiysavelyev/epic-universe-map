# Typhoon Lagoon's own page: a water park day in its opening hours round a wave pool and up a hill (terrain.json), live waits by the feed's names,
# the lockers and other words found by search, the closed season (Home, adding a visit, My day), a slide shut on its own, the notes for cold days
# and storm months, a day that goes on at EPCOT without a direct bus, stops, boat and water coaster at their heights, preview and phone sizes.
# Writes tl_*.png. Run from tests/ with the site served at :8765 (or BASE=...).
import asyncio,datetime,json,os,re,sys
from helpers import route,FITOFF
from twoparks import NODRAW
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/');ID='typhoon-lagoon';US='epcot'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
def W(n,m,s="OPERATING"): return {"name":n,"entityType":"ATTRACTION","status":s,"queue":{"STANDBY":{"waitTime":m}}}
D='2027-02-10T'
# names as the feed had them on 2026-12-30
LIVE={"liveData":[W("Crush 'n' Gusher",35),W("Miss Adventure Falls",25),W("Humunga Kowabunga",20),W("Storm Slides",10),W("Keelhaul Falls",5),W("Gangplank Falls",15),W("Mayday Falls",None,"CLOSED"),W("Castaway Creek",None),W("Typhoon Lagoon Surf Pool",None)]}
WANT={'crush':35,'missadventure':25,'humunga':20,'storm':10,'keelhaul':5,'gangplank':15}
def days(a,n):
    for i in range(n):
        d=(datetime.date.fromisoformat(a)+datetime.timedelta(i)).isoformat();yield {"date":d,"type":"OPERATING","openingTime":d+"T10:00:00-05:00","closingTime":d+"T17:00:00-05:00"}
SCHED={"schedule":[*days('2027-01-27',33)]}
def hourly(day,f):   # a forecast for the day: f = degrees Fahrenheit at its warmest
    H=[dict(startTime=f'{day}T{h:02}:00:00-05:00',endTime=f'{day}T{h+1:02}:00:00-05:00',probabilityOfPrecipitation=dict(value=0),shortForecast='Sunny',temperature=f-abs(h-14),temperatureUnit='F') for h in range(7,20)]
    return json.dumps({'t':0,'periods':H})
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
        o=LIVE if u.endswith('/live') else SCHED if '/schedule' in u else {"schedule":[]}
        await rt.fulfill(status=200,content_type='application/json',body=json.dumps(o),headers={'access-control-allow-origin':'*'})
    await pg.route('**/*',rr);await pg.goto(BASE+('index' if pid=='epic-universe' else pid)+'.html'+('' if home else '#map'));await pg.wait_for_function('window.__map');await pg.clock.run_for(1500);await pg.wait_for_timeout(100)
    async def shot(name):
        await pg.evaluate("window.__noDraw=false;__map.req&&__map.req()");await pg.clock.run_for(60);await pg.screenshot(path=f'tl_{name}.png');await pg.evaluate("window.__noDraw=true")
    pg.shot=shot;return pg
def done(pg): check(not pg.errs,pg.errs[:2] or 'no script errors')
DET="(()=>{const m=__map,I=m.PLANINFO,o={};for(const k in I.det){const d=I.det[k];o[m.CSTOPS[k].id]=[d.arr,d.start,d.end]}return o})()"
BASEP={"v":1,"rides":None,"stay":"elsewhere","arrival":"drive"}
WORDS=r'Volcano|Krakatau|Blizzard|Gushmore|Nintendo|Berk\b|Lightning Lane|Multi Pass|Kilimanjaro|Pandora|safari|Skyliner|Slinky|Gringotts|Hagrid|Hogwarts|Grinch|TapuTapu'
NOW='2027-02-10T09:10:00-05:00'
async def plan(b):
    pg=await page(b,{'width':412,'height':915},'dark',NOW,BASEP,live=False);ev=pg.evaluate
    d=await ev(DET);n=await ev('__map.STEPS.length-1');nf=await ev("(__map.PLANINFO.nofit||[]).map(k=>__map.CSTOPS[k].id)");close=await ev('__map.HOURS.close')
    check(7<=n<=12 and len(nf)<=n*.4,f'{n} stops planned, left out: {nf}');ends=max(v[2] for k,v in d.items() if k not in nf);check(ends<=close+15,f'the day ends by the {close/60:.0f} h close ({ends/60:.1f} h)')
    check({'crush','missadventure','humunga','creek','surf'}<=set(d) and 'mayday' not in d,f'the top slides, the river and the wave pool are in the day {list(d)}')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t) and '$' not in t,"no other park's words and no prices on the map screen")
    legs=await ev("__map.LEGS.map(l=>l.m)");check(all(0<x<900 for x in legs),f'walks between stops {[round(x) for x in legs]}');await pg.shot('map_412')
    await pg.click('#lyFind');await pg.clock.run_for(600)
    for q,want,k in (('locker','Lockers',2),('hot dog','Surf Doggies',1),('fish',"Typhoon Tilly's",1),('restroom','Restroom',1)):
        await pg.fill('#find input',q);await pg.clock.run_for(400);t=await pg.inner_text('#find');check(t.count(want)>=k,f'search finds {q} ({t.count(want)}: {t[:90]!r})')
        if q=='locker': await pg.shot('find_412')
    done(pg)
async def cold(b):   # cold days, by the forecast high; without a forecast the season's note; nothing on a warm day or in summer
    for day,f,want in (('2027-02-10',58,'high near 58°F'),('2027-02-10',68,'high near 68°F'),('2027-02-10',78,None),('2027-02-24',None,'On cool days the park may stay closed'),('2027-07-14',None,None)):
        more={} if f is None else {'wx:'+ID:hourly(day,f).replace('"t": 0','"t": %d'%(datetime.datetime.fromisoformat(day+'T09:00:00-05:00').timestamp()*1000))}
        pg=await page(b,{'width':412,'height':915},'dark',day+'T09:10:00-05:00',BASEP,live=False,more=more);await pg.clock.run_for(1500)
        await pg.evaluate("__map.openSetup()");await pg.clock.run_for(500);t=await pg.inner_text('#setup')
        check(want in t if want else not re.search('high near|On cool days',t),f'{day}, {f}: cold-day note {want!r}');check(('afternoons often bring storms' in t)==(day[5:7]=='07'),f'{day}: the storm note')
        if f==58: await pg.shot('cold_412')
        done(pg)
async def rides(b):
    pg=await page(b,{'width':390,'height':844},'dark',NOW,BASEP,live=False);ev=pg.evaluate
    await ev("__map.openSetup()");await pg.clock.run_for(500);t=await pg.inner_text('#setup');check('$' not in t and not re.search(WORDS,t) and 'Express' not in t,"no prices, line passes or other park's words in My day");await pg.shot('myday_390')
    await pg.click('[data-go="rides"]');await pg.clock.run_for(400);t=await pg.inner_text('#setupBody');check('48 in' in t and 'reopening date' in t and 'Not a strong swimmer' in t,'heights, the closed slide and the swimmer choice are in the ride list');await pg.shot('rides_390');done(pg)
async def live(b):
    pg=await page(b,{'width':412,'height':915},'dark','2027-02-10T12:50:00-05:00',dict(BASEP,rides=[*WANT,'mayday','lunch']));ev=pg.evaluate
    st=await ev("(()=>{const m=__map,o={};for(const k in m.PLANINFO.st)o[m.CSTOPS[k].id]=m.PLANINFO.st[k];return o})()")
    w={k:((st.get(k) or {}).get('base') or {}).get('w') for k in WANT if k in st};check(len(w)>=6 and all(WANT[k]==v for k,v in w.items()),f'waits found by the names in the feed {w}');check(await ev("__map.HOURS.src==='schedule'&&__map.HOURS.close===1020"),"the feed's hours");done(pg)
async def hill(b):   # the hill: stops, ground, the boat on its rock and the water coaster at their heights; the pool side stays flat
    pg=await page(b,{'width':412,'height':915},'dark',NOW,BASEP,live=False);ev=pg.evaluate
    for i in range(60):   # until the model has loaded
        if await ev("!!__map.scene.getObjectByName('R_props')"): break
        await ev("window.__noDraw=false;__map.req()");await pg.clock.run_for(100);await pg.wait_for_timeout(250)
    z=await ev("['humunga','storm','keelhaul','surf','creek'].map(id=>{const s=__map.STOPS.find(s=>s.id===id);return s?+__map.TERRA.at(...s.xy).toFixed(1):null})");check(z[0]>12 and z[1]>9 and 5<z[2]<11 and z[3]<1 and z[4]<1,f'heights of the stops {z}')
    r=await ev("""(()=>{const V=new THREE.Vector3(),o={};__map.scene.traverse(m=>{if(!m.isMesh)return;let n=m.name;for(let a=m.parent;a&&a.name;a=a.parent)n+=' '+a.name;const k=/Mount Mayday|Mount_Mayday/.test(n)?'land':/R_props/.test(n)?'props':/R_crags/.test(n)?'rock':null;if(!k)return;const b=new THREE.Box3().setFromObject(m);o[k]=Math.max(o[k]||0,b.max.y)});return o})()""")
    check(13<r.get('land',0)<17 and 23<r.get('rock',0)<28 and 28<r.get('props',0)<33,f'the hill, the rock on it and the boat on the rock {r}');done(pg)
async def shut(b):   # the whole park closed: said on Home, when a park is picked and in My day, ; a trial plan is still there
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T10:20:00-05:00',BASEP,home=True,visits=[{'date':'2026-12-30','park':ID}]);ev=pg.evaluate
    await pg.clock.run_for(1500);t=await pg.inner_text('#hVis');check('Today · Closed until January 27' in t,f'Home says the park is closed ({t[:80]!r})');await pg.shot('shut_home')
    check(await ev("__map.rideOn('crush')===false&&__map.rideOn(null)===false"),'nothing moves on the map while the park is shut')
    c=await ev("[__map.crowdFor('2026-12-30'),!!__map.crowdFor('2027-02-10')]");check(c==[None,True],f'no crowd guess for closed days {c}')
    await pg.goto('about:blank');await pg.goto(BASE+ID+'.html#map');await pg.wait_for_function('window.__map');await pg.clock.run_for(1200)
    await ev("__map.openSetup()");await pg.clock.run_for(500);t=await pg.inner_text('#setup');check('reopens on January 27, 2027' in t and 'usual hours' in t and 'On cool days' not in t,'My day explains the closing dates and the trial plan');await pg.shot('shut_day')
    q=await page(b,{'width':412,'height':915},'dark','2027-01-05T10:20:00-05:00',BASEP,home=True,visits=[],live=False)
    await q.click('#hAddV');await q.clock.run_for(700);await q.click('#hPage [data-d="2027-01-15"]');await q.clock.run_for(500);t=await q.inner_text(f'#hPage [data-pick="{ID}"]');check('Closed until January 27' in t,f'the park list says {t!r}');await q.shot('shut_pick')
    done(pg);done(q)
async def hop(b):   # the water park first, then on to EPCOT: no bus runs straight there
    day=NOW[:10];vs=[{'date':day,'park':US},{'date':day,'park':ID}];go=json.dumps({'v':1,'days':{day:{'order':[ID,US],'go':{}}}})
    pg=await page(b,{'width':412,'height':915},'dark',NOW,BASEP,live=False,visits=vs,more={'parkHops':go});ev=pg.evaluate
    h=await ev("(()=>{const m=__map,o=m.hopOut();return o&&[o.to,o.by,o.leave,o.arrive]})()");check(h and h[0]==US and h[1]=='rideshare' and h[2]<1020,f'the water park first, then on {h}')
    await ev("(()=>{const k=__map.STOPS.findIndex(s=>s.id==='hop');__map.pick(k)})()");await pg.clock.run_for(500);await pg.shot('hop_412')
    await ev("__map.openSetup()");await pg.clock.run_for(400);await pg.click('[data-go="hop"]');await pg.clock.run_for(300);t=await pg.inner_text('#setupBody');check('Rideshare' in t and 'Drive' in t and 'Disney buses' in t and 'Water parks take a ticket of their own' in t and 'You can hop at any time' not in t and '{' not in t,'the way there and the ticket note');await pg.shot('hopstep_412');done(pg)
async def wide(b):
    pg=await page(b,{'width':844,'height':390},'dark',NOW,BASEP);ev=pg.evaluate;await pg.shot('map_landscape')
    await pg.click('#lyHome');await pg.clock.run_for(900);await pg.shot('home_landscape');ov=await ev("document.documentElement.scrollWidth-innerWidth");check(ov<=0,'no sideways scroll');done(pg)
async def look(b):
    pg=await page(b,{'width':375,'height':667},'light','2027-02-10T12:00:00-05:00',BASEP,home=True,visits=[]);ev=pg.evaluate
    await pg.click('#hPeek');await pg.clock.run_for(600);await pg.shot('peek_375');await pg.click(f'#hPage [data-peek="{ID}"]');await pg.clock.run_for(2500);await pg.shot('preview_375')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t) and '10:00 AM to 5:00 PM' in t,f"preview has no other park's words {re.findall(WORDS,t)[:3]}")
    await ev("ABOUT.open()");await pg.clock.run_for(500);t=await ev("document.body.textContent");check('U.S. Geological Survey' in t,'About credits the survey of the hill');done(pg)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        F=[f for f in (plan,live,rides,cold,shut,hop,hill,wide,look) if not os.environ.get('ONLY') or f.__name__ in os.environ['ONLY'].split(',')]
        for i in range(0,len(F),3):   # three pages at a time, so that a busy machine still opens them in time
            for f,x in zip(F[i:],await asyncio.gather(*[f(b) for f in F[i:i+3]],return_exceptions=True)):
                if isinstance(x,Exception): check(False,f.__name__+' '+repr(x)[:600])
        await b.close()
if __name__=='__main__':
    asyncio.run(main());sys.exit(0 if ok else 1)
