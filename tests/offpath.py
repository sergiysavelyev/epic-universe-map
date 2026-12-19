# Sergiy 2026-12-19 (in the park): the walk to the Isle of Berk restroom was drawn wrong. OSM has no path into the
# restroom passage, so the route ended at Hiccup's Wing Gliders and cut straight through a building. Now the mapped
# walk ends where a straight line to the restroom crosses no other building, and that last stretch is dashed and said.
import asyncio,math
from helpers import route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
WC=[741,463]
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        pg=await b.new_page(viewport={'width':412,'height':915});errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.add_init_script(SEED);await pg.route('**/*',route);await pg.goto(URL);await pg.wait_for_timeout(6000)
        for s in ([701,473],[680,500],[707,507]):
            r=await pg.evaluate(f"__map.walkRoute({s},{WC})");q=r['path'][-2]
            print(s,'->',r['m'],'m, mapped part ends',[round(q[0]),round(q[1])])
            check(math.dist(q,[716,441])>5,'it no longer ends at the Wing Gliders entrance')
            check(math.dist(q,WC)<60,'the unmapped stretch is short')
        # a ride entrance next to the walkways keeps its normal walk (no dashed part)
        r=await pg.evaluate("__map.walkRoute([701,473],__map.STOPS.find(s=>s.id==='wing').xy)");q=r['path'][-2]
        check(math.dist(q,r['path'][-1])<8,'a ride entrance on the walkways: the walk goes right to it')
        # Search > Restroom from near Fyre Drill: dashed last stretch, and the card says so
        await pg.evaluate("__map.S.gps={x:701,y:473,acc:6};0")
        d=await pg.evaluate("__map.DEST.findIndex(d=>d.k==='Restroom'&&Math.hypot(d.xy[0]-741,d.xy[1]-463)<3)")
        check(d>=0,'the restroom is a search result')
        await pg.click('#lyFind');await pg.wait_for_timeout(300);await pg.fill('#fq','restroom');await pg.wait_for_timeout(500)
        txt=await pg.evaluate("[...document.querySelectorAll('#fres button')].map(b=>b.textContent).slice(0,4)");print(txt)
        await pg.locator('#fres button').first.click();await pg.wait_for_timeout(1200)
        t=await pg.inner_text('#custT');print(t)
        check('dashed part not mapped' in t,'the walk card says the dashed part is not mapped')
        await pg.screenshot(path='offpath.png')
        check(not errs,'no page errors '+str(errs))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
