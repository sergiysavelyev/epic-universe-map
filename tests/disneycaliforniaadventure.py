# Disney California Adventure's own page: a day by land, live waits by the feed's names, shows and closed rides by date, Lightning Lane, search,
# the hotel gate, the walk over from Disneyland Park on one day, its folder in the lists, phone sizes. Writes ca_*.png. Run from tests/ with the site served at :8765 (or BASE=...).
import asyncio,datetime,json,os,re,sys
from helpers import route,FITOFF
from twoparks import NODRAW
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/');ID='disney-california-adventure';DL='disneyland'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
def W(n,m,s="OPERATING",t="ATTRACTION",**k): return {"name":n,"entityType":t,"status":s,"queue":{"STANDBY":{"waitTime":m}} if m is not None else {},**k}
# names as the feed had them on 2026-12-31
WANT={'racers':75,'guardians':50,'webslingers':45,'soarin':40,'incredicoaster':30,'toystory':45,'goofy':20,'mermaid':10,'monsters':15,'mater':20,'palaround':25}
NAMES={'racers':'Radiator Springs Racers','guardians':'Guardians of the Galaxy - Mission: BREAKOUT!','webslingers':'WEB SLINGERS: A Spider-Man Adventure','soarin':'Soarin’ Across America','incredicoaster':'Incredicoaster','toystory':'Toy Story Midway Mania!','goofy':"Goofy's Sky School",'mermaid':"The Little Mermaid - Ariel's Undersea Adventure",'monsters':'Monsters, Inc. Mike & Sulley to the Rescue!','mater':"Mater's Junkyard Jamboree",'palaround':'Pixar Pal-A-Round - Swinging'}
LIVE={"liveData":[*[W(NAMES[k],v) for k,v in WANT.items()],W('Luigi\'s Rollickin\' Roadsters',None,"DOWN"),W('The Amazing Spider-Man!',None,t="SHOW",showtimes=[{"type":"Performance","startTime":"2027-01-12T15:15:00-08:00","endTime":"2027-01-12T15:25:00-08:00"}])]}
SCHED={"schedule":[{"date":f"2027-01-{d:02}","type":"OPERATING","openingTime":f"2027-01-{d:02}T08:00:00-08:00","closingTime":f"2027-01-{d:02}T21:00:00-08:00"} for d in range(5,30)]}
async def page(b,vp,scheme,now,setup,home=False,live=True,mode='standby',visits=None,pid=ID,more=None,tz='America/Los_Angeles'):
    ctx=await b.new_context(viewport=vp,device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id=tz)
    pg=await ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)));day=now[:10]
    await pg.clock.install(time=datetime.datetime.fromisoformat(now));await pg.add_init_script(NODRAW);await pg.add_init_script(FITOFF)
    keep={'parkSetup:'+pid:json.dumps(setup),'parkDay:'+pid:json.dumps({'date':day,'askedOn':day}),'parkVisits':json.dumps({'v':1,'visits':visits if visits is not None else [{'date':day,'park':pid}]}),'parkMode:'+pid:mode,**(more or {})}
    await pg.add_init_script("try{if(!localStorage.getItem('parkVisits'))for(const [k,v] of Object.entries(%s))localStorage.setItem(k,v)}catch(e){}"%json.dumps(keep))
    async def rr(rt):
        u=rt.request.url
        if 'weather.gov' in u or 'themeparks.wiki' in u and not live: return await rt.abort()
        if 'themeparks.wiki' not in u: return await route(rt)
        await rt.fulfill(status=200,content_type='application/json',body=json.dumps(LIVE if u.endswith('/live') else SCHED if '/schedule' in u else {"schedule":[]}),headers={'access-control-allow-origin':'*'})
    await pg.route('**/*',rr);await pg.goto(BASE+('index' if pid=='epic-universe' else pid)+'.html'+('' if home else '#map'));await pg.wait_for_function('window.__map');await pg.clock.run_for(1500);await pg.wait_for_timeout(300)
    async def shot(name):
        await pg.evaluate("window.__noDraw=false;__map.req&&__map.req()");await pg.clock.run_for(60);await pg.screenshot(path=f'ca_{name}.png');await pg.evaluate("window.__noDraw=true")
    pg.shot=shot;return pg
