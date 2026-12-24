# Home: picking a day builds its line from the top down, for every visit and not only the ones in the park this page shows
# (Sergiy 2026-12-24: with Hollywood Studios on the 28th and Animal Kingdom on the 29th only one of them animated).
# Run from tests/ with the site served at :8765.
import asyncio,datetime,json,os,sys
from helpers import FITOFF
from twoparks import NODRAW,r
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/')
HS,AK='hollywood-studios','animal-kingdom'
VIS={'v':1,'visits':[{'date':'2026-12-28','park':HS},{'date':'2026-12-29','park':AK}]}
SEEDV="try{if(!localStorage.getItem('parkVisits')){localStorage.setItem('parkVisits','%s');localStorage.setItem('parkVisitsSeeded','1')}}catch(e){}"%json.dumps(VIS)
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
# taps a day and, in the same frame, reads the entrance animation of each row: its start delay (ms), and the rows' kinds
PICK="""d=>{document.querySelector('#hWeek [data-day="'+d+'"]').click();
  const li=[...document.querySelectorAll('#hVis .tl li')],an=(e,n)=>e.getAnimations().find(a=>a.animationName===n);
  return {far:!!document.querySelector('#hVis [data-far]'),n:li.length,stops:li.filter(x=>x.querySelector('.pill')).length,
    fade:li.map(e=>{const a=an(e,'tlIn');return a?a.effect.getTiming().delay:null}),
    grow:li.map(e=>{const a=an(e.querySelector('.pill')||e.querySelector('i'),'tlGrow');return a?a.effect.getTiming().delay:null}),
    gaps:li.filter(x=>x.matches('.gap')).map(x=>x.textContent.trim()+'|'+x.style.height),
    last:li.length?+getComputedStyle(li[li.length-1]).opacity:1}}"""
def built(a):
    f=a['fade'];return a['stops']>=5 and None not in f and None not in a['grow'] and f==sorted(f) and f[-1]-f[0]>600 and a['last']<.1
async def run(b,vp,scheme,motion='no-preference'):
    w=vp['width'];ctx=await b.new_context(viewport=vp,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York',reduced_motion=motion)
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-24T10:00:00-05:00'))
    for s in (NODRAW,FITOFF,SEEDV): await pg.add_init_script(s)
    await pg.route('**/*',r)
    async def ready(park):
        await pg.wait_for_function(f"window.__map&&__map.PACK.id==='{park}'");await pg.wait_for_timeout(1500)
    async def pick(d): return await pg.evaluate(PICK,d)
    async def settled(name):
        await pg.wait_for_timeout(2200)
        s=await pg.evaluate("({run:document.getElementById('hVis').getAnimations({subtree:true}).filter(a=>a.playState==='running').length,op:Math.min(...[...document.querySelectorAll('#hVis .tl li')].map(e=>+getComputedStyle(e).opacity))})")
        check(s['run']==0 and s['op']==1,f'{w} {name}: everything is shown when it ends {s}')
    async def go(page):
        await pg.click('#hVis .vgo');await ready(page);await pg.evaluate("document.getElementById('lyHome').click()");await pg.wait_for_timeout(1800)
    await pg.goto(BASE+HS+'.html');await ready(HS)
    await pick('2026-12-29');await go(AK)          # opens the other park once, so both days have a saved line
    seen={}
    for here in (AK,HS):
        if here==HS: await pick('2026-12-28');await go(HS)
        own,other=(('2026-12-29',AK),('2026-12-28',HS)) if here==AK else (('2026-12-28',HS),('2026-12-29',AK))
        for d,p in (other,own,other):             # the page's own day is open already, so start with the other one
            a=await pick(d);nm=f'on the {here} page, {p}'
            # the walk and free time between stops read the same on both parks' pages
            if p in seen: check(a['gaps']==seen[p],f"{w} {nm}: same walks and free time as before ({[g for g in a['gaps'] if g[0]!='|'][:4]})")
            seen[p]=a['gaps'];check(any(' min|' in g for g in a['gaps']),f'{w} {nm}: walking minutes show')
            check(a['far']==(p!=here) and a['stops']>=5,f"{w} {nm}: the day shows ({a['stops']} stops, saved line {a['far']})")
            if motion=='reduce': check(not any(x is not None for x in a['fade']+a['grow']),f'{w} {nm}: stays still with reduced motion');continue
            check(built(a),f"{w} {nm}: the line builds top to bottom (delays {a['fade'][:3]}..{a['fade'][-1:]}, last row {a['last']})")
            await settled(nm)
    # tapping the day already open does not play it again
    await pick('2026-12-28');await pick('2026-12-29');await pg.wait_for_timeout(2200);c=await pick('2026-12-29')
    check(not any(x is not None for x in c['fade']),f'{w}: a second tap on the same day does not replay it')
    check(not errs,f'{w}: no script errors {errs[:3]}');await ctx.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        await asyncio.gather(run(b,{'width':412,'height':915},'dark'),run(b,{'width':375,'height':667},'light'),run(b,{'width':412,'height':915},'dark','reduce'));await b.close()
if __name__=='__main__':
    asyncio.run(main());print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
