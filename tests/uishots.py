# Interface screenshots for design reviews (before/after a UI pass): every main screen at phone sizes,
# dark and light. Run from tests/ with the site served at :8765:  python3 uishots.py OUTDIR [prefix]
# Writes OUTDIR/<screen>-<scheme>-<width>.png. Fixed clock (Dec 14, 2026, 10 AM park time) and mocked live data,
# so two runs of the same build give the same pictures.
import asyncio,json,datetime,os,sys
from helpers import route,SEED,GO
from playwright.async_api import async_playwright
OUT=sys.argv[1] if len(sys.argv)>1 else 'shots';os.makedirs(OUT,exist_ok=True)
URL='http://localhost:8765/index.html'
NAMES=["Stardust Racers","Constellation Carousel","Dragon Racer's Rally","Hiccup's Wing Gliders","Fyre Drill","Harry Potter and the Battle at the Ministry™","Mario Kart™: Bowser's Challenge","Mine-Cart Madness™","Yoshi's Adventure™"]
LIVE={"liveData":[{"name":n,"entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":15+i*10}}} for i,n in enumerate(NAMES)]}
SCHED={"schedule":[{"date":"2026-12-19","type":"OPERATING","openingTime":"2026-12-19T09:00:00-05:00","closingTime":"2026-12-19T21:00:00-05:00"}]}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u:
        return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(SCHED if '/schedule' in u else LIVE),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov' in u: return await rt.abort()
    return await route(rt)
VPS=[({'width':412,'height':915},'dark'),({'width':412,'height':915},'light'),({'width':375,'height':667},'light')]
# Other sizes, e.g. phones held sideways: UIVPS=915x412:dark,844x390:light python3 uishots.py OUTDIR
if os.environ.get('UIVPS'):
    VPS=[({'width':int(v.split(':')[0].split('x')[0]),'height':int(v.split(':')[0].split('x')[1])},v.split(':')[1]) for v in os.environ['UIVPS'].split(',')]
async def shot(pg,name,scheme,w):
    await pg.wait_for_timeout(450);await pg.screenshot(path=f'{OUT}/{name}-{scheme}-{w}.png')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for vp,scheme in VPS:
            w=vp['width']
            ctx=await b.new_context(viewport=vp,device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York',reduced_motion='reduce')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-14T10:00:00-05:00'))
            await pg.add_init_script(SEED);await pg.add_init_script("localStorage.setItem('epicMode','standby')")
            await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(2500)
            await shot(pg,'01-home-empty',scheme,w)
            await pg.click('#hAddV');await pg.wait_for_timeout(700)
            await shot(pg,'02-add-day',scheme,w)
            await pg.click('#hPage [data-d="2026-12-19"]');await pg.wait_for_timeout(300)
            await shot(pg,'03-add-park',scheme,w)
            await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(1000)
            await shot(pg,'04-plan-your-day',scheme,w)
            await pg.evaluate(GO);await pg.wait_for_timeout(900)
            await shot(pg,'05-home-visit',scheme,w)
            await pg.click('#hVis [data-edit="2026-12-19/epic-universe"]');await pg.wait_for_timeout(700)
            await shot(pg,'05b-edit-visit',scheme,w)
            await pg.click('#hBack');await pg.wait_for_timeout(600)
            await pg.click('#hVis [data-open="2026-12-19/epic-universe"]')
            for i in range(60):
                await pg.wait_for_timeout(400)
                if not await pg.is_visible('#loadmsg'): break
            await pg.wait_for_timeout(2500)
            await pg.evaluate("__map.pick(1)");await pg.wait_for_timeout(1500)
            await shot(pg,'06-map',scheme,w)
            await pg.click('#now');await pg.wait_for_timeout(500)
            await shot(pg,'07-stop-card',scheme,w)
            await pg.evaluate("document.getElementById('infoX').click()");await pg.wait_for_timeout(300)
            await pg.click('#lySetup');await pg.wait_for_timeout(700)
            await shot(pg,'08-my-day',scheme,w)
            for page in ('rides','meal','stops','marker','arlook'):
                if await pg.locator(f'[data-go="{page}"]').count():
                    await pg.click(f'[data-go="{page}"]');await pg.wait_for_timeout(500)
                    await shot(pg,f'09-my-day-{page}',scheme,w)
                    if page=='stops':
                        await pg.click('[data-addstop]');await pg.wait_for_timeout(500);await pg.evaluate("document.getElementById('setupBody').scrollTop=260");await pg.wait_for_timeout(200)
                        await shot(pg,'09-my-day-add',scheme,w);await pg.click('#setupBack');await pg.wait_for_timeout(300)
                    await pg.click('#setupBack');await pg.wait_for_timeout(300)
            await pg.evaluate("__map.closeSetup&&__map.closeSetup()");await pg.wait_for_timeout(400)
            await pg.click('#lyFind');await pg.wait_for_timeout(700)
            await shot(pg,'10-search',scheme,w)
            await pg.evaluate("document.getElementById('findX').click()");await pg.wait_for_timeout(300)
            await pg.click('#lyLayers');await pg.wait_for_timeout(600)
            await shot(pg,'11-layers',scheme,w)
            await pg.click('#lyLayers');await pg.wait_for_timeout(300)
            await pg.evaluate("__map.openRecap()");await pg.wait_for_timeout(600)
            await shot(pg,'12-recap',scheme,w)
            print(scheme,w,'errors:',errs[:3])
            await ctx.close()
        await b.close()
asyncio.run(main())
