# Home with visits to two parks: each park's day looks, reads and works the same whichever park's page is open
# (Sergiy 2026-12-24: "fix all found issues and inconsistencies between park when multiple are added").
# Fixed clock: Mon Dec 28 2026, 2 PM, on the day of the Hollywood Studios visit; Animal Kingdom is the day after.
# Run from tests/ with the site served at :8765; ONLY=rows,fresh,past,alerts runs parts.
import asyncio,datetime,json,os,sys
from helpers import FITOFF,PARKLISTS,parkgroups
from twoparks import NODRAW,r
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/');HS,AK='hollywood-studios','animal-kingdom'
ONLY=[x for x in os.environ.get('ONLY','').split(',') if x];ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
def seed(visits,extra=''):
    # every visit has been planned (default picks), as after the planning steps; about:blank has no storage
    t=datetime.date(2026,12,24).isoformat();extra=''.join("localStorage.setItem('parkSetup:%s:%s','{\"v\":1,\"rides\":null}');localStorage.setItem('parkSetup:%s','{\"v\":1,\"rides\":null}');"%(p,d,p) for d,p in visits if d>=t)+extra
    return "if(location.protocol!=='about:'&&!localStorage.getItem('parkVisits')){localStorage.setItem('parkVisits','%s');localStorage.setItem('parkVisitsSeeded','1');%s}"%(json.dumps({'v':1,'visits':[{'date':d,'park':p} for d,p in visits]}),extra)
TWO=[('2026-12-28',HS),('2026-12-29',AK)]
# a phone's alerts, replaced by a recorder; done = what was marked done on the lock screen
FAKE="""window.__pa={calls:[],L:{},done:[]};const st=()=>Promise.resolve({notify:true,location:true,precise:true,running:true,stopped:''});
window.Capacitor={isNativePlatform:()=>true,Plugins:{ParkAlerts:{addListener:(n,f)=>{(__pa.L[n]=__pa.L[n]||[]).push(f);return Promise.resolve({remove(){}})},status:st,
 requestNotify:st,requestLocation:st,keepAwake:st,start:c=>{__pa.calls.push('start '+c.park);return st()},stop:()=>{__pa.calls.push('stop');return st()},
 takeDone:()=>{const l=__pa.done;__pa.done=[];return Promise.resolve({list:l})},takeOpen:()=>Promise.resolve({})}}};"""
# the day line as a person sees it: every row's words, height, colour and state, without the wiring behind it
LINE="""()=>[...document.querySelectorAll('#hVis .tl>li')].map(li=>{const q=li.querySelector('.pill');return [li.className,li.innerText.replace(/\\s+/g,' ').trim(),q?q.style.height+' '+q.style.background+' '+q.innerHTML.length:li.style.height,!!li.querySelector('.tlk'),li.matches('.nfh')].join(' | ')})"""
async def page(b,w,scheme,now,*scripts):
    ctx=await b.new_context(viewport={'width':w,'height':915 if w>400 else 667},color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York')
    ctx.set_default_timeout(15000);pg=await ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat(now))
    for s in (NODRAW,FITOFF)+scripts: await pg.add_init_script(s)
    await pg.route('**/*',r);return pg
async def ready(pg,park,ms=1200):
    await pg.wait_for_function(f"window.__map&&__map.PACK.id==='{park}'");await pg.wait_for_timeout(ms)
async def day(pg,d,ms=1900):
    await pg.evaluate("d=>{const b=document.querySelector('#hWeek [data-day=\"'+d+'\"]');if(!b.classList.contains('sel'))b.click()}",d);await pg.wait_for_timeout(ms)
async def go(pg,d,park):          # to that park's page and back to its Home
    await day(pg,d,200);await pg.click('#hVis .vgo');await ready(pg,park);await pg.evaluate("document.getElementById('lyHome').click()");await pg.wait_for_timeout(700)