def done(pg): check(not pg.errs,pg.errs[:2] or 'no script errors')
DET="(()=>{const m=__map,I=m.PLANINFO,o={};for(const k in I.det){const d=I.det[k];o[m.CSTOPS[k].id]=[d.arr,d.start,d.end]}return o})()"
BASEP={"v":1,"rides":None,"stay":"elsewhere","arrival":"drive"}
WORDS=r'Orlando|Florida|My Disney Experience|EPCOT|Hollywood|Kilimanjaro|Skyliner|TRON|Volcano|hurricane|Universal\b'
NOW='2027-01-12T07:40:00-08:00'
async def plan(b):
    pg=await page(b,{'width':412,'height':915},'dark',NOW,BASEP,live=False);ev=pg.evaluate
    d=await ev(DET);n=await ev('__map.STEPS.length-1');nf=await ev("(__map.PLANINFO.nofit||[]).map(k=>__map.CSTOPS[k].id)");close=await ev('__map.HOURS.close')
    check(12<=n<=22 and len(nf)<=n*.4,f'{n} stops planned, left out: {nf}');ends=max(v[2] for k,v in d.items() if k not in nf);check(ends<=close+20,f'the day ends by the {close/60:.0f} h close ({ends/60:.1f} h)')
    check({'racers','guardians','webslingers','soarin','incredicoaster','toystory'}<=set(d) and not {'grizzly','worldofcolor','seasonlight'}&set(d),f'the big rides are in the day, the closed raft ride and the lagoon show are not {list(d)}')
    land=await ev("Object.fromEntries(__map.PACK.attractions.map(a=>[a.id,a.land]))");s=[land.get(k) for k in sorted(d,key=lambda k:d[k][1]) if k!='lunch'];sw=sum(a!=b for a,b in zip(s,s[1:]));check(sw<=len(set(s))+5,f'rides of one land are kept together ({sw} changes, {len(set(s))} lands)')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t) and '$' not in t,f"no other park's words and no prices on the map screen {re.findall(WORDS,t)[:3]}")
    legs=await ev("__map.LEGS.map(l=>l.m)");check(all(0<x<1500 for x in legs),f'walks between stops {[round(x) for x in legs]}');await pg.shot('map_412')
    await pg.click('#lyFind');await pg.clock.run_for(600)
    for q,want in (('pretzel','Bayside Brews'),('starbucks','Starbucks'),('restroom','Restroom'),('grizzly','Grizzly River Run'),('pal-a','Pal-A-Round'),('racers','Radiator Springs Racers')):
        await pg.fill('#find input',q);await pg.clock.run_for(400);t=await pg.inner_text('#find');check(want in t,f'search finds {q} ({t[:90]!r})')
    done(pg)
async def live(b):
    pg=await page(b,{'width':412,'height':915},'dark','2027-01-12T08:50:00-08:00',dict(BASEP,rides=[*WANT,'luigi','spidershow','lunch']));ev=pg.evaluate
    st=await ev("(()=>{const m=__map,o={};for(const k in m.PLANINFO.st)o[m.CSTOPS[k].id]=m.PLANINFO.st[k];return o})()")
    w={k:((st.get(k) or {}).get('base') or {}).get('w') for k in WANT if k in st};check(len(w)==len(WANT) and all(WANT[k]==v for k,v in w.items()),f'waits found by the names in the feed {w}')
    check(await ev("__map.HOURS.src==='schedule'&&__map.HOURS.close===1260"),"the feed's hours");d=await ev(DET);check('spidershow' in d and abs(d['spidershow'][1]-915)<=1,f"the show at the feed's time {d.get('spidershow')}")
    await pg.shot('live_412');done(pg)
async def passes(b):   # Lightning Lane, heights, shows by date
    pg=await page(b,{'width':390,'height':844},'light',NOW,BASEP,live=False);ev=pg.evaluate
    await ev("__map.openSetup()");await pg.clock.run_for(500);t=await pg.inner_text('#setup');check('$' not in t and not re.search(WORDS,t),f"no prices or other park's words in My day {re.findall(WORDS,t)[:3]}");await pg.shot('myday_390')
    await pg.click('[data-go="rides"]');await pg.clock.run_for(400);t=await pg.inner_text('#setupBody');check('40 in' in t and '48 in' in t and 'Turtle Talk' in t and 'Season of Light' not in t and 'Tree Lighting' not in t,'heights and shows are in the ride list, no holiday show in January');await pg.shot('rides_390')
    await pg.click('#setupBack');await pg.clock.run_for(300);await pg.click('#setupBody [data-go="lines"]');await pg.clock.run_for(400);t=await pg.inner_text('#setupBody');check(all(x in t for x in ('Multi Pass','Single Pass','Premier Pass')) and '$' not in t,f'the three passes, no prices {t[:120]!r}')
    await pg.click('#setupBody label:has([data-pass="multi"])');await pg.clock.run_for(500);t=await pg.inner_text('#setupBody');check('once you are inside the park' in t and 'Book in the' not in t,f'return times are picked inside the park {t[:400]!r}');await pg.shot('passes_390');done(pg)
    q=await page(b,{'width':390,'height':844},'light','2027-01-02T07:40:00-08:00',BASEP,live=False);await q.evaluate("__map.openSetup()");await q.clock.run_for(500);await q.click('[data-go="rides"]');await q.clock.run_for(400);t=await q.inner_text('#setupBody');check('Season of Light' in t and 'Tree Lighting' in t and 'Grizzly River Run' in t,'the holiday shows are listed on January 2');done(q)
