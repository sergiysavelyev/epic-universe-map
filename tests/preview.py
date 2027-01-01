# Preview a park from Home: the map with no visit. Nothing about visits is saved or changed, the plan's own controls are
# off, and an open visit comes back exactly as it was. Run from tests/ with the site served at :8765.
# SHOTS=dir python3 preview.py also writes pictures (dark/light, portrait/landscape) with mocked waits.
import asyncio,datetime,json,os,sys
from helpers import route,SEED,GO,LIVEJ,PARKLISTS,parkgroups
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html';ok=True;SHOTS=os.environ.get('SHOTS')
BACK="window.__exit=0;window.__cbs=[];window.Capacitor={isNativePlatform:()=>true,Plugins:{App:{addListener:(n,f)=>{if(n==='backButton')__cbs.push(f)},exitApp:()=>{__exit++}}}};"
def check(c,m):
    global ok;ok=ok and bool(c);print(('PASS ' if c else 'FAIL ')+m,flush=True)
async def live(r):
    if 'themeparks.wiki' in r.request.url and '/live' in r.request.url: return await r.fulfill(status=200,content_type='application/json',body=json.dumps(LIVEJ),headers={'access-control-allow-origin':'*'})
    if 'themeparks.wiki' in r.request.url or 'weather.gov' in r.request.url: return await r.abort()
    return await route(r)
# everything saved about visits (not the live, weather and hours caches)
SAVED="JSON.stringify(Object.keys(localStorage).filter(k=>!/^(parkLive|parkSched|wx|mapNav)/.test(k)).sort().map(k=>[k,localStorage[k]]))"
VIS="id=>{const e=document.getElementById(id);return !!e&&e.getClientRects().length>0}"
async def ready(pg):
    for _ in range(60):
        await pg.wait_for_timeout(300)
        if not await pg.is_visible('#loadmsg'): break
    await pg.wait_for_timeout(900)
