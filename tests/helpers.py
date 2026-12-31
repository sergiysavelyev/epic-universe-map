import json,os,sys
# three.js r128 from /tmp/node_modules, else the app's own copy (cd apps/mobile && npm ci)
THREE=next((d for d in ('/tmp/node_modules/three',os.path.join(os.path.dirname(os.path.abspath(__file__)),'../apps/mobile/node_modules/three')) if os.path.isdir(d)),'/tmp/node_modules/three')
LOC={'three.min.js':THREE+'/build/three.min.js','GLTFLoader.js':THREE+'/examples/js/loaders/GLTFLoader.js'}
async def route(r):
    u=r.request.url
    for k,v in LOC.items():
        if u.endswith(k): return await r.fulfill(path=v,content_type='application/javascript')
    if 'fonts.g' in u: return await r.abort()
    await r.continue_()
# The 3D park is not drawn in a test unless areas.json says "draws" (or doesn't list it yet): software drawing takes half a second
# a picture on every core, all the time, and made the tests slow. A test marked "3d" reads where things stand, not the picture. Everything else runs as always: the plan, the model, the labels
# on the map, where things stand. A screenshot is still drawn. DRAW=1 draws all the time.
NODRAW="window.__noDraw=true;for(const C of [WebGLRenderingContext,WebGL2RenderingContext])for(const m of ['clear','drawElements','drawArrays','drawElementsInstanced','drawArraysInstanced']){const f=C.prototype[m];if(f)C.prototype[m]=function(...a){if(!window.__noDraw)return f.apply(this,a)}}"
# Pictures for people to look at (screenshots saved as a file) take 2 to 6 seconds each and no check reads them, so tests/run.py
# leaves them out (NOPICTURES=1) unless it gets --pictures. A test run by itself writes them.
PICTURES=not os.environ.get('NOPICTURES')
DRAWN="window.__noDraw=false;window.__map&&__map.req&&__map.req()" if PICTURES else "0"   # before a picture, in a test that uses NODRAW
def draws(test):
    a=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'areas.json'),encoding='utf-8'))
    return test not in a['browser'] or bool(a['browser'][test].get('draws'))
def setup_drawing(quiet):
    from playwright.async_api import Browser,Page
    context,page,shot=Browser.new_context,Browser.new_page,Page.screenshot
    async def new_context(self,**k): c=await context(self,**k);await c.add_init_script(NODRAW);return c
    async def new_page(self,**k): p=await page(self,**k);await p.add_init_script(NODRAW);return p
    async def screenshot(self,**k):
        if k.get('path') and not PICTURES: return b''
        # a test that turned drawing on by itself is left alone
        on=await self.evaluate("()=>{if(!window.__noDraw||!window.__map||!__map.req)return false;window.__noDraw=false;__map.req();return true}")
        if on: await self.wait_for_timeout(250)
        try: return await shot(self,**k)
        finally:
            if on: await self.evaluate("()=>{window.__noDraw=true}")
    Page.screenshot=screenshot
    if quiet: Browser.new_context,Browser.new_page=new_context,new_page
setup_drawing(not os.environ.get('DRAW') and not draws(os.path.basename(sys.argv[0])))
LIVEJ={"liveData":[
 {"name":"Dragon Racer's Rally","entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":35}}},
 {"name":"Hiccup's Wing Gliders","entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":55}}},
 {"name":"Fyre Drill","entityType":"ATTRACTION","status":"DOWN"},
 {"name":"The Untrainable Dragon","entityType":"SHOW","status":"OPERATING","showtimes":[{"startTime":"2099-01-01T11:10:00-05:00"},{"startTime":"2099-01-01T12:00:00-05:00"}]},
 {"name":"Harry Potter and the Battle at the Ministry™","entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":120}}},
 {"name":"Mario Kart™: Bowser's Challenge","entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":90}}}]}

async def route2(r):
    if 'themeparks.wiki' in r.request.url: return await r.fulfill(status=200,content_type='application/json',body=json.dumps(LIVEJ),headers={'access-control-allow-origin':'*'})
    return await route(r)

# Tests that are not about the first-run setup sheet start as a returning visitor with the default
# picks (every stop, arriving by car), so the sheet does not cover the map.
# The "Not everything fits" sheet (tests/fitday.py) opens by itself when a planned day runs past close; tests about other
# things set window.__keepFit=false through SEED so it stays out of their way (fitday.py tests it without SEED's hook).
FITOFF="new MutationObserver(()=>{const f=document.getElementById('fit');if(f&&!f.hidden&&!window.__keepFit)f.hidden=true}).observe(document,{subtree:true,attributes:true,attributeFilter:['hidden'],childList:true});"
SEED=FITOFF+"try{if(!localStorage.getItem('parkSetup:epic-universe'))localStorage.setItem('parkSetup:epic-universe',JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null}))}catch(e){}"

