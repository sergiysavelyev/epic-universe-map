# Search (Sergiy 2026-12-30, on Disneyland and Disney California Adventure: "Search must be limited to each parks' locations"; "when a search is
# performed for a location that belongs to inactive layer, activate just that location while it's selected in search, if another searches are
# performed, focus and display must switch to that new search location"):
# - every park's Search lists only places on its own grounds or right at their edge, its parking, and cafes its dining list names;
# - the place picked in Search has its own pin and is in view, with the layers left off; the next search moves pin and view; closing takes it away.
# Run from tests/ with the site served at :8765. PARKS=epcot,... runs some.
import asyncio,datetime,json,os
from helpers import route,SEED,GO
from twoparks import NODRAW
from playwright.async_api import async_playwright
ALL=sorted(p for p in os.listdir('../parks') if os.path.isfile(f'../parks/{p}/park.json'));PARKS=[p for p in os.environ.get('PARKS','').split(',') if p] or ALL
PAGE=lambda p:'http://localhost:8765/'+('index' if p=='epic-universe' else p)+'.html';ok=True
ARGS=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']
def check(c,m):
    global ok;ok=ok and bool(c);print(('PASS ' if c else 'FAIL ')+m,flush=True)
async def r(rt):
    if 'themeparks' in rt.request.url or 'weather.gov' in rt.request.url: return await rt.abort()
    return await route(rt)
def off(ring,x,y):   # metres outside the ring, 0 inside
    ins=False;best=1e9
    for (ax,ay),(bx,by) in zip(ring,ring[1:]+ring[:1]):
        if (ay>y)!=(by>y) and x<(bx-ax)*(y-ay)/(by-ay)+ax: ins=not ins
        u,v=bx-ax,by-ay;t=max(0,min(1,((x-ax)*u+(y-ay)*v)/((u*u+v*v) or 1)));best=min(best,((ax+u*t-x)**2+(ay+v*t-y)**2)**.5)
    return 0 if ins else best
async def lists(b,pid):
    ctx=await b.new_context();pg=await ctx.new_page();await pg.add_init_script(NODRAW);await pg.route('**/*',r);await pg.goto(PAGE(pid)+'#map');await pg.wait_for_function('window.__map',timeout=60000)
    D=await pg.evaluate("__map.DEST.map(d=>[d.base||d.n,d.k,d.xy,!!d.sid,d.n])");J=lambda f:json.load(open(f'../parks/{pid}/{f}'));ring=J('park.json')['boundary']['p'];eat=json.dumps(J('dining.json'),ensure_ascii=False)
    out=[(n,k,round(m)) for n,k,(x,y),sid,_ in D if not sid and k!='Parking' and (m:=off(ring,x,y))>8.5 and not (k=='Food' and n in eat)]
    check(not out and len(D)>15,f'{pid}: {len(D)} places in Search, all of this park {out}');await ctx.close()
SPOT="(()=>{const f=__map.found;if(!f)return null;const c=document.getElementById('pop').getBoundingClientRect();return {n:f.n,at:f.at.slice(0,2).map(Math.round),top:c.height?Math.round(c.top):innerHeight,w:innerWidth,lay:[__map.S.food,__map.S.shop]}})()"
async def find(pg,q):
    await pg.click('#lyFind');await pg.wait_for_timeout(300);await pg.fill('#fq',q);await pg.wait_for_timeout(200);await pg.click('#fres .fgo');await pg.wait_for_timeout(900);return await pg.evaluate(SPOT)
async def ready(pg):
    for _ in range(80):
        await pg.wait_for_timeout(300)
        if not await pg.is_visible('#loadmsg'): break
    await pg.wait_for_timeout(700)
async def shown(b):
    ctx=await b.new_context(viewport={'width':412,'height':915},has_touch=True,is_mobile=True,reduced_motion='reduce',timezone_id='America/New_York');pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-22T11:00:00-05:00'));await pg.route('**/*',r)
    await pg.goto(PAGE('disney-california-adventure')+'#preview');await pg.wait_for_function('window.__map&&__map.S.pre',timeout=60000);await ready(pg)
    seen=lambda f,n:bool(f) and n in f['n'] and 20<f['at'][0]<f['w']-20 and 60<f['at'][1]<f['top']-20 and f['lay']==[False,False]
    a=await find(pg,'starbucks');check(seen(a,'Starbucks'),f'preview: the café has a pin above its card, the Food layer stays off {a}')
    z=await find(pg,'big top');check(seen(z,'Big Top'),f'preview: the next search moves the pin and the view {z}')
    w=await find(pg,'soarin');p=await pg.evaluate("[__map.PRE.sel,__map.PRE.pins.find(a=>a.id==='soarin')._pc]");check(w is None and p[0]=='soarin' and 0<p[1][0]<412 and 0<p[1][1]<600,f'preview: a ride uses the pin it already has {p}')
    await find(pg,'starbucks');await pg.evaluate("document.getElementById('popX').click()");await pg.wait_for_timeout(400);check(await pg.evaluate(SPOT) is None,'preview: closing the card takes the pin away')
    check(not errs,f'no page errors {errs[:2]}');await ctx.close()
async def walk(b):
    ctx=await b.new_context(viewport={'width':412,'height':915},has_touch=True,is_mobile=True,reduced_motion='reduce',timezone_id='America/New_York');pg=await ctx.new_page()
    await pg.clock.install(time=datetime.datetime.fromisoformat('2027-01-12T11:00:00-05:00'));await pg.route('**/*',r)
    await pg.add_init_script("localStorage.setItem('parkSetup:epcot',JSON.stringify({v:1,rides:null,stay:'elsewhere',arrival:'drive'}));localStorage.setItem('parkDay:epcot',JSON.stringify({date:'2027-01-12',askedOn:'2027-01-12'}))")
    await pg.goto(PAGE('epcot')+'#map');await pg.wait_for_function('window.__map',timeout=60000);await ready(pg);await pg.evaluate("__map.closeTop&&__map.closeTop()");await pg.wait_for_timeout(300)
    a=await find(pg,'connections');z=await find(pg,'sommerfest')
    check(a and 'Connections' in a['n'] and z and z['n']!=a['n'] and 0<z['at'][0]<412 and 0<z['at'][1]<915,f'on a day: the place you walk to has its pin, the next search moves it {a} {z}')
    await pg.click('#custX');await pg.wait_for_timeout(400);check(await pg.evaluate(SPOT) is None,'on a day: ending the walk takes it away');await ctx.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=ARGS)
        for i in range(0,len(PARKS),4): await asyncio.gather(*[lists(b,x) for x in PARKS[i:i+4]])
        await asyncio.gather(shown(b),walk(b));await b.close()
    print('ALL PASS' if ok else 'FAILED');raise SystemExit(0 if ok else 1)
asyncio.run(main())
