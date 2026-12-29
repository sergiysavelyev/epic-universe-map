# Islands of Adventure's own page: the plan in its opening hours, the Express plan (one use per ride, none where it is not offered), live
# waits and show times by the feed's names, early entry, the way in on foot, a day that goes on here by train, seasonal shows only on their
# dates, preview and the screen at phone sizes. Writes ioa_*.png. Run from tests/ with the site served at :8765 (or BASE=...).
import asyncio,datetime,json,os,re,sys
from helpers import route,FITOFF
from twoparks import NODRAW
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/');ID='islands-of-adventure'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
def W(n,m): return {"name":n,"entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":m}}}
D='2026-12-30T'
# names and fields as the feed had them on 2026-12-28
T=lambda n,*h: {"name":n,"entityType":"SHOW","status":"OPERATING","showtimes":[{"startTime":D+x+":00-05:00"} for x in h]}
LIVE={"liveData":[W("Hagrid's Magical Creatures Motorbike Adventure™",95),W("Jurassic World VelociCoaster",80),W("Harry Potter and the Forbidden Journey™",60),W("The Incredible Hulk Coaster®",45),W("The Amazing Adventures of Spider-Man®",40),
 W("Flight of the Hippogriff™",35),W("Skull Island: Reign of Kong",50),W("Jurassic Park River Adventure",30),W("Doctor Doom's Fearfall®",25),W("The Cat in The Hat™",20),W("Hogwarts Express™ - Hogsmeade™ Station",15),
 T("The Grinchmas™ Who-liday Spectacular","13:15","14:30","15:45","17:00"),T("The Magic of Christmas at Hogwarts™ Castle")]}
WANT={'hagrid':95,'velocicoaster':80,'forbidden':60,'hulk':45,'spiderman':40,'hippogriff':35,'kong':50,'riveradv':30,'doom':25,'cat':20,'hogwarts':15}
ev_=lambda t,a,b,d=None: {"date":"2026-12-30","type":t,"openingTime":D+a+":00-05:00","closingTime":D+b+":00-05:00","description":d}
SCHED={"schedule":[ev_("TICKETED_EVENT","08:00","09:00","Early Entry"),ev_("OPERATING","09:00","22:00")]}
async def page(b,vp,scheme,now,setup,home=False,live=True,mode='standby'):
    ctx=await b.new_context(viewport=vp,device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York')
    pg=await ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)));day=now[:10]
    await pg.clock.install(time=datetime.datetime.fromisoformat(now));await pg.add_init_script(NODRAW);await pg.add_init_script(FITOFF)
    keep={'parkSetup:'+ID:json.dumps(setup),'parkDay:'+ID:json.dumps({'date':day,'askedOn':day}),'parkVisits':json.dumps({'v':1,'visits':[{'date':day,'park':ID}]}),'parkMode:'+ID:mode}
    await pg.add_init_script("if(!localStorage.getItem('parkSetup:%s'))for(const [k,v] of Object.entries(%s))localStorage.setItem(k,v)"%(ID,json.dumps(keep)))
    async def rr(rt):
        u=rt.request.url
        if 'weather.gov' in u or 'themeparks.wiki' in u and not live: return await rt.abort()
        if 'themeparks.wiki' not in u: return await route(rt)
        o=LIVE if u.endswith('/live') else SCHED if '/schedule' in u and '2026/12' in u else {"schedule":[]}
        await rt.fulfill(status=200,content_type='application/json',body=json.dumps(o),headers={'access-control-allow-origin':'*'})
    await pg.route('**/*',rr);await pg.goto(BASE+ID+'.html'+('' if home else '#map'));await pg.wait_for_function('window.__map');await pg.clock.run_for(1500);await pg.wait_for_timeout(100)
    async def shot(name):
        await pg.evaluate("window.__noDraw=false;__map.req&&__map.req()");await pg.clock.run_for(60);await pg.screenshot(path=f'ioa_{name}.png');await pg.evaluate("window.__noDraw=true")
    pg.shot=shot;return pg
