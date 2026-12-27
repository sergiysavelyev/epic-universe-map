# Universal Studios Florida's own page: the plan in its opening hours with the lagoon show last, the Express plan (one use per ride, none
# where it is not offered), live waits and show times by the feed's names, early entry, the way in on foot, preview and the screen at phone
# sizes. Writes usf_*.png. Run from tests/ with the site served at :8765 (or BASE=...).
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
# names and fields as the feed had them on 2026-12-27
T=lambda n,*h: {"name":n,"entityType":"SHOW","status":"OPERATING","showtimes":[{"startTime":D+x+":00-05:00"} for x in h]}
LIVE={"liveData":[W("Harry Potter and the Escape from Gringotts™",70),W("Revenge of the Mummy",55),W("Despicable Me Minion Mayhem™",50),W("TRANSFORMERS™: The Ride-3D",35),W("MEN IN BLACK™ Alien Attack!",30),W("The Simpsons Ride™",25),
 W("E.T. Adventure",40),W("Trolls Trollercoaster",20),W("Illumination's Villain-Con Minion Blast",15),W("Kang & Kodos' Twirl 'n' Hurl",10),W("Race Through New York Starring Jimmy Fallon",20),W("Ollivanders™ Experience in Diagon Alley™",20),
 T("The Bourne Stuntacular","13:30","14:15","15:15","16:45","17:30"),T("Universal Horror Make-Up Show featuring Blumhouse","13:15","14:30","15:15","16:00","16:45"),T("DreamWorks Imagination Celebration","13:30","14:45","15:45","16:45","17:45"),
 T("Universal's Holiday Parade Featuring Macy's","17:30"),T("CineSational: A Symphonic Spectacular","21:00")]}
ev_=lambda t,a,b,d=None,**k: dict({"date":"2026-12-30","type":t,"openingTime":D+a+":00-05:00","closingTime":D+b+":00-05:00","description":d},**k)
SCHED={"schedule":[ev_("TICKETED_EVENT","08:00","09:00","Early Entry"),ev_("OPERATING","09:00","22:00")]}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u:
        o=LIVE if u.endswith('/live') else SCHED if '/schedule' in u and '2026/12' in u else {"schedule":[]}
        return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(o),headers={'access-control-allow-origin':'*'})
    if 'weather.gov' in u: return await rt.abort()
    return await route(rt)
async def page(b,vp,scheme,now,setup,home=False,live=True,mode='standby'):
    ctx=await b.new_context(viewport=vp,device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York')
    pg=await ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat(now));await pg.add_init_script(NODRAW);await pg.add_init_script(FITOFF)
    await pg.add_init_script(f"if(!localStorage.getItem('parkSetup:universal-studios-florida')){{localStorage.setItem('parkSetup:universal-studios-florida',{json.dumps(json.dumps(setup))});localStorage.setItem('parkDay:universal-studios-florida',JSON.stringify({{date:'{now[:10]}',askedOn:'{now[:10]}'}}));localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{now[:10]}',park:'universal-studios-florida'}}]}}))}}")
    await pg.add_init_script(f"localStorage.setItem('parkMode:universal-studios-florida','{mode}')")
    pg.live=live
    async def rr(rt):
        return await rt.abort() if not live and 'themeparks.wiki' in rt.request.url else await r(rt)
    await pg.route('**/*',rr);await pg.goto(BASE+'universal-studios-florida.html'+('' if home else '#map'));await pg.wait_for_function('window.__map');await pg.clock.run_for(1500);await pg.wait_for_timeout(100)
    async def shot(name):
        await pg.evaluate("window.__noDraw=false;__map.req&&__map.req()");await pg.clock.run_for(60);await pg.screenshot(path=f'usf_{name}.png');await pg.evaluate("window.__noDraw=true")
    pg.shot=shot;return pg