line=lambda pg:pg.evaluate(LINE)
def same(a,b): return len(a)==len(b) and all(x==y for x,y in zip(a,b))
def diff(a,b): return [(x,y) for x,y in zip(a,b) if x!=y][:2] or (len(a),len(b))
async def rows(b,w,scheme):
    pg=await page(b,w,scheme,'2026-12-28T14:00:00-05:00',seed(TWO));ev=pg.evaluate
    await pg.goto(BASE+HS+'.html');await ready(pg,HS)
    await ev("__map.markDone(1)");await pg.wait_for_timeout(300);await ev("__map.lockStopAt(4)");await ev("HOME.redraw()");await pg.wait_for_timeout(1500)
    a=await line(pg);t=' '.join(a)
    check('nowl' in t and 'dn |' in t and 'true | false' in t,f'{w} own page: the day has a Now line, a done stop and a locked one')
    print('   won\'t fit row:', any('fit before' in x for x in a))
    await go(pg,'2026-12-29',AK);k=await line(pg);await day(pg,'2026-12-28');f=await line(pg)
    check(await ev("!!document.querySelector('#hVis [data-far]')") and same(a,f),f'{w} today\'s park reads the same from the other page ({len(f)} rows) {"" if same(a,f) else diff(a,f)}')
    if w==412: await pg.screenshot(path='homeparks_far.png')
    # a change made on the map, then the app is closed: the other page shows it too
    await day(pg,'2026-12-29',500);nm=await ev("(()=>{document.querySelector('#hVis .vgo').click();const n=__map.STEPS[3].short;__map.dropStopAt(3);return n})()");await pg.wait_for_timeout(400)
    await pg.goto('about:blank');await pg.goto(BASE+HS+'.html');await ready(pg,HS);await day(pg,'2026-12-29');z=await line(pg)
    check(len(z)<len(k) and not any(nm+' ' in x for x in z),f'{w} a stop removed on the map ({nm}) is gone from the other page')
    if any('fit before' in x for x in a):
        await go(pg,'2026-12-29',AK);await day(pg,'2026-12-28',300);await ev("window.__keepFit=true");await pg.add_init_script("window.__keepFit=true")
        await pg.click('#hVis .nfh button');await ready(pg,HS)
        try: await pg.wait_for_function("!document.getElementById('fit').hidden",timeout=6000);shown=True
        except Exception: shown=False;print('   ',await ev("[__map.fitOpen,window.__keepFit,__map.VDAY.date,document.querySelectorAll('#hVis .nfh').length,document.querySelector('#hWeek .sel').dataset.day,document.getElementById('setup').hidden,localStorage.getItem('parkFit:hollywood-studios:2026-12-28')]"))
        check(shown and await ev("__map.VDAY.date")=='2026-12-28',f'{w} Choose opens the list of what to skip on that park\'s page')
    check(not pg.errs,f'{w} no script errors {pg.errs[:3]}');await pg.context.close()
