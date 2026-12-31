# Universal Studios Hollywood's own page, the first park outside Orlando: a day on both lots with the StarWay between them, live waits by the feed's
# names, shows by date, Express, ground and stops at their heights, the park's own clock on a phone set to another zone, no shared day with
# Orlando, preview and phone sizes. Writes uh_*.png. Run from tests/ with the site served at :8765 (or BASE=...).
import asyncio,datetime,json,os,re,sys
from helpers import route,FITOFF
from twoparks import NODRAW
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/');ID='universal-studios-hollywood';OR='epic-universe'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
def W(n,m,s="OPERATING",t="ATTRACTION",**k): return {"name":n,"entityType":t,"status":s,"queue":{"STANDBY":{"waitTime":m}} if m is not None else {},**k}
# names as the feed had them on 2026-12-30
LIVE={"liveData":[W("Fast & Furious: Hollywood Drift",110),W("Mario Kart™: Bowser’s Challenge",65),W("Studio Tour",25),W("Harry Potter and the Forbidden Journey™",40),W("Jurassic World - The Ride",45),W("Revenge of the Mummy – The Ride",35),
 W("TRANSFORMERS™: The Ride-3D",20),W("The Simpsons Ride™",30),W("The Secret Life of Pets: Off the Leash",50),W("Despicable Me Minion Mayhem",55),W("Flight of the Hippogriff™",None,"DOWN"),
 W("WaterWorld",None,t="SHOW",showtimes=[{"type":"Performance","startTime":f"2027-01-12T{h}:00-08:00","endTime":f"2027-01-12T{h}:00-08:00"} for h in ("12:15","14:15","16:15")])]}
WANT={'drift':110,'mariokart':65,'tour':25,'forbidden':40,'jurassicride':45,'mummy':35,'transformers':20,'simpsons':30,'pets':50,'despicable':55}
SCHED={"schedule":[{"date":f"2027-01-{d:02}","type":"OPERATING","openingTime":f"2027-01-{d:02}T10:00:00-08:00","closingTime":f"2027-01-{d:02}T18:00:00-08:00"} for d in range(5,30)]}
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
        await pg.evaluate("window.__noDraw=false;__map.req&&__map.req()");await pg.clock.run_for(60);await pg.screenshot(path=f'uh_{name}.png');await pg.evaluate("window.__noDraw=true")
    pg.shot=shot;return pg
def done(pg): check(not pg.errs,pg.errs[:2] or 'no script errors')
DET="(()=>{const m=__map,I=m.PLANINFO,o={};for(const k in I.det){const d=I.det[k];o[m.CSTOPS[k].id]=[d.arr,d.start,d.end]}return o})()"
BASEP={"v":1,"rides":None,"stay":"elsewhere","arrival":"drive"}
WORDS=r'Orlando|Florida|Volcano|Berk\b|Lightning Lane|Multi Pass|Kilimanjaro|Skyliner|Gringotts|Hagrid|Celestial|hurricane'
NOW='2027-01-12T09:10:00-08:00'
async def plan(b):
    pg=await page(b,{'width':412,'height':915},'dark',NOW,BASEP,live=False);ev=pg.evaluate
    d=await ev(DET);n=await ev('__map.STEPS.length-1');nf=await ev("(__map.PLANINFO.nofit||[]).map(k=>__map.CSTOPS[k].id)");close=await ev('__map.HOURS.close')
    check(8<=n<=16 and len(nf)<=n*.4,f'{n} stops planned, left out: {nf}');ends=max(v[2] for k,v in d.items() if k not in nf);check(ends<=close+15,f'the day ends by the {close/60:.0f} h close ({ends/60:.1f} h)')
    check({'drift','mariokart','tour','forbidden','jurassicride'}<=set(d),f'the big rides of both lots are in the day {list(d)}')
    low=[k for k in sorted(d,key=lambda k:d[k][1]) if k in d];lv=await ev("Object.fromEntries(__map.STOPS.map(s=>[s.id,__map.TERRA.at(...s.xy)<20]))");s=[lv[k] for k in low if k in lv];sw=sum(a!=b for a,b in zip(s,s[1:]))
    check(True in s and False in s and sw<=4,f'the lower lot is one or two trips, not back and forth ({sw} changes)')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t) and '$' not in t,f"no other park's words and no prices on the map screen {re.findall(WORDS,t)[:3]}")
    legs=await ev("__map.LEGS.map(l=>l.m)");check(all(0<x<1500 for x in legs),f'walks between stops {[round(x) for x in legs]}');await pg.shot('map_412')
    await pg.click('#lyFind');await pg.clock.run_for(600)
    for q,want in (('locker','Lockers'),('butterbeer','Butterbeer Cart'),('starbucks','Starbucks Lower Lot'),('restroom','Restroom')):
        await pg.fill('#find input',q);await pg.clock.run_for(400);t=await pg.inner_text('#find');check(want in t,f'search finds {q} ({t[:90]!r})')
    done(pg)
