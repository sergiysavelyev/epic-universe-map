# Two parks in one app: from Home (Epic Universe's page) add a day at Animal Kingdom, plan it with Lightning Lane passes,
# early entry by hotel, booked return times; Home shows both parks' days and opens each on its own page; the app starts on
# the page of the next visit. Run from tests/ with the site served at :8765. Writes two_*.png.
import asyncio,datetime,os,sys
from helpers import route,FITOFF
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/')
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u or 'weather.gov' in u: return await rt.abort()
    return await route(rt)
# the 3D park is only drawn for the screenshots (software drawing is slow and nothing here depends on it)
NODRAW="window.__noDraw=true;for(const C of [WebGLRenderingContext,WebGL2RenderingContext])for(const m of ['drawElements','drawArrays','drawElementsInstanced','drawArraysInstanced']){const f=C.prototype[m];if(f)C.prototype[m]=function(...a){if(!window.__noDraw)return f.apply(this,a)}}"
VPS=[({'width':412,'height':915},'dark'),({'width':375,'height':667},'light')][:int(sys.argv[1]) if len(sys.argv)>1 else 2]
async def run(b,vp,scheme):
    w=vp['width'];ctx=await b.new_context(viewport=vp,device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York')
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-21T10:00:00-05:00'))
    await pg.add_init_script(NODRAW);await pg.add_init_script(FITOFF);await pg.route('**/*',r)
    ev=pg.evaluate
    async def tick(ms=600):
        await pg.clock.run_for(ms);await pg.wait_for_timeout(60)
    async def shot(name):
        await ev("window.__noDraw=false;window.__map&&__map.req&&__map.req()");await pg.clock.run_for(50);await pg.screenshot(path=f'{name}_{w}.png');await ev("window.__noDraw=true")
    async def tap(sel):
        await pg.click(sel);await tick()
    await pg.goto(BASE+'index.html');await tick()
    # add a visit: Dec 30 at the other park
    await tap('#hAddV');await tap('#hPage [data-d="2026-12-30"]')
    await shot('two_pick')
    async with pg.expect_navigation(url='**/animal-kingdom.html*'): await pg.click('#hPage [data-pick="animal-kingdom"]')
    await pg.wait_for_function('window.__map');await tick(1200)
    check(await ev("__map.PACK.id")=='animal-kingdom' and not await ev("document.getElementById('setup').hidden"),f'{w}: picking Animal Kingdom opens its own page in the planning steps')
    check(await ev("__map.VDAY.date")=='2026-12-30','for the picked day')
    await shot('two_rides')
    n=await ev("document.querySelectorAll('#setupBody input[data-id]:checked').length");check(n==12,f'12 picks ticked to begin with ({n})')
    page=lambda: ev("document.getElementById('setup').dataset.page")
    while await page()!='arrive': await tap('#setupGo')
    await tap('#setupBody [name="stay"][value="lodge"]');await shot('two_stay')
    check(await ev("document.querySelector('[name=\"arr\"]:checked').value")=='bus','a Disney hotel comes by bus')
    while await page()!='lines': await tap('#setupGo')
    check(await ev("document.querySelectorAll('#setupBody [data-pass]').length")==3,'three passes to pick from')
    await tap('#setupBody [data-pass="premier"]');await tap('#setupBody [data-pass="multi"]')
    check(await ev("[...document.querySelectorAll('[data-pass]:checked')].map(x=>x.dataset.pass).join()")=='multi','Premier Pass and Multi Pass rule each other out')
    await tap('#setupBody [data-pass="single"]')
    await ev("(()=>{const e=document.querySelector('#setupBody [data-pt=\"navi\"]');e.value='11:00';e.dispatchEvent(new Event('change',{bubbles:true}))})()");await tick()
    await shot('two_passes')
    check('7 days before you check in' in await ev("document.getElementById('setupBody').textContent"),'says when booking opens for hotel guests')
    for i in range(4):
        if await ev("document.getElementById('setup').hidden"): break
        await tap('#setupGo')
    await tick(1500);await shot('two_home')
    P=await ev("""(()=>{const m=__map,I=m.PLANINFO,out={};for(const k in I.det){const id=m.CSTOPS[k].id,d=I.det[k],s=I.st[k];out[id]={arr:d.arr,start:d.start,ps:s.ps?s.ps.kind:null}}return {out,book:I.book,open:m.HOURS.open,reg:m.HOURS.regOpen,close:m.HOURS.regClose,seq:m.STOPS.map(s=>s.id)}})()""")
    o=P['out'];check(P['open']==450 and P['reg']==480,'early entry from 7:30 AM at the lodge')
    check(o['navi']['ps']=='booked' and 660<=o['navi']['start']<=720,f"the booked 11 AM return is kept ({o['navi']})")
    check(P['book']['now'][0]=='fop' and len(P['book']['now'])==3,f"what to book: Flight of Passage and two more Multi Pass rides ({P['book']})")
    first=min(o,key=lambda k:o[k]['arr']);check(first in('everest','zootopia','fop','navi'),f'starts with a ride open in early entry ({first})')
    check(all(o[k]['start']>=480 for k in o if o[k]['ps']),'passes are not used before the regular opening')
    check(o['gorilla']['start']>=510,'the trail waits for its opening time, also when planned later in the day')
    check(o['train']['start']<=870 and o['kali']['start']>=540,'the last train and the later opening rides are respected')
    print(P['seq'])
    # My day: what to book, and the row
    await tap('.vgo');await tick(1500);check(await ev("location.hash")=='#map','the day opens on the map')
    await shot('two_map')
    await tap('#lySetup');t=await ev("document.getElementById('plan').textContent");check('Book next' in t and 'Multi Pass, Single Pass' in t,t[:260]);await shot('two_myday')
    await tap('#plan [data-go="lines"]');check(await page()=='lines','Set return times opens the passes');await ev('__map.closeSetup()');await tick()
    # a day at the first park from here
    await tap('#lyHome');await tick(800);await tap('#hAddV')
    await tap('#hPage [data-d="2026-12-28"]')
    async with pg.expect_navigation(url='**/index.html*'): await pg.click('#hPage [data-pick="epic-universe"]')
    await pg.wait_for_function('window.__map');await tick(1000)
    check(await ev("__map.PACK.id")=='epic-universe' and await page()=='rides','Epic Universe plans on its own page')
    for i in range(9):
        if await ev("document.getElementById('setup').hidden"): break
        await tap('#setupGo')
    await tick(1200)
    # Home shows the other park's day from its last plan; a tap opens it at that stop
    await tap('#hWeek [data-day="2026-12-30"]');rows=await ev("document.querySelectorAll('#hVis [data-far]').length");check(rows>=12,f'the Animal Kingdom day shows on Home ({rows} stops)')
    await shot('two_far')
    async with pg.expect_navigation(url='**/animal-kingdom.html*'): await pg.click('#hVis [data-far="2"]')
    await pg.wait_for_function('window.__map');await tick(1200)
    check(await ev("location.hash")=='#map' and await ev("__map.S.step")==2,'a tap on a stop opens that park\'s map at it')
    # a cold start opens the page of the next visit (Dec 28 at Epic Universe)
    await pg.goto('about:blank');await pg.goto(BASE+'animal-kingdom.html');await pg.wait_for_function('window.__map&&__map.PACK.id==="epic-universe"');check(True,'the app starts on the park of the next visit')
    check(not errs,f'no script errors {errs[:3]}');await ctx.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        await asyncio.gather(*[run(b,vp,s) for vp,s in VPS]);await b.close()
if __name__=='__main__':
    asyncio.run(main());sys.exit(0 if ok else 1)
