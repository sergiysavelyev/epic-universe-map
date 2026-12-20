# Sergiy 2026-12-20: when guests leave, the centre gate between the two security canopies at the main entrance is
# closed; the exits are on the sides. Pack closedWalks makes that stretch costly, so walks out go round the plaza ring.
# Same round: the compass map swung left and right on a slight turn of the phone; small wobbles now leave it still,
# a real turn glides there. Run from tests/ with the site served at :8765.
import asyncio,math
from helpers import route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
GATE=[662,698]
ORI="(a=>window.dispatchEvent(new DeviceOrientationEvent('deviceorientationabsolute',{alpha:a,beta:0,gamma:0,absolute:true})))"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        pg=await b.new_page(viewport={'width':412,'height':915});errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.add_init_script(SEED);await pg.route('**/*',route);await pg.goto(URL);await pg.wait_for_timeout(6000)
        cw=await pg.evaluate("__map.PACK.closedWalks");check(bool(cw),'the park pack lists the closed centre gate')
        for a,z in (([600,640],[760,800]),([640,660],[740,790])):
            r=await pg.evaluate(f"__map.walkRoute({a},{z})");d=min(math.dist(q,GATE) for q in r['path'])
            print(a,'->',z,r['m'],'m, nearest to the centre gate',round(d,1),'m')
            check(d>6,'the walk out goes round the side, not through the centre gate')
        # compass: a small wobble leaves the map still, a real turn glides there
        await pg.click('#compass')
        for _ in range(3):
            for a in (0,3,0,357,2):await pg.evaluate(f"{ORI}({a})");await pg.wait_for_timeout(60)
        await pg.wait_for_timeout(500)
        a0=await pg.evaluate("__map.cam.a*180/Math.PI");print('after wobble',round(a0,2))
        check(abs(((a0+540)%360)-180)<1.5,'a slight wobble of the phone does not swing the map')
        for _ in range(12):await pg.evaluate(f"{ORI}(270)");await pg.wait_for_timeout(100)
        await pg.wait_for_timeout(1500)
        a1=(await pg.evaluate("__map.cam.a*180/Math.PI"))%360;print('after turning 90',round(a1,1))
        check(abs(a1-270)<6 or abs(a1+90)<6,'a real turn of the phone turns the map')
        check(not errs,'no page errors '+str(errs))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