async def start(b,vp,scheme='dark',scale=1,native=False):
    ctx=await b.new_context(viewport=vp,device_scale_factor=scale,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York',reduced_motion='reduce')
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-22T11:00:00-05:00'))
    if native: await pg.add_init_script(BACK)
    await pg.add_init_script(SEED);await pg.route('**/*',live);await pg.goto(URL);await pg.wait_for_timeout(1800);return pg,errs
async def add(pg,d):
    await pg.click('#hAddV');await pg.wait_for_timeout(600)
    if await pg.locator(f'#hPage [data-d="{d}"]').count(): await pg.click(f'#hPage [data-d="{d}"]');await pg.wait_for_timeout(250)
    await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(800);await pg.evaluate(GO);await pg.wait_for_timeout(900)
async def peek(pg):
    await pg.click('#hPeek');await pg.wait_for_timeout(600);await pg.click('#hPage [data-peek="epic-universe"]');await ready(pg)

async def novisit(b):
    pg,errs=await start(b,{'width':412,'height':915});a=await pg.evaluate(SAVED)
    check(await pg.evaluate("document.querySelector('#hPeek .pt').getClientRects().length")==1,'nothing planned: the button has its name')
    await pg.click('#hPeek');await pg.wait_for_timeout(600)
    check(await pg.inner_text('#hPageH')=='Preview a park' and await pg.locator('#hPage [data-peek]').count()>=1,'a page to pick the park')
    want=parkgroups();check(len(want)>1 and await pg.evaluate(PARKLISTS)==want,f'parks are listed by the company that runs them {[g[0] for g in want]}')
    c=await pg.evaluate("[...document.querySelectorAll('#hPage .pfold')].map(f=>[f.querySelector('.pgrp').textContent,getComputedStyle(f.querySelector('h3')).color])");check(len(set(map(tuple,c)))==len({g for g,_ in c})==len({k for _,k in c}),f'each company has one colour of its own {c}')
    for w in (360,375,412):
        await pg.set_viewport_size({'width':w,'height':800});r=await pg.evaluate("(()=>{const t=[...document.querySelectorAll('#hPage .ptile')].map(e=>[e.getBoundingClientRect(),e.scrollWidth-e.clientWidth]);return [Math.min(...t.map(x=>Math.min(x[0].width,x[0].height))),Math.max(...t.map(x=>x[1])),new Set(t.slice(0,4).map(x=>x[0].top)).size,document.getElementById('hPage').scrollWidth-innerWidth]})()")
        check(r[0]>=44 and r[1]<=0 and r[2]==1 and r[3]<=0,f'{w} px: four parks in a row, names inside, easy to tap {r}')
    await pg.set_viewport_size({'width':412,'height':915})
    await pg.evaluate("history.back()");await pg.wait_for_timeout(600);check(await pg.evaluate("!document.getElementById('home').hidden&&!location.hash"),'Back from the park page: Home')
    await peek(pg)
    check(await pg.evaluate("location.hash==='#preview'&&__map.S.pre&&document.getElementById('home').hidden"),'the map opens as a preview')
    for i in ('strip','next','prev','done','lySetup','arB','setup','info','fit'): check(not await pg.evaluate(VIS,i),f'#{i} is not shown')
    for i in ('lyHome','lyFind','lyLayers','tilt','nightB','loc','compass'): check(await pg.evaluate(VIS,i),f'#{i} is there')
    check(await pg.evaluate("__map.activePaths().length")==0,'no route')
    n=await pg.evaluate("[__map.PRE.pins.length,__map.PACK.attractions.filter(a=>a.kind!=='meal').length,__map.PRE.pins.filter(a=>a._pc).length]");check(n[0]==n[1]==n[2],f'every ride and show is on the map {n}')
    check('Epic Universe' in await pg.inner_text('#now') and 'Preview' in await pg.inner_text('#now'),'the bar names the park and says Preview')
    await pg.evaluate("(()=>{const b=document.getElementById('bar'),ev=(t,y)=>{const o=new Touch({identifier:1,target:b,clientX:200,clientY:y});b.dispatchEvent(new TouchEvent(t,{touches:t==='touchend'?[]:[o],changedTouches:[o],bubbles:true,cancelable:true}))};ev('touchstart',800);ev('touchend',700)})()")
    check(not await pg.evaluate("document.getElementById('info').classList.contains('open')"),'swiping the bar up opens no stop card')
    p=await pg.evaluate("__map.PRE.pins.find(a=>a.id==='mario')._pc")
    await pg.touchscreen.tap(p[0],p[1]);await pg.wait_for_timeout(500);t=await pg.inner_text('#pop')
    check('Mario Kart' in t and '90 min posted wait' in t and '40 in' in t,'tap a ride: '+t.replace('\n',' | '));check(await pg.locator('#pop button.go').count()==0,'its card has no Go there')
    await pg.evaluate("__map.closeTop()");check(await pg.evaluate("getComputedStyle(document.getElementById('pop')).display")=='none','Back closes the card first')
    await pg.click('#lyFind');await pg.wait_for_timeout(300);await pg.fill('#fq','werewolf');await pg.wait_for_timeout(200)
    check(not await pg.locator('#fres .fadd').first.is_visible(),'search has no add button');await pg.click('#fres .fgo');await pg.wait_for_timeout(700)
    q=await pg.evaluate("(()=>{const a=__map.PRE.pins.find(a=>a.id==='werewolf')._pc;return [a[0],a[1],innerWidth,innerHeight]})()")
    check('Werewolf' in await pg.inner_text('#pop') and 0<q[0]<q[2] and 0<q[1]<q[3],f'a search result goes there and opens its card {q}')
    await pg.click('#lyLayers');await pg.wait_for_timeout(200);check(not await pg.evaluate(VIS,'lyAll'),'Layers has no All stops');await pg.click('#lyFood');await pg.wait_for_timeout(400)
    f=await pg.evaluate("__map.TAPS.length");check(f>0,'food shows on the map')
    await pg.evaluate("__map.openPlacePop({n:'Meteor Astropub',k:'Food',xy:(__map.DEST.find(d=>/Meteor/.test(d.n))||{xy:[0,0]}).xy})");check(await pg.locator('#pop button.go').count()==0,'a food card has no Go there')
    await pg.reload();await ready(pg);check(await pg.evaluate("location.hash==='#preview'&&__map.S.pre"),'a reload stays in the preview')
    await pg.click('#lyHome');await pg.wait_for_timeout(700)
    check(await pg.evaluate("!document.getElementById('home').hidden&&!__map.S.pre&&!location.hash"),'Home ends the preview');check(await pg.evaluate("HOME.visits.visits.length")==0 and await pg.evaluate(SAVED)==a,'no visit and nothing saved')
    check(not errs,'no page errors '+str(errs[:3]));await pg.context.close()

async def withvisit(b):
    pg,errs=await start(b,{'width':412,'height':915},native=True);await add(pg,'2026-12-22')
    # a day with a visit: two small icons beside the month, the plus over the pencil, no bottom row (Sergiy 2026-12-24)
    r=await pg.evaluate("['#hPeek','#hAddV','#hVis .ved','#hWeek .mpk','#hWeek .wd b','#hVis'].map(q=>{const r=document.querySelector(q).getBoundingClientRect();return [r.left,r.top,r.right,r.bottom].map(Math.round)})")
    pk,ad,ved,mon,num,vis=r
    check(all(b[2]-b[0]==44 and b[3]-b[1]==44 for b in (pk,ad)) and not await pg.locator('#hPeek .pt').is_visible() and not await pg.locator('#hAddV .vt').is_visible(),f'with a visit both are small icons {pk} {ad}')
    check(mon[2]<pk[0] and pk[2]<=ad[0] and ad[2]==ved[2] and ad[3]<=num[1],f'they sit beside the month, clear of the days, the plus over the pencil {r}')
    check(vis[3]==915,f'the plan runs to the bottom of the screen {vis}')
    await pg.evaluate("document.getElementById('hVis').scrollTop=1e5");await pg.wait_for_timeout(200)
    check(await pg.evaluate("(()=>{const l=[...document.querySelectorAll('#hVis .tl>li')].pop().getBoundingClientRect();return l.bottom<=innerHeight-12})()"),'the last stop scrolls clear of the edge')
    await pg.click('#hAddV');await pg.wait_for_timeout(600);check(await pg.inner_text('#hPageH')=='Pick a day' and 'Preview' not in await pg.inner_text('#hPage'),'the plus opens the calendar, with no Preview in it')
    await pg.evaluate("history.back()");await pg.wait_for_timeout(600)
    # live updates re-plan the day: the first ones after a new plan can still change its order (the planner then holds the next stop),
    # so let it settle on Home; what changes after this comes from the preview
    for _ in range(3): await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(300)
    await pg.click('#hVis .vgo');await ready(pg);await pg.evaluate("__map.pick(3)");await pg.wait_for_timeout(500)
    await pg.evaluate("Object.assign(__map.cam,{x:300,y:300,s:2.2,t:0});__map.S.shop=true;__map.req()")
    ST="JSON.stringify({c:__map.cam,s:__map.S.step,v:__map.VDAY,o:__map.STOPS.map(x=>x.id),f:__map.S.food,h:__map.S.shop,w:__map.S.wc,a:__map.S.all,b:document.getElementById('now').innerText})"
    z=await pg.evaluate(ST);a=await pg.evaluate(SAVED)
    await pg.evaluate("history.back()");await pg.wait_for_timeout(600);await peek(pg)
    check(await pg.evaluate("__map.S.pre&&__map.activePaths().length===0&&__map.VDAY.date==='2026-12-22'"),'preview over a visit: no route')
    await pg.click('#lyLayers');await pg.click('#lyFood');await pg.click('#tilt')
    await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(500);check(await pg.evaluate("__map.S.pre&&/Preview/.test(document.getElementById('now').innerText)"),'a live update keeps the preview')
    await pg.evaluate("__map.checkNudges()");check(not await pg.evaluate("document.getElementById('toast').classList.contains('show')"),'no plan messages over it')
    await pg.evaluate("__map.closeTop()")
    # Android Back: the open card first, then Home, without leaving the app
    p=await pg.evaluate("__map.PRE.pins.find(a=>a._pc&&a._pc[0]>40&&a._pc[0]<330&&a._pc[1]>120&&a._pc[1]<700)._pc");await pg.touchscreen.tap(p[0],p[1]);await pg.wait_for_timeout(300)
    await pg.evaluate("__cbs.forEach(f=>f())");await pg.wait_for_timeout(500);check(await pg.evaluate("__map.S.pre&&document.getElementById('pop').style.display==='none'"),'phone Back closes the card')
    await pg.evaluate("__cbs.forEach(f=>f())");await pg.wait_for_timeout(700);check(await pg.evaluate("!document.getElementById('home').hidden&&!__map.S.pre&&__exit===0"),'phone Back again: Home')
    check(await pg.evaluate(SAVED)==a,'the visit and its plan are untouched')
    await pg.click('#hVis .vgo');await pg.wait_for_timeout(1200);y=await pg.evaluate(ST);check(y==z,'the visit map is as it was left'+('' if y==z else f'\n {z}\n {y}'))
    for i in ('strip','done','lySetup','arB'): check(await pg.evaluate(VIS,i),f'#{i} is back')
    check(await pg.evaluate("__map.activePaths().length")>0,'the route is back')
    # a notification's Show map leaves the preview for the visit
    await pg.evaluate("history.back()");await pg.wait_for_timeout(600);await peek(pg);await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(500)
    check(await pg.evaluate("location.hash==='#map'&&!__map.S.pre"),'Show map from a notification opens the visit');await pg.evaluate("history.back()");await pg.wait_for_timeout(600)
    check(await pg.evaluate("!document.getElementById('home').hidden"),'then Back is Home')
    check(not errs,'no page errors '+str(errs[:3]));await pg.context.close()

async def shots(b,vp,scheme):
    pg,errs=await start(b,vp,scheme,2);n=f"{scheme}-{vp['width']}";s=lambda k:pg.screenshot(path=f'{SHOTS}/{k}-{n}.png')
    await s('1-home-empty');await pg.click('#hPeek');await pg.wait_for_timeout(700);await s('2-pick-park');await pg.click('#hPage [data-peek]');await ready(pg);await s('3-preview')
    await pg.evaluate("document.getElementById('lyFind').click()");await pg.fill('#fq','mario kart');await pg.click('#fres .fgo');await pg.wait_for_timeout(900);await s('4-ride')
    await pg.evaluate("history.back()");await pg.wait_for_timeout(600);await add(pg,'2026-12-23');await pg.wait_for_timeout(6500);await s('5-home-visit');check(not errs,n+' shots');await pg.context.close()

async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        if SHOTS:
            os.makedirs(SHOTS,exist_ok=True)
            for v in (os.environ.get('UIVPS') or '412x915:dark,375x667:light,915x412:dark,667x375:light').split(','):
                z,c=v.split(':');w,h=map(int,z.split('x'));await shots(b,{'width':w,'height':h},c)
        else: await asyncio.gather(novisit(b),withvisit(b))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
