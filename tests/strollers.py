# Strollers layer (rental + parking at each ride entrance), concierge and Guest Services on the map and in Search,
# the two snack kiosks Sergiy reported (Sergiy 2026-12-20). Run from tests/ with the site served at :8765.
import asyncio
from helpers import route,SEED
from playwright.async_api import async_playwright
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch();c=await b.new_context(viewport={'width':412,'height':915})
        pg=await c.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));await pg.route('**/*',route);await pg.add_init_script(SEED)
        await pg.goto('http://localhost:8765/index.html#map');await pg.wait_for_timeout(4000)
        sp=await pg.evaluate("__map.strollPark().map(q=>q.id)")
        rides=await pg.evaluate("__map.PACK.attractions.filter(a=>a.kind==='ride').map(a=>a.id)")
        check(len(sp)>=8 and set(sp)<=set(rides),f'stroller parking at each ride entrance ({len(sp)} rides)')
        await pg.evaluate("document.getElementById('lyLayers').click()");await pg.wait_for_timeout(300)
        check(await pg.is_visible('#lyStroll'),'Layers has a Strollers button')
        await pg.evaluate("document.getElementById('lyStroll').click()");await pg.wait_for_timeout(200)
        check(await pg.evaluate("__map.S.stroll")==True and await pg.get_attribute('#lyStroll','aria-pressed')=='true','it turns the stroller layer on')
        w=await pg.evaluate("(()=>{const b=[...document.querySelectorAll('#layersP button')];return b.every(x=>x.scrollWidth<=x.clientWidth+1)})()")
        check(w,'the five layer buttons fit their labels')
        n=await pg.evaluate("__map.PACK.approx.map(a=>a.k+':'+a.n)")
        check(sum(1 for x in n if x=='g:Concierge')==3 and 'g:Guest Services' in n and 'b:Stroller & wheelchair rental' in n and sum(1 for x in n if x=='e:Snacks')==2,f'places in the pack {n}')
        check(not errs,f'no page errors {errs}')
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
