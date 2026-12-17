# Doors: the pack carries the doors and entrances mapped in OpenStreetMap (parks/<park>/doors.json). They are drawn
# when zoomed in, and a stop that has a mapped door is walked to that door (in both line modes).
# Run from tests/ with the site served at :8765.
import asyncio,sys,json,math
from helpers import route,SEED
from playwright.async_api import async_playwright
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    if 'themeparks.wiki' in rt.request.url or 'weather.gov' in rt.request.url: return await rt.abort()
    return await route(rt)
SRC=json.load(open('../parks/epic-universe/doors.json',encoding='utf-8'))['doors']
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,has_touch=True,is_mobile=True,timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.add_init_script(SEED);await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map')
        for i in range(60):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(800)
        n=await pg.evaluate("__map.DOORS.length")
        check(n==len(SRC) and n>0,f'the pack has the {len(SRC)} mapped doors ({n})')
        check(not any(d.get('kind') in ('service','staff','emergency') for d in SRC),'no staff or service doors are listed')
        about=await pg.evaluate("document.body.innerHTML")
        for mode in ('express','standby'):
            await pg.evaluate(f"__map.setMode('{mode}')");await pg.wait_for_timeout(400)
            LK0=json.load(open('../parks/epic-universe/looks.json',encoding='utf-8'))['looks']
            ents=[d for d in SRC if d.get('stop')]
            ents+=[dict(stop=l['stop'],x=l['xy'][0],y=l['xy'][1]) for l in LK0 if l.get('stop') and not any(e['stop']==l['stop'] for e in ents)]
            for d in ents:
                res=await pg.evaluate("""id=>{const M=__map,i=M.STOPS.findIndex(s=>s.id===id);if(i<0)return null;const s=M.STOPS[i],a=M.LEGS[i-1],b=M.LEGS[i];
                    return {xy:s.xy,pin:s.pin||null,inEnd:a?a.path[a.path.length-1]:null,outStart:b?b.path[0]:null}}""",d['stop'])
                if res is None: check(False,f'[{mode}] {d["stop"]} is in the plan');continue
                check(math.hypot(res['xy'][0]-d['x'],res['xy'][1]-d['y'])<0.01,f'[{mode}] the {d["stop"]} stop sits at its entrance (mapped door or estimated spot)')
                check(res['pin'] is None,f'[{mode}] the {d["stop"]} pin is drawn at the entrance, not at the building')
                e=res['inEnd'];check(e is not None and math.hypot(e[0]-d['x'],e[1]-d['y'])<0.01,f'[{mode}] the walk to {d["stop"]} ends at the door')
                o=res['outStart'];check(o is None or math.hypot(o[0]-d['x'],o[1]-d['y'])<0.01,f'[{mode}] the walk on from {d["stop"]} starts at the door')
        # entrance looks: one simple model per pack entry, labelled as illustrative in About and on the stop card
        LK=json.load(open('../parks/epic-universe/looks.json',encoding='utf-8'))['looks']
        n=await pg.evaluate("__map.scene.getObjectByName('looks').children.length")
        check(n==len(LK),f'{len(LK)} entrance looks are on the map ({n})')
        ids=await pg.evaluate("__map.STOPS.map(s=>s.id)")
        if 'mario' in ids:
            await pg.evaluate(f"__map.pick({ids.index('mario')})");await pg.wait_for_timeout(300)
            check('illustration' not in await pg.inner_text('#infoBody'),'the stop card has no illustration note (About says entrances are drawn, not exact)')
        if 'monsters' in ids:
            await pg.evaluate(f"__map.pick({ids.index('monsters')})");await pg.wait_for_timeout(300)
        # parking detail from OpenStreetMap
        PK=json.load(open('../parks/epic-universe/parking.json',encoding='utf-8'))
        check(await pg.evaluate("__map.PACK.parking.roads.length")==len(PK['roads']) and len(PK['roads'])>50,f"parking lanes from OSM are in the pack ({len(PK['roads'])})")
        ev=[p for p in PK['points'] if p['k']=='ev']  # OSM dropped its approximate EV charger node on 2026-12-12
        check(all(p.get('approx') for p in ev),'an EV charger from OSM keeps its approximate flag (if OSM has one)')
        key=lambda q:(round(q[0],1),round(q[1],1));from collections import Counter;N=Counter(k for r in PK['roads'] for k in {key(q) for q in r['p']})
        bay=[q for r in PK['roads'] if r['osm']=='way/930774705' for q in r['p']]
        check(any(N[key(q)]>1 for q in bay),'the bus-bay loop joins the road network (as in OSM)')
        await pg.evaluate("ABOUT.open()");await pg.wait_for_timeout(200);ab=await pg.inner_text('#about')
        check('not exact' in ab and '~ are estimates' in ab,'About says entrances are drawn, not exact, and ~ marks estimates')
        check('© OpenStreetMap contributors, ODbL' in ab and 'Not affiliated' in ab and 'ThemeParks.wiki' in ab,'About credits OpenStreetMap (all map and parking detail) and the live data, and says not affiliated')
        check(len(ab)<900,f'About stays short ({len(ab)} characters)')
        await pg.evaluate("ABOUT.close()")
        # door icons are not drawn (the owner found them confusing): pins sit at the entrances instead
        d=SRC[0]
        await pg.evaluate(f"(()=>{{const M=__map;M.pick(0);M.cam.x={d['x']};M.cam.y={d['y']};M.cam.s=0.9;M.req()}})();0")
        await pg.wait_for_timeout(500);0
        await pg.evaluate(f"(()=>{{const M=__map;M.cam.s=3;M.req()}})();0")
        await pg.wait_for_timeout(500);0
        check(not errs,f'no page errors {errs[:2]}')
        await b.close()
asyncio.run(main())
sys.exit(0 if ok else 1)