async def fresh(b,w,scheme):
    pg=await page(b,w,scheme,'2026-12-24T10:00:00-05:00',seed([('2026-12-28',HS)]));ev=pg.evaluate
    await pg.goto(BASE+HS+'.html');await ready(pg,HS)
    dots=lambda:ev("[...document.querySelectorAll('#hPage .hgrid [data-d]')].map(x=>x.getAttribute('aria-label').replace(/:.*?(?=\\. Exp)/,'')).join('|')")
    await ev("(()=>{const S=__map.SETUP;S.riderIn=40;S.needs=['dry'];__map.dropStopAt(2)})()")   # any change saves the day's picks
    await pg.click('#hAddV');await pg.wait_for_timeout(500);h=await dots();check('Expected crowd' in h,f'{w} the add calendar shows expected crowds')
    await pg.click('#hPage [data-d="2026-12-30"]');await pg.wait_for_timeout(300)
    check(await ev("(()=>{const a=[...document.querySelectorAll('#hPage [data-pick]')],shut=a.filter(x=>__map.parkShut(x.dataset.pick,'2026-12-30'));return a.length>=4&&shut.every(x=>/Closed/.test(x.textContent)&&!x.querySelector('.cr'))&&a.filter(x=>!shut.includes(x)).every(x=>x.querySelector('.pcr .cr'))&&shut.length<a.length/2})()"),f'{w} each park shows its own expected crowd for the day, a closed one says so')
    check(await ev(PARKLISTS)==parkgroups(),f'{w} parks are listed by the company that runs them')
    await pg.screenshot(path=f'homeparks_pick_{w}.png')
    await pg.click(f'#hPage [data-pick="{AK}"]');await ready(pg,AK)
    s=await ev("({h:__map.SETUP.riderIn,n:__map.SETUP.needs,g:JSON.parse(localStorage.getItem('parkGroup'))})")
    check(s['h']==38 and s['n']==['dry'],f'{w} the shortest rider and access needs come along to the next park ({s})')
    for i in range(12):
        if await ev("document.getElementById('setup').hidden"): break
        await pg.click('#setupGo');await pg.wait_for_timeout(250)
    await pg.wait_for_timeout(1200);g=await ev("JSON.parse(localStorage.getItem('parkGroup')).riderIn");check(g==40,f'{w} and the exact answer is kept for the others ({g})')
    await pg.evaluate("document.getElementById('hToast').classList.remove('show')");await pg.evaluate("document.getElementById('hAddV').click()");await pg.wait_for_timeout(500)
    if await ev("!document.querySelector('#hPage .hgrid')"): await ev("document.getElementById('hBack').click()");await pg.wait_for_timeout(300)
    h2=await dots();check(h==h2,f'{w} the calendar shows the same crowds from the other park\'s page')
    check(not pg.errs,f'{w} no script errors {pg.errs[:3]}');await pg.context.close()
async def past(b,w,scheme):
    picks=lambda ids:json.dumps({'v':1,'rides':ids,'arrival':'drive','riderIn':None})
    ex="localStorage.setItem('parkSetup:%s:2026-12-05','%s');localStorage.setItem('parkDone:%s:2026-12-05','{\"start\":500,\"kali\":560,\"everest\":620}');localStorage.setItem('parkSetup:%s:2026-12-08','%s');"%(AK,picks(['everest','kali','fop']),AK,HS,picks(['rise','slinky']))
    pg=await page(b,w,scheme,'2026-12-24T10:00:00-05:00',seed([('2026-12-05',AK),('2026-12-08',HS),('2026-12-28',HS),('2026-12-28',AK)],ex));ev=pg.evaluate
    await pg.goto(BASE+HS+'.html');await ready(pg,HS)
    # a visit keeps its park: no list of parks when editing it, only Park hop (Sergiy 2026-12-27)
    await pg.click(f'#hVis [data-edit="2026-12-28/{HS}"]');await pg.wait_for_timeout(500);x=await ev("[document.querySelectorAll('#hPage [data-park]').length,!!document.querySelector('#hPage [data-del]'),!!document.querySelector('#hPage [data-hopadd]')]")
    check(x==[0,True,True],f'{w} editing a visit shows no list of parks ({x})');await ev("document.getElementById('hBack').click()");await pg.wait_for_timeout(500)
    await pg.click('#hAddV');await pg.wait_for_timeout(500);await pg.click('#hPage [data-d="2026-12-31"]');await pg.wait_for_timeout(300)
    l=await ev("[...document.querySelectorAll('#hPage [data-like]')].map(x=>x.dataset.park+' '+x.dataset.like+' '+x.querySelector('small').textContent)")
    check(len(l)==2 and l[0].startswith(HS+' 2026-12-08') and l[1]==AK+' 2026-12-05 3 stops',f'{w} past visits of both parks can be copied {l}')
    await pg.click(f'#hPage [data-like][data-park="{AK}"]');await pg.wait_for_timeout(300);check('2 stops locked' in await pg.inner_text('#hPage'),f'{w} with the order they were done in')
    await pg.click('#hPage [data-likego="same"]');await ready(pg,AK,1800)
    s=await ev("({v:HOME.visits.visits.map(x=>x.date+x.park),d:__map.VDAY.date,s:JSON.parse(localStorage.getItem('parkSetup:animal-kingdom:2026-12-31')),setup:document.getElementById('setup').hidden,sel:document.querySelector('#hWeek .sel').dataset.day})")
    check('2026-12-31'+AK in s['v'] and sorted(s['s']['rides'])==['everest','fop','kali'] and s['s'].get('locks')=={'kali':[],'everest':['kali']} and s['setup'] and s['sel']=='2026-12-31',f'{w} the visit is added on that park\'s page with those picks and order')
    check(not pg.errs,f'{w} no script errors {pg.errs[:3]}');await pg.context.close()
