# Sergiy 2026-12-22: "no need to make things transparent unless a navigation line passes through the area". Buildings,
# land gates included, are solid; only a building the walk drawn now passes under turns see-through, and only in a
# narrow band along that walk. Run from tests/ with the site served at :8765.
import asyncio
from helpers import route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
# buildings with a see-through material, and how many line pieces each one clears
SEE="""()=>{const o=[];__map.scene.traverse(r=>{if(r.userData.bid===undefined)return;for(const m of r.userData.ms){const u=m.material.userData.see;
  if(m.material.transparent||m.material.opacity<1||u.n.value)o.push([r.userData.bid,r.userData.nm,u.n.value,m.material.opacity])}});return o}"""
AT="p=>__map.seePaths(p).map(q=>q.r.userData.nm||'#'+q.r.userData.bid)"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        pg=await b.new_page(viewport={'width':412,'height':915});errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        pg.on('console',lambda m:errs.append(m.text) if 'THREE.WebGLProgram' in m.text else None)
        await pg.add_init_script(SEED);await pg.route('**/*',route);await pg.goto(URL);await pg.wait_for_timeout(8000)
        # which buildings a walk passes under
        for nm,a,z in (('Ministry of Magic Portal',[463,362],[467,333]),('Dark Universe Portal',[334,466],[300,484]),('Isle of Berk Portal',[562,513],[595,512]),('Chronos Portal',[632,668],[620,657])):
            r=await pg.evaluate(AT,[[a,z]]);check(len(r)==1 and r[0].endswith(nm),f'a walk through the gate clears only that gate: {r}')
        r=await pg.evaluate(AT,[[[440,372],[490,372]]]);check(r==[],f'a walk past a gate clears nothing: {r}')
        r=await pg.evaluate(AT,[[[461,590],[461,603]]]);check(r==[],f'a walk that ends at the door of a gate (OSM entrance node) clears nothing: {r}')
        # the drawn walk: step by step only the buildings it passes under are see-through
        seen=0
        for i in range(await pg.evaluate("__map.STOPS.length")):
            await pg.evaluate("i=>{__map.S.step=i;__map.S.all=false;__map.cam.t=0.9;__map.req()}",i);await pg.wait_for_timeout(500)
            under=set(await pg.evaluate("[...new Set(__map.seePaths(__map.activePaths()).map(q=>q.r.userData.bid))]"));see=await pg.evaluate(SEE);seen+=len(under)
            check({x[0] for x in see}==under and all(0<x[2]<=12 and x[3]==1 for x in see),f'step {i}: see-through where the walk passes under {sorted(under)}')
        check(seen>0,'some walks of the day pass under a building')
        await pg.evaluate("__map.cam.t=0;__map.req()");await pg.wait_for_timeout(500);check(await pg.evaluate(SEE)==[],'nothing is see-through on the flat map')
        check(not errs,'no page errors '+str(errs)[:400])
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