DET="(()=>{const m=__map,I=m.PLANINFO,o={};for(const k in I.det){const id=m.CSTOPS[k].id,d=I.det[k];o[id]=[d.arr,d.start,d.end,d.wait,m.CSTOPS[k].id]}return o})()"
BASEP={"v":1,"rides":None,"stay":"elsewhere","arrival":"drive"}
WORDS=r'Nintendo|Berk\b|Lightning Lane|Multi Pass|Kilimanjaro|Pandora|safari|Skyliner|Slinky'
async def plan(b):
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T08:20:00-05:00',BASEP,live=False);ev=pg.evaluate
    d=await ev(DET);n=await ev('__map.STEPS.length-1');nf=await ev("(__map.PLANINFO.nofit||[]).map(k=>__map.CSTOPS[k].id)")
    close=await ev('__map.HOURS.close');check(n>=14 and len(nf)<=2,f'{n} stops planned, left out: {nf}')
    show=max((v[1],k) for k,v in d.items());check(show[1]=='cinesational' or 'cinesational' not in d,f'the lagoon show comes last ({show})')
    ends=max(v[2] for k,v in d.items() if k!='cinesational');check(ends<=close,f'everything else ends before the {close/60:.0f} h close ({ends/60:.1f} h)')
    check('kang' not in d or d['kang'][1]>=600,'the spinning saucers not before they open at 10')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t) and '$' not in t,'no other park\'s words and no prices on the map screen')
    check(not pg.errs,pg.errs[:2] or 'no script errors');await pg.shot('map_412')
    legs=await ev("__map.LEGS.map(l=>l.m)");check(all(1<x<900 for x in legs),f'walks between stops {[round(x) for x in legs]}')
    await pg.click('#lyFind');await pg.clock.run_for(600);await pg.shot('find_412');t=await ev("document.body.innerText");check('Restroom' in t or 'Food' in t,'search opens')
async def express(b):
    pg=await page(b,{'width':390,'height':844},'dark','2026-12-30T08:20:00-05:00',BASEP,live=False,mode='express');ev=pg.evaluate
    m=await ev("Object.fromEntries(__map.STEPS.map((s,k)=>[__map.STOPS[k].id,s.badge+' | '+s.meta+' | '+s.type]))");q=[k for k,v in m.items() if v.startswith('Express')]
    check(len(q)>=8 and 'gringotts' in q and 'ollivanders' not in q,f'Express on the rides that have it ({q})');await pg.shot('express_390')
    await ev("__map.openSetup()");await pg.clock.run_for(500);t=await ev("document.getElementById('setup').innerText");check('$' not in t and not re.search(WORDS,t),'no prices and no other park\'s words in My day');await pg.shot('myday_390')
    check(not pg.errs,pg.errs[:2] or 'no script errors')
async def early(b):
    pg=await page(b,{'width':375,'height':667},'light','2026-12-30T07:20:00-05:00',dict(BASEP,stay='premier',arrival='walk',extra={"early":True}));ev=pg.evaluate
    h=await ev('[__map.HOURS.open,__map.HOURS.close]');check(h[1]==1320,f'open until 10 PM by the feed ({h})');d=await ev(DET);first=min(v[1] for v in d.values());check(first<=560,f'first stop {first/60:.2f} h');await pg.shot('early_375')
    check(not pg.errs,pg.errs[:2] or 'no script errors')
async def live(b):
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T12:50:00-05:00',BASEP);ev=pg.evaluate
    m=await ev("__map.STEPS.map(s=>s.short+' | '+s.meta)");check(all(re.search("Show at (1:30|2:15|3:15|4:45|5:30)|Doesn't fit",x) for x in m if 'ourne' in x),[x for x in m if 'ourne' in x])
    check(any('Show at 9:00' in x for x in m),'the lagoon show at the feed\'s time');check(any(re.search('Show at 5:30',x) for x in m if 'arade' in x),'the parade at the feed\'s time')
    st=await ev("(()=>{const m=__map,o={};for(const k in m.PLANINFO.st)o[m.CSTOPS[k].id]=m.PLANINFO.st[k];return o})()")
    w={k:((st.get(k) or {}).get('base') or {}).get('w') for k in ('gringotts','mummy','despicable','transformers','mib','simpsons','et')};check(w=={'gringotts':70,'mummy':55,'despicable':50,'transformers':35,'mib':30,'simpsons':25,'et':40},f'waits found by the names in the feed {w}')
    check(not pg.errs,pg.errs[:2] or 'no script errors')
