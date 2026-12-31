# Vehicles from the park pack (movers.json): safari trucks, train and rafts are on the map, stay on their mapped lines, move while
# the map is moving and hold still with reduced motion. A park without the file has none.
# Run from tests/ with the site served at :8765.
import asyncio,datetime,json,math
from helpers import route,SEED
from playwright.async_api import async_playwright
MV={k:json.load(open(f'../parks/{k}/movers.json',encoding='utf-8'))['movers'] for k in ('animal-kingdom','hollywood-studios','epcot','universal-studios-florida','islands-of-adventure','volcano-bay','blizzard-beach','typhoon-lagoon','universal-studios-hollywood','disneyland','disney-california-adventure')}
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
GET="__map.MOVERS.map(v=>[v.m.id,v.objs.map(o=>[o.position.x+__CX,o.position.z+__CY,o.position.y,o.scale.x])])"
def off(p,m):
    L=m['line']; S=list(zip(L,L[1:]))+([(L[-1],L[0])] if m['loop'] else [])
    def d(a,b):
        vx,vy=b[0]-a[0],b[1]-a[1];t=max(0,min(1,((p[0]-a[0])*vx+(p[1]-a[1])*vy)/((vx*vx+vy*vy) or 1)));return math.dist(p[:2],(a[0]+vx*t,a[1]+vy*t))
    return min(d(a,b) for a,b in S)
async def still(r):   # no live feed: tonight's closed rides must not stop the vehicles at the test's 1 PM
    return await (r.abort() if 'themeparks.wiki' in r.request.url else route(r))
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for name,calm in (('animal-kingdom',False),('animal-kingdom',True),('hollywood-studios',False),('epcot',False),('universal-studios-florida',False),('islands-of-adventure',False),('volcano-bay',False),('blizzard-beach',False),('typhoon-lagoon',False),('universal-studios-hollywood',False),('disneyland',False),('disney-california-adventure',False),('index',False)):
            ctx=await b.new_context(viewport={'width':412,'height':915},reduced_motion='reduce' if calm else 'no-preference',timezone_id='America/New_York')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.clock.set_fixed_time(datetime.datetime.fromisoformat({'volcano-bay':'2027-04-14T13:00:00-04:00','blizzard-beach':'2027-01-12T13:00:00-05:00','typhoon-lagoon':'2027-02-10T13:00:00-05:00','universal-studios-hollywood':'2027-01-12T13:00:00-08:00','disneyland':'2027-01-12T13:00:00-08:00','disney-california-adventure':'2027-01-12T13:00:00-08:00'}[name] if name in ('volcano-bay','blizzard-beach','typhoon-lagoon','universal-studios-hollywood','disneyland','disney-california-adventure') else '2026-12-26T13:00:00-05:00'));await pg.add_init_script(SEED);await pg.route('**/*',still);await pg.goto(f'http://localhost:8765/{name}.html#map')
            for i in range(60):
                await pg.wait_for_timeout(400)
                if not await pg.is_visible('#loadmsg'): break
            tag=name+(', reduced motion' if calm else '')+': '
            if name=='index': check(await pg.evaluate("__map.MOVERS.length")==0 and not errs,tag+f'no vehicles in the pack, none drawn {errs}');await ctx.close();continue
            M=MV[name];BY={m['id']:m for m in M};get=GET.replace('__CX','520').replace('__CY','500')
            await pg.wait_for_timeout(600);a=await pg.evaluate(get)
            if calm: await pg.wait_for_timeout(1500)
            c=await pg.evaluate(get if calm else '(()=>{__map.moveVehicles(400);return '+get+'})()');want={m['id']:m['units']*len(m['cars']) for m in M};got={i:sum(len(v) for k,v in a if k==i) for i in want}
            check(got==want,tag+f'{got} vehicles on the map')
            worst=max(off(q,BY[i])-max(0,BY[i]['cars'][0][1]/4-2.5) for s in (a,c) for i,v in s for q in v if q[3]>.5);check(worst<2.5,   # a long boat cuts the corner where it turns round; a train fading out past the map's edge is not seen
                tag+f'all on their mapped lines (worst {worst:.1f} m)')
            moved=[math.dist(u,v) for (_,x),(_,y) in zip(a,c) for u,v in zip(x,y)]
            check(max(moved)<1e-6 if calm else min(moved)>1,tag+('they hold still' if calm else 'they move'))
            check(not errs,tag+'no page errors '+str(errs));await ctx.close()
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
