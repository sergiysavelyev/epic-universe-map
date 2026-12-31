# Ride vehicles stand still while the park is closed, and one ride's stand still while that ride is closed or down (Sergiy
# 2026-12-26): trains wait in their station, trucks line up at their stop, turning arms hang down. In every park.
# Run from tests/ with the site served at :8765. SHOTS=1 also writes ridesclosed_*.png; ONLY='safari down' runs part.
import asyncio,datetime,json,math,os
from helpers import route,SEED,visit
from playwright.async_api import async_playwright
DAY={'volcano-bay':('2027-04-14','-04:00'),'blizzard-beach':('2027-01-12','-05:00'),'typhoon-lagoon':('2027-02-10','-05:00'),'universal-studios-hollywood':('2027-01-12','-08:00'),'disneyland':('2027-01-12','-08:00'),'disney-california-adventure':('2027-01-12','-08:00')};ok=True   # a day the park is open
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg,flush=True); ok=ok and bool(c)
def pack(p,f):
    f=f'../parks/{p}/{f}'
    return json.load(open(f,encoding='utf-8')) if os.path.exists(f) else {}
# every moving thing: [ride it belongs to, kind, [numbers that change when it moves]]
GET="""()=>{const m=__map,o=[];m.TRAINS.forEach(q=>o.push([q.c.co.ride,'train',q.cars.flatMap(c=>c.position.toArray())]));
 m.SPINS.forEach(s=>o.push([s.ride,'arm',s.g.quaternion.toArray()]));m.MOVERS.forEach(v=>o.push([v.m.ride,v.m.id,v.objs.flatMap(c=>[...c.position.toArray(),c.rotation.y])]));return o}"""