async def wide(b):
    pg=await page(b,{'width':844,'height':390},'dark','2026-12-30T08:20:00-05:00',BASEP);ev=pg.evaluate;await pg.shot('map_landscape')
    await pg.click('#lyHome');await pg.clock.run_for(900);await pg.shot('home_landscape')
    ov=await ev("document.documentElement.scrollWidth-innerWidth");check(ov<=0,'no sideways scroll');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def look(b):
    pg=await page(b,{'width':390,'height':844},'light','2026-12-28T12:00:00-05:00',BASEP,home=True);ev=pg.evaluate
    await pg.shot('home_390');await pg.click('#hPeek');await pg.clock.run_for(600);await pg.shot('peek_390');await pg.click('#hPage [data-peek="universal-studios-florida"]');await pg.clock.run_for(2500);await pg.shot('preview_390');check(not pg.errs,pg.errs[:2] or 'no script errors')
    t=await ev("document.body.innerText");check(not re.search(WORDS,t),'preview has no other park\'s words')
async def parking(b):
    # both garages from OpenStreetMap: on the map with their walks, in Find, inside the followed area; the line starts at the saved car
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-30T08:20:00-05:00',BASEP,live=False);ev=pg.evaluate
    L=await ev("__map.PACK.parking.lots.map(l=>[l.n,l.levels,l.p.length>4,l.wells.length])");check(sorted(x[0] for x in L)==['North Garage','South Garage'] and all(x[1]>=5 and x[2] and x[3]>=4 for x in L),f'both garages with their levels, outline and light wells {L}')
    k=await ev("(()=>{const q=__map.PACK.parking.walks.reduce((o,w)=>(o[w.k]=(o[w.k]||0)+1,o),{}),B=__map.PACK.bounds;return [q.moving,__map.PACK.parking.lots.every(l=>l.p.every(p=>p[0]>B.x[0]&&p[0]<B.x[1]&&p[1]>B.y[0]&&p[1]<B.y[1]))]})()");check(k[0]>=4 and k[1],f'moving walkways ({k[0]}) and garages inside the followed map area')
    P="(()=>{const p=__map.activePaths()[0];let m=0;for(let i=1;i<p.length;i++)m+=Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]);return [p[0],p[p.length-1],m]})()"
    p0=await ev(P);await pg.shot('parking_412');gate=p0[1];near=lambda a,q,m:((a[0]-q[0])**2+(a[1]-q[1])**2)**.5<m
    check(near(p0[0],(1135,1015),15) and 400<p0[2]<1100,f'with no car saved the walk starts at security ({p0[2]:.0f} m)')
    await pg.click('#lyFind');await pg.clock.run_for(400);await pg.fill('#find input','garage');await pg.clock.run_for(400);t=await pg.inner_text('#find');check('North Garage' in t and 'South Garage' in t,'Find knows both garages');await pg.shot('parking_find_412')
    check(not pg.errs,pg.errs[:2] or 'no script errors')
    for n,xy,hi in (('South',(1240,1350),1300),('North',(1330,740),1300)):
        await ev("q=>localStorage.setItem('parkCar:universal-studios-florida:2026-12-30',JSON.stringify({x:q[0],y:q[1],t:Date.now()}))",list(xy));await pg.reload();await pg.wait_for_function('window.__map');await pg.clock.run_for(1500);await pg.wait_for_timeout(2500);await pg.clock.run_for(500)
        q=await ev(P);check(near(q[0],xy,2) and near(q[1],gate,5) and p0[2]+150<q[2]<hi,f'car in the {n} Garage: the line runs from it to the gate ({q[2]:.0f} m)')
        await pg.shot('parking_car_'+n.lower())
        h=await ev("(()=>{const p=__map.activePaths()[0];return Math.min(...p.map(q=>Math.hypot(q[0]-1135,q[1]-1015)))})()");check(h<30,f'by way of security, not cutting across ({h:.0f} m from it)')
        s=await ev("__map.SEEP.map(x=>x.r.userData.nm)");check(any(n in x for x in s),f'the garage turns see-through along the walk {s}')
        check(not pg.errs,pg.errs[:2] or 'no script errors')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        res=await asyncio.gather(*[f(b) for f in (plan,live,express,early,wide,look,parking) if not os.environ.get('ONLY') or f.__name__ in os.environ['ONLY'].split(',')],return_exceptions=True)
        for x in res:
            if isinstance(x,Exception): check(False,repr(x)[:600])
        await b.close()
if __name__=='__main__':
    asyncio.run(main());sys.exit(0 if ok else 1)