async def live(b):
    pg=await page(b,{'width':412,'height':915},'dark','2027-01-12T10:50:00-08:00',dict(BASEP,rides=[*WANT,'hippogriff','waterworld','lunch']));ev=pg.evaluate
    st=await ev("(()=>{const m=__map,o={};for(const k in m.PLANINFO.st)o[m.CSTOPS[k].id]=m.PLANINFO.st[k];return o})()")
    w={k:((st.get(k) or {}).get('base') or {}).get('w') for k in WANT if k in st};check(len(w)==len(WANT) and all(WANT[k]==v for k,v in w.items()),f'waits found by the names in the feed {w}')
    check(await ev("__map.HOURS.src==='schedule'&&__map.HOURS.close===1080"),"the feed's hours");d=await ev(DET);check('waterworld' in d and any(abs(d['waterworld'][1]-t)<=1 for t in (735,855,975)),f"the show at one of the feed's times {d.get('waterworld')}")
    await pg.shot('live_412');done(pg)
async def express(b):
    pg=await page(b,{'width':390,'height':844},'light',NOW,BASEP,live=False,mode='express');ev=pg.evaluate
    await ev("__map.openSetup()");await pg.clock.run_for(500);t=await pg.inner_text('#setup');check('$' not in t and not re.search(WORDS,t) and 'Express' in t,f"no prices or other park's words in My day {re.findall(WORDS,t)[:3]}");await pg.shot('myday_390')
    await pg.click('[data-go="rides"]');await pg.clock.run_for(400);t=await pg.inner_text('#setupBody');check('51 in' in t and '34 in' in t and 'WaterWorld' in t and 'Frog Choir' not in t,'heights and shows are in the ride list, no holiday show in January');await pg.shot('rides_390');done(pg)
    q=await page(b,{'width':390,'height':844},'light','2027-01-02T09:10:00-08:00',BASEP,live=False);await q.evaluate("__map.openSetup()");await q.clock.run_for(500);await q.click('[data-go="rides"]');await q.clock.run_for(400);t=await q.inner_text('#setupBody');check('Frog Choir' in t and 'Hogwarts Castle' in t,'the holiday shows while they run');done(q)
async def levels(b):   # two lots on a real hill, with the covered escalators between them
    pg=await page(b,{'width':412,'height':915},'dark',NOW,BASEP,live=False);ev=pg.evaluate
    z=await ev("['jurassicride','mummy','transformers','mariokart','simpsons','forbidden','waterworld'].map(id=>{const s=__map.STOPS.find(s=>s.id===id);return s?Math.round(__map.TERRA.at(...s.xy)):null})")
    check(all(v is None or v<14 for v in z[:4]) and all(v is None or 50<v<75 for v in z[4:]) and sum(v is not None for v in z)>=5,f'lower lot and upper lot heights {z}')
    dk=await ev("__map.TERRA.decks.map(d=>d.p.length)");check(len(dk)>=2,f'raised walks {dk}')
    seen=await ev("(()=>{const D=__map.TERRA.decks,on=(x,y)=>D.some(d=>d.p.some((q,i)=>i&&(()=>{const p=d.p[i-1],a=q[0]-p[0],b=q[1]-p[1],t=Math.max(0,Math.min(1,((x-p[0])*a+(y-p[1])*b)/(a*a+b*b||1)));return Math.hypot(x-p[0]-a*t,y-p[1]-b*t)<d.half})()));return __map.LEGS.filter(l=>(l.path||[]).some(p=>on(p[0],p[1]))).length})()")
    check(seen>=1,f'the route rides the escalators {seen}');done(pg)