async def gates(b):   # every way in says its own walk; hotel guests come in at Grizzly Peak
    for how,want in (('drive','from security with the tram'),('grand','You start at Grizzly Peak'),('hotel','0.4 mi from the west end'),('harbor','0.1 mi from the east end')):
        pg=await page(b,{'width':412,'height':915},'dark',NOW,dict(BASEP,arrival=how),live=False);m=await pg.evaluate("__map.STEPS[0].title+' · '+__map.STEPS[0].meta");check(want in m,f'{how}: {m}')
        if how=='grand': await pg.shot('hotelgate_412')
        done(pg);await pg.context.close()
async def hop(b):   # Disneyland Park and this park on one day: on foot across the square, both ways
    for a,z in ((DL,ID),(ID,DL)):
        V=[{'date':'2027-01-12','park':a},{'date':'2027-01-12','park':z}];pg=await page(b,{'width':412,'height':915},'dark',NOW,BASEP,visits=V,live=False,pid=a);ev=pg.evaluate
        h=await ev("(()=>{const s=__map.STEPS.map((s,k)=>[(__map.STOPS[k]||{}).id,s.title,s.time,s.meta]);return s.find(x=>x[0]==='hop')||s})()");check(h and h[0]=='hop',f'{a}: the way to the next park is a stop {h}')
        if h[0]!='hop': continue
        check(h[3].startswith('Walk') and ('California Adventure' if a==DL else 'Disneyland') in h[1],f'{a}: on foot {h}')
        await ev("__map.pick(__map.STOPS.findIndex(s=>s.id==='hop'))");await pg.clock.run_for(900);await pg.shot('hop_'+('from' if a==ID else 'to')+'_412');done(pg);await pg.context.close()
async def lists(b):   # beside Disneyland Park in the folder for California; a day with one offers the other
    A={'date':'2027-01-20','park':ID};B={'date':'2027-01-21','park':'magic-kingdom'}
    pg=await page(b,{'width':412,'height':915},'dark',NOW,BASEP,home=True,visits=[A,B],live=False);ev=pg.evaluate
    await pg.click('#hPeek');await pg.clock.run_for(600);t=await ev("[...document.querySelectorAll('#hPage .pfold')].map(f=>f.querySelector('.parea').textContent+' '+f.querySelector('.pgrp').textContent+': '+[...f.querySelectorAll('.pwet,b')].map(x=>x.textContent).join(', '))")
    c=[x for x in t if x.startswith('California Disney')];check(len(t)==4 and len(c)==1 and 'Disneyland' in c[0] and 'California Adventure' in c[0],f'both in one folder {t}')
    tile=pg.locator(f'#hPage [data-peek="{ID}"]');await tile.scroll_into_view_if_needed();await pg.clock.run_for(300);await pg.shot('lists_412');await pg.click('#hBack');await pg.clock.run_for(500)
    await pg.click('#hAddV');await pg.clock.run_for(600);await pg.click('#hPage [data-d="2027-01-20"]');await pg.clock.run_for(500)
    r=await ev("[...document.querySelectorAll('#hPage [data-pick]')].map(x=>x.dataset.pick)");check(DL in r and 'magic-kingdom' not in r,f'a day here offers Disneyland Park, none in Florida {r}');await pg.shot('pick_412');done(pg)
async def wide(b):
    pg=await page(b,{'width':844,'height':390},'dark',NOW,BASEP);ev=pg.evaluate;await pg.shot('map_landscape')
    await pg.click('#lyHome');await pg.clock.run_for(900);await pg.shot('home_landscape');ov=await ev("document.documentElement.scrollWidth-innerWidth");check(ov<=0,'no sideways scroll');done(pg)
async def look(b):
    pg=await page(b,{'width':375,'height':667},'light','2027-01-12T12:00:00-08:00',BASEP,home=True,visits=[]);ev=pg.evaluate
    await pg.click('#hPeek');await pg.clock.run_for(600);await pg.click(f'#hPage [data-peek="{ID}"]');await pg.clock.run_for(2500);await pg.shot('preview_375')
    t=await ev("document.body.innerText");check('8:00 AM to 9:00 PM' in t,"preview shows today's hours")
    await ev("ABOUT.open()");await pg.clock.run_for(500);t=await ev("document.body.textContent");check('U.S. Geological Survey' in t and 'OpenStreetMap' in t and 'not affiliated' in t.lower(),'About credits the survey');done(pg)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        F=[f for f in (plan,live,passes,gates,hop,lists,wide,look) if not os.environ.get('ONLY') or f.__name__ in os.environ['ONLY'].split(',')]
        for i in range(0,len(F),3):   # three pages at a time, so that a busy machine still opens them in time
            for f,x in zip(F[i:],await asyncio.gather(*[f(b) for f in F[i:i+3]],return_exceptions=True)):
                if isinstance(x,Exception): check(False,f.__name__+' '+repr(x)[:600])
        await b.close()
if __name__=='__main__':
    asyncio.run(main());sys.exit(0 if ok else 1)