async def alerts(b,w,scheme):
    pg=await page(b,w,scheme,'2026-12-28T14:00:00-05:00',seed(TWO,"localStorage.setItem('parkAlerts',JSON.stringify({v:1,done:true,tips:true,go:true,live:true}));"),FAKE);ev=pg.evaluate
    await pg.goto(BASE+HS+'.html');await ready(pg,HS,4500);c=await ev("__pa.calls.join()");check('start '+HS in c,f'{w} the phone watches today\'s visit ({c})')
    ids=await ev("__map.STOPS.map(s=>s.id)");await go(pg,'2026-12-29',AK);await pg.wait_for_timeout(4500)
    c=await ev("__pa.calls.join()");check('stop' not in c,f'{w} opening another park\'s day does not stop today\'s alerts ({c or "no calls"})')
    # Mark done tapped on the lock screen meanwhile
    await ev("id=>{__pa.done=[{id,park:'hollywood-studios',date:'2026-12-28',t:Date.now()}];__pa.L.done.forEach(f=>f())}",ids[2]);await pg.wait_for_timeout(400)
    d=await ev("JSON.parse(localStorage.getItem('parkDone:hollywood-studios:2026-12-28')||'{}')");check(ids[2] in d,f'{w} a stop marked done on the lock screen is kept ({d})')
    await day(pg,'2026-12-28',400);check(await ev("document.querySelectorAll('#hVis li.dn [data-far]').length")==1,f'{w} and Home shows it done')
    # leaving the app from Home goes back to today's park underneath; the picked day stays
    await day(pg,'2026-12-29',400);await ev("Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'))");await ready(pg,HS,900)
    check(await ev("document.querySelector('#hWeek .sel').dataset.day")=='2026-12-29' and await ev("!document.getElementById('home').hidden&&!!document.querySelector('#hVis [data-far]')"),f'{w} in the background today\'s park takes over, with the picked day still on Home')
    # Show map on a notice, while the other park's map is open
    await pg.click('#hVis .vgo');await ready(pg,AK);await ev("id=>{__pa.L.open.forEach(f=>f({id}))}",ids[5]);await ready(pg,HS)
    check(await ev("location.hash")=='#map' and await ev("__map.STOPS[__map.S.step].id")==ids[5] and await ev("__map.VDAY.date")=='2026-12-28',f'{w} Show map on a notice opens today\'s park at that stop')
    check(not pg.errs,f'{w} no script errors {pg.errs[:3]}');await pg.context.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        T=[(rows,412,'dark'),(rows,375,'light'),(fresh,412,'dark'),(fresh,375,'light'),(past,412,'dark'),(alerts,412,'dark')]
        T=[t for t in T if not ONLY or t[0].__name__ in ONLY]
        for i in range(0,len(T),3):
            for e in await asyncio.gather(*[f(b,w,s) for f,w,s in T[i:i+3]],return_exceptions=True):
                if e: check(False,repr(e)[:400])
        await b.close()
if __name__=='__main__':
    asyncio.run(main());print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