def done(pg): check(not pg.errs,pg.errs[:2] or 'no script errors')
DET="(()=>{const m=__map,I=m.PLANINFO,o={};for(const k in I.det){const d=I.det[k];o[m.CSTOPS[k].id]=[d.arr,d.start,d.end]}return o})()"
BASEP={"v":1,"rides":None,"stay":"elsewhere","arrival":"drive"}
WORDS=r'Nintendo|Berk\b|Lightning Lane|Multi Pass|Kilimanjaro|Pandora|safari|Skyliner|Slinky|Gringotts|Minion|Simpsons'
async def plan(b):
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T08:20:00-05:00',BASEP,live=False);ev=pg.evaluate
    d=await ev(DET);n=await ev('__map.STEPS.length-1');nf=await ev("(__map.PLANINFO.nofit||[]).map(k=>__map.CSTOPS[k].id)");close=await ev('__map.HOURS.close')
    check(n>=14 and len(nf)<=n*.4,f'{n} stops planned, left out: {nf}');ends=max(v[2] for k,v in d.items() if k not in nf);check(ends<=close+15,f'the day ends by the {close/60:.0f} h close ({ends/60:.1f} h)')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t) and '$' not in t,"no other park's words and no prices on the map screen")
    legs=await ev("__map.LEGS.map(l=>l.m)");check(all(1<x<1200 for x in legs),f'walks between stops {[round(x) for x in legs]}');await pg.shot('map_412')
    await pg.click('#lyFind');await pg.clock.run_for(600);await pg.fill('#find input','butterbeer');await pg.clock.run_for(400);await pg.shot('find_412')
    t=await pg.inner_text('#find');check(t.count('Butterbeer Cart')>=2 and 'by Lunch' not in t,f'search finds food by its words ({t[:80]!r})');done(pg)
async def express(b):
    pg=await page(b,{'width':390,'height':844},'dark','2026-12-30T08:20:00-05:00',BASEP,live=False,mode='express');ev=pg.evaluate
    m=await ev("Object.fromEntries(__map.STEPS.map((s,k)=>[__map.STOPS[k].id,s.badge+'']))");q=[k for k,v in m.items() if v.startswith('Express')]
    check(len(q)>=8 and 'hulk' in q and not {'ollivanders','pteranodon'}&set(q),f'Express on the rides that have it ({q})');await pg.shot('express_390')
    await ev("__map.openSetup()");await pg.clock.run_for(500);t=await pg.inner_text('#setup');check('$' not in t and not re.search(WORDS,t),"no prices and no other park's words in My day");await pg.shot('myday_390')
    A=await ev("__map.PACK.arrival.modes.filter(m=>m.hop).map(m=>m.label)")
    if await pg.locator('[data-go="arrival"]').count(): await pg.click('[data-go="arrival"]');await pg.clock.run_for(400)
    t=await pg.inner_text('#setup');check(len(A)==2 and not any(x in t for x in A),f'the ways in from the park next door {A} are only for a two-park day');done(pg)
async def early(b):
    pg=await page(b,{'width':375,'height':667},'light','2026-12-30T07:20:00-05:00',dict(BASEP,stay='premier',arrival='walk',extra={"early":True}));ev=pg.evaluate
    h=await ev('__map.HOURS.close');check(h==1320,f'open until 10 PM by the feed ({h})');d=await ev(DET);first=min(v[1] for v in d.values());check(first<=560,f'first stop {first/60:.2f} h');await pg.shot('early_375');done(pg)
async def live(b):
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T12:50:00-05:00',BASEP);ev=pg.evaluate
    st=await ev("(()=>{const m=__map,o={};for(const k in m.PLANINFO.st)o[m.CSTOPS[k].id]=m.PLANINFO.st[k];return o})()")
    w={k:((st.get(k) or {}).get('base') or {}).get('w') for k in WANT if k in st};check(len(w)>=9 and all(WANT[k]==v for k,v in w.items()),f'waits found by the names in the feed {w}')
    m=await ev("Object.fromEntries(__map.STEPS.map((s,k)=>[__map.STOPS[k].id,s.meta]))");check(re.search("Show at (1:15|2:30|3:45|5:00)|Doesn't fit",m.get('grinchmas','')),f"the holiday show at the feed's time ({m.get('grinchmas')})")
    check(re.search("Show at ~[6-9]:",m.get('castleshow','')),f"the castle show after dark, about every 20 minutes, so its time is marked as a guess ({m.get('castleshow')})");done(pg)