async def garages(b):   # the three garages stand on the hillside: no ground over a deck, walls down into the ground all round, several levels clear of it
    pg=await page(b,{'width':412,'height':915},'dark',NOW,BASEP,live=False);ev=pg.evaluate
    G=await ev("""(()=>{const T=__map.TERRA;return __map.garages().map(g=>{const X=g.p.map(q=>q[0]),Y=g.p.map(q=>q[1]);let n=0,over=0;for(let x=Math.min(...X);x<Math.max(...X);x+=4)for(let y=Math.min(...Y);y<Math.max(...Y);y+=4){const d=g.deck(x,y);if(d===null)continue;n++;if(T.ground(x,y)>d-1)over++}
      const z=T.dense(g.p,4).map(q=>T.ground(...q));return {n:g.n,cells:n,over,lo:g.lo,hi:g.hi,low:Math.min(...z),high:Math.max(...z)}})})()""")
    check(len(G)==3 and all(g['cells']>300 and g['over']==0 for g in G),f"no ground over the decks {[(g['n'],g['cells'],g['over']) for g in G]}")
    check(all(g['lo']<=g['low'] and g['hi']-g['high']>9 for g in G),f"walls from the ground up, at least three levels clear {[(g['n'],round(g['lo'],1),round(g['low'],1),round(g['high'],1),round(g['hi'],1)) for g in G]}")
    done(pg)
async def zone(b):   # planned at home in New York: the park's own clock, and still today after midnight there
    pg=await page(b,{'width':412,'height':915},'dark','2027-01-12T13:30:00-05:00',BASEP,live=True,tz='America/New_York');ev=pg.evaluate
    d=await ev(DET);first=min(v[0] for v in d.values());check(620<=first<=700,f"the day goes on from the park's 10:30 AM ({first/60:.2f} h)")
    t=await ev("__map.STEPS.map(s=>s.time).join(' ')");await pg.shot('zone_412');done(pg)
    q=await page(b,{'width':412,'height':915},'dark','2027-01-13T00:30:00-05:00',BASEP,home=True,live=False,visits=[{'date':'2027-01-12','park':ID}],pid=ID,tz='America/New_York');t=await q.inner_text('#hVis');check('Today' in t,f'half past nine in the evening at the park is still today ({t[:60]!r})')
    await q.evaluate("localStorage.setItem('parkSetup:epic-universe',%s)"%json.dumps(json.dumps(BASEP)));await q.goto(BASE+'index.html#map');await q.wait_for_function('window.__map');await q.clock.run_for(800);await q.click('#lyHome');await q.clock.run_for(800);t=await q.inner_text('#hVis');check('Today' in t and 'Hollywood' in t,f"on an Orlando park's page too ({t[:60]!r})");done(q)