# The sheet's main button: a visit's first plan is a guided flow (one step per category, Next on each, Plan my day on the
# last), so GO taps it through to the end; elsewhere it taps it once (Add, Start over), or closes My day when there is none.
GO="(()=>{const s=document.getElementById('setup');for(let n=0;n<12&&!s.hidden;n++){const g=document.getElementById('setupGo'),w=s.classList.contains('wiz');if(g&&!g.hidden&&!g.disabled)g.click();else{document.getElementById('setupX').click();break}if(!w)break}})()"

# My day is a hub with pages (rides, meal, stops, add, where, arrive): go to one by tapping its row.
# In the guided first plan there is no hub: step with Next (or Back) to the page.
# a visit on the test day: notices and phone alerts only speak about a day the visitor planned (Sergiy 2026-12-22)
def visit(date,park='epic-universe'): return "if(!localStorage.getItem('parkVisits'))localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'%s',park:'%s'}]}))"%(date,park)
async def mday(pg,page='hub'):
    cur=lambda: pg.evaluate("document.getElementById('setup').dataset.page||'hub'")
    c=await cur()
    if await pg.evaluate("document.getElementById('setup').classList.contains('wiz')"):
        steps=await pg.evaluate("[...document.querySelectorAll('#setupSteps i')].length")
        for n in range(16):
            c=await cur()
            if c==page or page=='hub': return
            if c in ('add','where'): await pg.click('#setupBack');await pg.wait_for_timeout(150);continue
            order=['rides','meal','stops','arrive','lines','alerts']
            if page in order and c in order and order.index(page)<order.index(c): await pg.click('#setupBack')
            else: await pg.click('#setupGo')
            await pg.wait_for_timeout(200)
        return
    while c!='hub' and c!=page:
        await pg.click('#setupBack');await pg.wait_for_timeout(150);c=await cur()
    if page!='hub' and c!=page:
        await pg.click(f'[data-go="{page}"]');await pg.wait_for_timeout(200)
# the lists that pick a park: what the page shows, and what the packs in parks/ say (area with the most parks first, company,
# water parks last, then folder order), as [area, company, its other parks, its water parks]
PARKLISTS="(()=>{const o=[];let wet=0;for(const e of document.querySelectorAll('#hPage .pfold,#hPage .pwet,#hPage [data-peek],#hPage [data-pick]')){if(e.matches('.pfold')){o.push([...['.parea','.pgrp'].map(k=>e.querySelector(k).textContent),[],[]]);wet=0}else if(e.matches('.pwet'))wet=1;else o[o.length-1][2+wet].push(e.dataset.peek||e.dataset.pick)}return o})()"
def parkgroups():
    import glob,json,os
    P=[json.load(open(f,encoding='utf-8')) for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../parks/*/park.json')))];n={}
    for d in P: n[d['area']]=n.get(d['area'],0)+1
    return [[a,g,*[[d['id'] for d in P if (d['area'],d['group'],bool(d.get('waterPark')))==(a,g,w)] for w in (False,True)]] for a in sorted(n,key=lambda a:-n[a]) for g in sorted({d['group'] for d in P if d['area']==a})]

# pick a time on the wheels: tap the field, roll each wheel there, Done. t = "HH:MM"
async def pickt(pg,sel,t):
    await pg.locator(sel).scroll_into_view_if_needed();await pg.click(sel);await pg.wait_for_selector('#tPick.in');await pg.wait_for_timeout(350)
    await rollt(pg,t);await pg.wait_for_timeout(400);await pg.click('#tPick .tgo');await pg.wait_for_selector('#tPick',state='hidden')
async def rollt(pg,t):
    h,m=map(int,t.split(':'))
    await pg.evaluate("""([h,m])=>{const W=k=>document.querySelector(`#tPick [data-w="${k}"]`),p=!!W('p'),go=(k,x)=>{const e=W(k),s=[...e.querySelectorAll('span')],n=s.findIndex((q,i)=>q.textContent===x&&i>=s.length/3);
        if(n<0)throw Error('no '+x);e.scrollTop=n*s[0].offsetHeight};
        go('h',p?String(h%12||12):String(h).padStart(2,'0'));go('m',String(m).padStart(2,'0'));if(p){const e=W('p');e.scrollTop=h<12?0:999}}""",[h,m])