# metres from the station (the slow stretch; the top of a slide) to each car, along the ground
STATION="""()=>__map.TRAINS.map(({c,cars})=>{const [a,b]=c.tk.slow||[0,0],q=c.lay.pts.filter(p=>p.d>=a-3&&p.d<=b+3).map(p=>c.line.getPoint(p.d/c.lay.L));return Math.max(...cars.map(k=>Math.min(...q.map(p=>p.distanceTo(k.position)))))})"""
def waits(park,k,x):   # a train at one of its mapped stations stands there for its stop (longer than this test looks)
    m=next((m for m in pack(park,'movers.json').get('movers',[]) if m['id']==k),None)
    return bool(m) and any(math.dist((x[0]+520,x[2]+500),q['at'])<60 for q in m.get('stops') or [])
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for park,page,off in (('epic-universe','index','stardust'),('epic-universe','index','drr'),('animal-kingdom','animal-kingdom','safari'),('hollywood-studios','hollywood-studios','slinky'),('epcot','epcot','testtrack'),('universal-studios-florida','universal-studios-florida','trolls'),('islands-of-adventure','islands-of-adventure','hulk'),('volcano-bay','volcano-bay','kopiko'),('blizzard-beach','blizzard-beach','chairlift'),('typhoon-lagoon','typhoon-lagoon','missadventure'),('universal-studios-hollywood','universal-studios-hollywood','drift'),('disneyland','disneyland','matterhorn'),('disney-california-adventure','disney-california-adventure','incredicoaster')):
            D,TZ=DAY.get(park,('2026-12-26','-05:00'))
            A={a['id']:a for a in pack(park,'attractions.json')['attractions']};names={}
            for hm,down,what in (('13:00',None,'open'),('23:30',None,'park closed'),('13:00','DOWN',off+' down'),('13:00','CLOSED',off+' closed')):
                if off=='drr' and not down or os.environ.get('ONLY','') not in off+' '+what: continue
                async def r(rt):
                    u=rt.request.url
                    if 'weather.gov' in u: return await rt.abort()
                    if 'themeparks.wiki' not in u: return await route(rt)
                    sch=[{"date":D,"type":"OPERATING","openingTime":D+"T09:00:00"+TZ,"closingTime":D+"T21:00:00"+TZ}]
                    # the feed keeps saying "operating" after the park closed, as some do
                    live=[{"name":n,"entityType":"ATTRACTION","status":down if down and i==off else "OPERATING","queue":{"STANDBY":{"waitTime":30}}} for i,n in names.items()]
                    await rt.fulfill(status=200,content_type='application/json',body=json.dumps({"liveData":live} if u.endswith('/live') else {"schedule":sch}),headers={'access-control-allow-origin':'*'})
                ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York')
                pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
                await pg.clock.set_fixed_time(datetime.datetime.fromisoformat(f'{D}T{hm}:00{TZ}'))
                await pg.add_init_script(SEED.replace('epic-universe',park)+visit(D,park)+f";localStorage.setItem('parkDay:{park}',JSON.stringify({{v:1,date:'{D}',askedOn:'{D}'}}))")
                await pg.route('**/*',r);await pg.goto(f'http://localhost:8765/{page}.html#map');await pg.wait_for_function('window.__map')
                if not names: names.update(await pg.evaluate("Object.fromEntries(__map.PACK.attractions.filter(a=>a.kind==='ride').map(a=>[a.id,[a.liveName||__map.rideTitle(a.id)].flat()[0]]))"));await pg.evaluate("__map.pullLive()")
                for i in range(60):
                    await pg.wait_for_timeout(400)
                    if not await pg.is_visible('#loadmsg'): break
                await pg.evaluate("__map.pullLive()");await pg.evaluate("__map.cam.x+=0.1;__map.req()");await pg.wait_for_timeout(900)
                a=await pg.evaluate(GET);S=[]
                for w in ([2700]*3 if park in DAY else [1500]): await pg.wait_for_timeout(w);S.append(await pg.evaluate(GET))   # a slide pauses 6 s between two rafts, and two looks can both fall into a pause
                c=S[-1];tag=f'{park}, {what}: '
                moved={};[moved.setdefault((r_,k),[]).append(any(max(abs(u-v) for u,v in zip(x,q[i][2]))>1e-3 for q in S) or hm=='13:00' and not (down and r_==off) and waits(park,k,x)) for i,(r_,k,x) in enumerate(a)]
                run=sorted({str(k[0] or k[1]) for k,v in moved.items() if all(v)});still=sorted({str(k[0] or k[1]) for k,v in moved.items() if not any(v)})
                every=sorted({str(k[0] or k[1]) for k in moved});want=every if what=='open' else [] if hm=='23:30' else [x for x in every if x!=off]
                check(every and run==want and sorted(set(run)|set(still))==every,tag+f'moving {run}, still {still}')
                if off in still or hm=='23:30':
                    if not down or off in ('stardust','slinky','testtrack','trolls'): s=await pg.evaluate(STATION);check(all(d<(10 if park in DAY else 3) for d in s),tag+f'trains wait in their station ({[round(d,1) for d in s]} m off)')
                    if off=='safari':
                        at=pack(park,'movers.json')['movers'][0]['stops'][0]['at'];t=[(x[0]+520,x[2]+500) for i,k,x in c if i=='safari']
                        check(all(math.dist(q,at)<30 for q in t) and math.dist(*t)>10,tag+f'trucks line up at their stop ({[round(math.dist(q,at)) for q in t]} m)')
                    if off=='drr': check(all(abs(x[3]-1)<1e-6 for i,k,x in c if i=='drr'),tag+'the arms hang at their lowest')
                check(not errs,tag+'no page errors '+str(errs[:2]))
                if os.environ.get('SHOTS'):
                    x,y,s={'stardust':(640,385,2.2),'drr':(702,406,5),'safari':(275,373,4),'slinky':(215,650,3),'testtrack':(690,460,3),'trolls':(806,574,5),'kopiko':(250,450,3)}[off]
                    await pg.evaluate(f"(()=>{{const c=__map.cam;c.x={x};c.y={y};c.s={s};__map.req()}})()");await pg.wait_for_timeout(1200);await pg.screenshot(path=f"ridesclosed_{off}_{what.replace(' ','-')}.png")
                await ctx.close()
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