async def apart(b):   # Florida and California: apart in the lists, never on one day
    A={'date':'2027-01-20','park':ID};B={'date':'2027-01-21','park':OR}
    pg=await page(b,{'width':412,'height':915},'dark',NOW,BASEP,home=True,visits=[A,B],live=False);ev=pg.evaluate
    await pg.click('#hPeek');await pg.clock.run_for(600);t=await ev("[...document.querySelectorAll('#hPage .pfold')].map(f=>f.querySelector('.parea').textContent+' '+f.querySelector('.pgrp').textContent+': '+[...f.querySelectorAll('.pwet,b')].map(x=>x.textContent).join(', '))")
    check(t==['Florida Disney: Animal Kingdom, EPCOT, Hollywood Studios, Magic Kingdom, Water, Blizzard Beach, Typhoon Lagoon','Florida Universal: Epic Universe, Islands of Adventure, Universal Studios, Water, Volcano Bay','California Disney: California Adventure, Disneyland','California Universal: Universal Hollywood'],f'a folder per state and company, water parks last {t}');await pg.shot('lists_412');await pg.click('#hBack');await pg.clock.run_for(500)
    async def pick(day):
        await pg.click('#hAddV');await pg.clock.run_for(600)
        if not await pg.query_selector(f'#hPage [data-d="{day}"]'): await pg.click('#hBack');await pg.clock.run_for(500)
        await pg.click(f'#hPage [data-d="{day}"]');await pg.clock.run_for(500);return await ev("[...document.querySelectorAll('#hPage [data-pick]')].map(x=>x.dataset.pick)"),await pg.inner_text('#hPage')
    r,t=await pick('2027-01-20');check(sorted(r)==['disney-california-adventure','disneyland',ID] and 'so parks in Florida need another day' in t,f'a Hollywood day offers no Florida park {r}');await pg.shot('apart_412')
    await pg.click('#hBack');await pg.clock.run_for(400);await pg.click('#hPage [data-d="2027-01-21"]');await pg.clock.run_for(500)
    r=await ev("[...document.querySelectorAll('#hPage [data-pick]')].map(x=>x.dataset.pick)");t=await pg.inner_text('#hPage');check(len(r)==10 and ID not in r and 'so parks in California need another day' in t,f'a Florida day offers no Hollywood ({len(r)})')
    await pg.click('#hBack');await pg.clock.run_for(400);await pg.click('#hPage [data-d="2027-01-22"]');await pg.clock.run_for(500);r=await ev("document.querySelectorAll('#hPage [data-pick]').length");check(r==13,f'a free day offers every park ({r})')
    # moving a visit onto the other's day is refused
    await pg.goto('about:blank');await pg.goto(BASE+ID+'.html');await pg.wait_for_function('window.__map');await pg.clock.run_for(1200)
    await pg.click('[data-edit]') if await pg.query_selector('[data-edit]') else await pg.click('#hVis .ved');await pg.clock.run_for(600);check(not await pg.query_selector('#hPage [data-hopadd]'),'no park hop is offered')
    await pg.click('#hPage [data-d="2027-01-21"]');await pg.clock.run_for(400);v=await ev("JSON.parse(localStorage.parkVisits).visits.map(x=>x.date+' '+x.park)");t=await pg.inner_text('#hToast');check(v==['2027-01-20 '+ID,'2027-01-21 '+OR] and 'needs another day' in t,f'the move is refused and says why {t!r}')
    await pg.click('#hPage [data-d="2027-01-25"]');await pg.clock.run_for(400);v=await ev("JSON.parse(localStorage.parkVisits).visits.map(x=>x.date)");check(v==['2027-01-21','2027-01-25'],f'a free day still works {v}');done(pg)
async def wide(b):
    pg=await page(b,{'width':844,'height':390},'dark',NOW,BASEP);ev=pg.evaluate;await pg.shot('map_landscape')
    await pg.click('#lyHome');await pg.clock.run_for(900);await pg.shot('home_landscape');ov=await ev("document.documentElement.scrollWidth-innerWidth");check(ov<=0,'no sideways scroll');done(pg)
async def look(b):
    pg=await page(b,{'width':375,'height':667},'light','2027-01-12T12:00:00-08:00',BASEP,home=True,visits=[]);ev=pg.evaluate
    await pg.click('#hPeek');await pg.clock.run_for(600);await pg.click(f'#hPage [data-peek="{ID}"]');await pg.clock.run_for(2500);await pg.shot('preview_375')
    t=await ev("document.body.innerText");check('10:00 AM to 6:00 PM' in t,"preview shows today's hours")
    await ev("ABOUT.open()");await pg.clock.run_for(500);t=await ev("document.body.textContent");check('U.S. Geological Survey' in t and 'OpenStreetMap' in t,'About credits the survey of the hill');done(pg)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        F=[f for f in (plan,live,express,levels,garages,zone,apart,wide,look) if not os.environ.get('ONLY') or f.__name__ in os.environ['ONLY'].split(',')]
        for i in range(0,len(F),3):   # three pages at a time, so that a busy machine still opens them in time
            for f,x in zip(F[i:],await asyncio.gather(*[f(b) for f in F[i:i+3]],return_exceptions=True)):
                if isinstance(x,Exception): check(False,f.__name__+' '+repr(x)[:600])
        await b.close()
if __name__=='__main__':
    asyncio.run(main());sys.exit(0 if ok else 1)
