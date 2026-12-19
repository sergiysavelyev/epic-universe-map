# Sergiy 2026-12-19 (build 180, in the park): he swapped two rides on Home because the suggested next one was an hour
# away, but the map still showed the old order (it kept the old next ride selected and walked him there). After a move
# on Home the map shows the new next stop. Also: on the visit day, Home scrolls so the Now line is in view.
import asyncio,datetime
from helpers import route,FITOFF
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
D='2026-12-19'
async def r(rt):
    u=rt.request.url
    if 'api.weather.gov' in u or 'themeparks.wiki' in u: return await rt.abort()
    return await route(rt)
INIT=(FITOFF+"localStorage.setItem('parkSetup:epic-universe:"+D+"',JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null}));"
      "localStorage.setItem('parkSetupSplit:epic-universe','1');localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'"+D+"',askedOn:'2026-12-18'}));"
      "localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'"+D+"',park:'epic-universe'}]}));localStorage.setItem('parkVisitsSeeded','1');"
      "localStorage.setItem('epicMode','standby');")
NEXT="__map.STEPS.findIndex((s,k)=>k>0&&__map.DONEID[__map.STOPS[k].id]===undefined)"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York',has_touch=True,is_mobile=True)
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T17:30:00-05:00'))
        await pg.add_init_script(INIT);await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(7000)
        # Home on the visit day: the Now line is on screen
        vis=await pg.evaluate("""(()=>{const n=document.querySelector('#hVis .tl>li.nowl');if(!n)return null;const r=n.getBoundingClientRect();return [Math.round(r.top),innerHeight]})()""")
        print('now line at',vis);check(vis and 0<vis[0]<vis[1]-80,'Home opens with the Now line in view')
        await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(1500)
        await pg.evaluate("__map.markDone(0)");await pg.wait_for_timeout(500)
        n=await pg.evaluate("(()=>{const S=__map.STEPS,R=t=>t==='ex'||t==='no';for(let k=1;k<S.length-1;k++)if(__map.DONEID[__map.STOPS[k].id]===undefined&&R(S[k].type)&&R(S[k+1].type)&&!S[k].nofit&&!S[k+1].nofit)return k;return -1})()")
        for k in range(1,n): await pg.evaluate(f"__map.markDone({k})");await pg.wait_for_timeout(200)
        n=await pg.evaluate(NEXT);print('types',await pg.evaluate(f"[__map.STEPS[{n}].type,__map.STEPS[{n+1}].type]"));await pg.evaluate(f"__map.pick({n})");await pg.wait_for_timeout(300)
        a=await pg.evaluate(f"__map.STOPS[{n}].id");b2=await pg.evaluate(f"__map.STOPS[{n+1}].id");print('next',a,'then',b2)
        # scroll Home away, then back from the map: the Now line comes back into view
        await pg.evaluate("HOME.goHome()");await pg.wait_for_timeout(1200)
        await pg.evaluate("(()=>{const n=document.querySelector('#hVis .tl>li.nowl');let s=n.parentElement;while(s&&!(s.scrollHeight>s.clientHeight&&/auto|scroll/.test(getComputedStyle(s).overflowY)))s=s.parentElement;if(s)s.scrollTop=0})()")
        # on Home: drag the second ride above the first (what the Home drag calls)
        print('tip',await pg.evaluate(f"(u=>u&&u.tip||'')(__map.moveStopTo({n+1},{n}))"));await pg.wait_for_timeout(500)
        o=await pg.evaluate(f"[__map.STOPS[{n}].id,__map.STOPS[{n+1}].id]");print('order now',o)
        check(o==[b2,a],'the swap is in the day')
        await pg.evaluate("HOME.goHome()");await pg.wait_for_timeout(200)
        await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(1500)
        sel=await pg.evaluate("__map.STOPS[__map.S.step].id");print('map shows',sel)
        check(sel==b2,'the map now shows the new next stop')
        strip=await pg.evaluate("[...document.querySelectorAll('#strip .cap')].map(c=>+c.dataset.k)")
        check(await pg.evaluate("__map.S.step")==await pg.evaluate(NEXT),'the selected stop is the next one to do')
        await pg.evaluate("HOME.goHome()");await pg.wait_for_timeout(1200)
        await pg.evaluate("(()=>{const n=document.querySelector('#hVis .tl>li.nowl');let s=n.parentElement;while(s&&!(s.scrollHeight>s.clientHeight&&/auto|scroll/.test(getComputedStyle(s).overflowY)))s=s.parentElement;if(s)s.scrollTop=s.scrollHeight})()")
        print('scrolled away',await pg.evaluate("Math.round(document.querySelector('#hVis .tl>li.nowl').getBoundingClientRect().top)"))
        await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(1200)
        await pg.evaluate("HOME.goHome()");await pg.wait_for_timeout(1200)
        vis=await pg.evaluate("""(()=>{const n=document.querySelector('#hVis .tl>li.nowl');if(!n)return null;const r=n.getBoundingClientRect();return [Math.round(r.top),innerHeight]})()""")
        print('now line at',vis);check(vis and 0<vis[0]<vis[1]-80,'back on Home the Now line is in view')
        check(not errs,'no page errors '+str(errs))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
