# Distances follow the phone's region (miles/feet in the US, km/m elsewhere), and the day's walked total adds an
# estimate for walking through each finished ride's line and exit. Run from tests/ with the site served at :8765.
import asyncio,re
from helpers import route,SEED
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def run(b,loc):
    c=await b.new_context(viewport={'width':412,'height':915},locale=loc)
    pg=await c.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.route('**/*',route);await pg.add_init_script(SEED)
    await pg.goto(URL);await pg.wait_for_timeout(3500)
    r=await pg.evaluate("""(()=>{const S=__map.STEPS,k=S.findIndex((s,i)=>i>0&&s.type!=='show'&&s.type!=='food'&&!s.own);
      __map.markDone(0);__map.markDone(k);const st=__map.recapStats();__map.openRecap();
      return {k,inR:st.inRide,paths:st.paths,m:st.m,txt:document.getElementById('recap').innerText,ride:__map.rideWalkM(k)}})()""")
    await c.close();return r,errs
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        us,e1=await run(b,'en-US');de,e2=await run(b,'de-DE')
        check(us['inR']>0 and us['m']==us['paths']+us['inR'],f"a finished ride adds its walk through the line and exit ({us['inR']} m)")
        check('mi walked' in us['txt'] and 'through ride lines and exits (estimated)' in us['txt'] and re.search(r' (ft|mi) through',us['txt']),'US phone: miles walked, the ride part in feet or miles, marked estimated')
        check('km walked' in de['txt'] and ' m through ride lines' in de['txt'],'German phone: km walked, metres for the ride part')
        check(not e1 and not e2,f'no page errors {e1+e2}')
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