async def train(b):
    # the second park of a day, reached by the train: the day starts at Hogsmeade Station, not at the gate
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T12:20:00-05:00',dict(BASEP,arrival='train'),live=False);ev=pg.evaluate
    xy=await ev("__map.PACK.arrival.modes.find(m=>m.id==='train').xy");s=await ev("__map.STOPS[0].xy");m=await ev("__map.LEGS[0].m")
    check(((s[0]-xy[0])**2+(s[1]-xy[1])**2)**.5<30,f'the day starts by the station {xy}: {s}, {m:.0f} m to the first stop');await pg.shot('train_412');done(pg)
async def season(b):
    for now,on in (('2026-12-28T08:20:00-05:00',True),('2027-01-12T08:20:00-05:00',False)):
        pg=await page(b,{'width':412,'height':915},'dark',now,BASEP,live=False);ev=pg.evaluate
        await ev("__map.openSetup()");await pg.clock.run_for(500);await pg.click('[data-go="rides"]');await pg.clock.run_for(400);t=await pg.inner_text('#setupBody')
        q=[x in t for x in ('Grinchmas','Christmas at Hogwarts','Who-ville Tree Lot')];check(all(q) if on else not any(q),f'holiday shows on {now[:10]}: {q}');check("New Year's Eve" not in t,'the New Year countdown is not listed');done(pg)
async def night(b):   # after dark the walks are lit (hardly any street lamp is mapped); garlands at the shop fronts of the west side only in the season
    for now,lit,on in (('2026-12-28T19:15:00-05:00',True,True),('2027-01-12T19:15:00-05:00',True,False),('2027-01-12T13:00:00-05:00',False,False)):
        pg=await page(b,{'width':412,'height':915},'dark',now,BASEP,live=False)
        for i in range(20):   # the light follows the first frames after the model has loaded
            n,v=await pg.evaluate("(()=>{let r=[0,false];__map.scene.traverse(o=>{if(o.name==='pathGlow')r=[o.count,o.visible]});return r})()")
            if n and v==lit: break
            await pg.evaluate("window.__noDraw=false;__map.req()");await pg.clock.run_for(100);await pg.wait_for_timeout(200)
        await pg.evaluate("window.__noDraw=true")
        check(n>200 and v==lit,f'{now[:16]}: light on the walks {v} ({n} spots)')
        g=await pg.evaluate("(()=>{const s=__map.scene.getObjectByName('season');if(!s)return 0;let n=0;s.traverse(o=>{if(o.isPoints)n=o.geometry.attributes.position.count});return n})()")
        q=await pg.evaluate("(__map.SEASON&&__map.SEASON.spots||[]).length");check((g>0 and q>=5) if on else g==0,f'{now[:10]}: {g} holiday bulbs, {q} shop fronts');done(pg)
async def wide(b):
    pg=await page(b,{'width':844,'height':390},'dark','2026-12-30T08:20:00-05:00',BASEP);ev=pg.evaluate;await pg.shot('map_landscape')
    await pg.click('#lyHome');await pg.clock.run_for(900);await pg.shot('home_landscape');ov=await ev("document.documentElement.scrollWidth-innerWidth");check(ov<=0,'no sideways scroll');done(pg)
async def look(b):
    pg=await page(b,{'width':390,'height':844},'light','2026-12-28T12:00:00-05:00',BASEP,home=True);ev=pg.evaluate
    await pg.shot('home_390');await pg.click('#hPeek');await pg.clock.run_for(600);await pg.shot('peek_390');await pg.click(f'#hPage [data-peek="{ID}"]');await pg.clock.run_for(2500);await pg.shot('preview_390')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t),"preview has no other park's words");done(pg)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        F=[f for f in (plan,live,express,early,train,season,night,wide,look) if not os.environ.get('ONLY') or f.__name__ in os.environ['ONLY'].split(',')]
        for i in range(0,len(F),3):   # three pages at a time, so that a busy machine still opens them in time
            for x in await asyncio.gather(*[f(b) for f in F[i:i+3]],return_exceptions=True):
                if isinstance(x,Exception): check(False,repr(x)[:600])
        await b.close()
if __name__=='__main__':
    asyncio.run(main());sys.exit(0 if ok else 1)
