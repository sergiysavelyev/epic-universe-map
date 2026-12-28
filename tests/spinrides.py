# Set pieces and turning rides from the park pack (props.json): the pieces are in the model, each turning arm hangs at its hub,
# turns while the map is moving and stays still with reduced motion.
# Run from tests/ with the site served at :8765.
import asyncio,datetime,json,math
from helpers import route,SEED
from playwright.async_api import async_playwright
P=json.load(open('../parks/epic-universe/props.json',encoding='utf-8'));M=json.load(open('../parks/epic-universe/model.json',encoding='utf-8'))
CX,CY=M.get('origin',[520,500]);HUBS=[(x-CX,r['hub'],y-CY) for r in P.get('spinRides',[]) for x,y,*_ in r['spots']]
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
GET="""()=>{const out=[];__map.scene.traverse(o=>{if(o.userData&&o.userData.spin){const g=o.parent;out.push({p:g.position.toArray(),q:g.quaternion.toArray()})}});return out}"""
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for calm in (False,True):
            ctx=await b.new_context(viewport={'width':412,'height':915},reduced_motion='reduce' if calm else 'no-preference',timezone_id='America/New_York')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.clock.set_fixed_time(datetime.datetime.fromisoformat('2026-12-26T13:00:00-05:00'));await pg.add_init_script(SEED);await pg.route('**/*',route);await pg.route('**/api.themeparks.wiki/**',lambda r:r.abort());await pg.goto('http://localhost:8765/index.html#map')
            for i in range(60):
                await pg.wait_for_timeout(400)
                if not await pg.is_visible('#loadmsg'): break
            await pg.wait_for_timeout(600);a=await pg.evaluate(GET);await pg.wait_for_timeout(1500);c=await pg.evaluate(GET)
            tag='reduced motion: ' if calm else ''
            check(len(a)==len(HUBS)>0,f'{tag}{len(HUBS)} turning arms are on the map ({len(a)})')
            check(all(min(math.dist(h,q['p']) for q in a)<0.05 for h in HUBS),f'{tag}each arm hangs at the hub given in the pack')
            moved=[max(abs(u-v) for u,v in zip(x['q'],y['q'])) for x,y in zip(a,c)]
            check(all(m<1e-6 for m in moved) if calm else all(m>1e-3 for m in moved),tag+('the arms stay still' if calm else 'the arms turn'))
            check(await pg.evaluate("!!__map.scene.getObjectByName('R_props')"),tag+'the entrance pieces are in the model')
            check(not errs,tag+'no page errors '+str(errs));await ctx.close()
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
