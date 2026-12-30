# Park hop: two or more parks of one resort on the same day. Adding a second park plans the way between them (order, leave time,
# Skyliner, boat, bus, walk or your own car), the first park's plan ends in time to leave, the next one starts on arrival, and
# Home, the map, My day and the notices say the same whichever park's page is open.
# Run from tests/ with the site served at :8765; ONLY=add,day,universal,car,three,magic runs parts. Writes hop_*.png.
import asyncio,datetime,json,os,sys
from helpers import FITOFF
from twoparks import NODRAW,r
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/');EP,HS,AK,EU,US,MK='epcot','hollywood-studios','animal-kingdom','epic-universe','universal-studios-florida','magic-kingdom'
PG={EU:'index.html'};ONLY=[x for x in os.environ.get('ONLY','').split(',') if x];ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
def seed(visits,hops=None,extra=''):
    ex=''.join("localStorage.setItem('parkSetup:%s:%s','{\"v\":1,\"rides\":null}');localStorage.setItem('parkSetup:%s','{\"v\":1,\"rides\":null}');"%(p,d,p) for d,p in visits)
    if hops: ex+="localStorage.setItem('parkHops','%s');"%json.dumps({'v':1,'days':hops})
    return "if(location.protocol!=='about:'&&!localStorage.getItem('parkVisits')){localStorage.setItem('parkVisits','%s');localStorage.setItem('parkVisitsSeeded','1');%s}"%(json.dumps({'v':1,'visits':[{'date':d,'park':p} for d,p in visits]}),ex+extra)
async def page(b,vp,scheme,now,*scripts):
    ctx=await b.new_context(viewport={'width':vp[0],'height':vp[1]},device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York')
    ctx.set_default_timeout(20000);pg=await ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat(now))
    for s in (NODRAW,FITOFF)+scripts: await pg.add_init_script(s)
    await pg.route('**/*',r);return pg
async def ready(pg,park,ms=1300):
    await pg.wait_for_function(f"window.__map&&__map.PACK.id==='{park}'");await pg.wait_for_timeout(ms)
async def watched(pg,park):   # what the phone was last told to watch, once that is this park (the app tells it a few seconds after opening, later on a busy machine)
    try: await pg.wait_for_function("p=>__pa.calls.filter(x=>x.park).pop()?.park===p",arg=park,timeout=20000)
    except Exception: pass
    return await pg.evaluate("__pa.calls.filter(x=>x.park).pop()")
async def shot(pg,name):
    await pg.evaluate("window.__noDraw=false;window.__map&&__map.req&&__map.req()");await pg.wait_for_timeout(500);await pg.screenshot(path=f'hop_{name}.png');await pg.evaluate("window.__noDraw=true")
ROWS="()=>[...document.querySelectorAll('#hVis .tlv')].map(v=>[v.querySelector('.vgo b').textContent,[...v.querySelectorAll('.tl>li')].filter(l=>!l.matches('.gap,.nowl')).map(l=>l.className+'|'+l.innerText.replace(/\\s+/g,' ').trim())])"
MIN="t=>{const m=/(\\d+):(\\d+)\\s*(AM|PM)/.exec(t);return m?(+m[1]%12+(m[3]==='PM'?12:0))*60+ +m[2]:null}"
async def add(b,vp,scheme):
    w=vp[0];D='2026-12-30';pg=await page(b,vp,scheme,'2026-12-28T10:00:00-05:00',seed([(D,EP)]));ev=pg.evaluate
    await pg.goto(BASE+EP+'.html');await ready(pg,EP)
    await pg.click(f'#hVis [data-edit="{D}/{EP}"]');await pg.wait_for_timeout(500);await shot(pg,f'edit_{w}')
    await pg.click('#hPage [data-hopadd]');await pg.wait_for_timeout(300)
    l=await ev("[...document.querySelectorAll('#hPage [data-pick]')].map(x=>x.dataset.pick+' '+x.querySelector('small').textContent)");check(sorted(x.split()[0] for x in l)==[AK,'blizzard-beach',HS,MK,'typhoon-lagoon'] and all(('Closed for cold weather' if 'blizzard' in x else 'Closed until January 27' if 'typhoon' in x else 'Park hop with EPCOT') in x for x in l),f'{w} edit a visit > Park hop lists the linked parks {l}')
    await shot(pg,f'pick_{w}');await pg.click(f'#hPage [data-pick="{HS}"]');await ready(pg,HS)
    check(await ev("document.getElementById('setup').dataset.page")=='hop','the first planning step is the hop');await shot(pg,f'step_{w}')
    t=await pg.inner_text('#setupBody');check(all(x in t for x in ('Skyliner','Walk','Boat','Disney bus','Drive','Park Hopper')) and '$' not in t and '{' not in t,'every way there is offered, no prices')
    h=await ev("__map.hopIn()");check(h['from']==EP and h['by']=='skyliner' and h['leave']==900,f"EPCOT first, Skyliner at 3 PM ({h['leave']})")
    await pg.click('[data-hopt="15"]');await pg.wait_for_timeout(200);check(await ev("__map.hopIn().leave")==915,'+ leaves 15 min later')
    await pg.click('#setupBody .hopo:has(input[value="boat"]) .sopt');await pg.wait_for_timeout(200);check(await ev("__map.hopIn().by")=='boat' and await ev("__map.STEPS[0].title!==''"),'another way can be picked');await shot(pg,f'boat_{w}')
    await pg.click('[data-hopswap]');await pg.wait_for_timeout(200);check(await ev("__map.hopIn()===null&&__map.hopOut().to")==EP,'swap puts Hollywood Studios first')
    await pg.click('[data-hopswap]');await pg.wait_for_timeout(200)
    seen=[]
    for i in range(12):
        if await ev("document.getElementById('setup').hidden"): break
        seen.append(await ev("document.getElementById('setup').dataset.page"))
        if seen[-1]=='arrive': await shot(pg,f'arrive_{w}');t=await pg.inner_text('#setupBody');check('How you arrive' not in t and 'Boat' in t,'Getting there says how you come from the first park')
        await pg.click('#setupGo');await pg.wait_for_timeout(300)
    check(seen[:2]==['hop','rides'],f'steps {seen}');await pg.wait_for_timeout(600)
    # the first park's day changed too: Home redraws it on its own page and comes back with both days
    await ready(pg,EP,2200);v=await ev(ROWS);await shot(pg,f'home_{w}')
    check([x[0] for x in v]==['EPCOT','Hollywood Studios'],f'{w} Home lists the parks in the order of the day')
    for x in v: print('   ',x)
    hopr=[x for x in v[0][1] if 'hopr' in x];check(len(hopr)==1 and '3:15 PM' in hopr[0] and 'Boat' in hopr[0],f'{w} the hop is a row at the end of the first park {hopr}')
    m=await ev("["+",".join(json.dumps(x) for x in v[1][1] if 'nf' not in x.split('|')[0])+"].map("+MIN+").filter(x=>x)");check(m and m[0]==950 and m==sorted(m),f'{w} the second park starts on arrival {m}')
    e=await ev("(()=>{const I=__map.PLANINFO;return Object.keys(I.det).filter(k=>!__map.CSTOPS[k].hop).map(k=>I.det[k].end)})()");check(e and max(e)<=915,f'{w} the first park ends in time ({max(e):.0f})')
    await ev("[...document.querySelectorAll('#hVis .hopr')].pop().scrollIntoView({block:'center'})");await pg.wait_for_timeout(200);await shot(pg,f'home2_{w}')
    await pg.click('#hVis .hopr button');await pg.wait_for_timeout(1500);check(await ev("__map.STOPS[__map.S.step].id")=='hop','a tap on it shows the way on the map');await shot(pg,f'map_{w}')
    await ev("document.getElementById('now').click()");await pg.wait_for_timeout(500);await shot(pg,f'card_{w}');t=await pg.inner_text('#info');check('Boat to Hollywood Studios' in t and 'Change' in t and 'Remove' not in t,'its card has the steps and Change')
    await pg.click('#info [data-adj="hop"]');await pg.wait_for_timeout(300);check(await ev("document.getElementById('setup').dataset.page")=='hop','Change opens the hop page')
    await pg.click('#setupBack');await pg.wait_for_timeout(250);check('Park hop' in await pg.inner_text('#setupBody'),'My day has a Park hop row');await shot(pg,f'hub_{w}')
    check(not pg.errs,f'{w} no script errors {pg.errs[:3]}');await pg.context.close()
FAKE="""window.__pa={calls:[],L:{},done:[]};const st=()=>Promise.resolve({notify:true,location:true,precise:true,running:true,stopped:''});
window.Capacitor={isNativePlatform:()=>true,Plugins:{ParkAlerts:{addListener:(n,f)=>{(__pa.L[n]=__pa.L[n]||[]).push(f);return Promise.resolve({remove(){}})},status:st,
 requestNotify:st,requestLocation:st,keepAwake:st,start:c=>{__pa.calls.push(c);return st()},stop:()=>{__pa.calls.push('stop');return st()},
 takeDone:()=>{const l=__pa.done;__pa.done=[];return Promise.resolve({list:l})},takeOpen:()=>Promise.resolve({})}}};"""
async def day(b,vp,scheme):   # the visit day: time to go, on the way, the next park
    w=vp[0];D='2026-12-28';pg=await page(b,vp,scheme,'2026-12-28T14:20:00-05:00',seed([(D,EP),(D,HS)],{D:{'order':[EP,HS],'go':{EP+'>'+HS:{'by':'skyliner','leave':900}}}},"localStorage.setItem('parkAlerts',JSON.stringify({v:1,done:true,tips:true,go:true,live:true}));localStorage.setItem('parkDone:epcot:2026-12-28',JSON.stringify({start:520,spaceship:560,remy:850}));"),FAKE);ev=pg.evaluate
    await pg.goto(BASE+HS+'.html');await ready(pg,EP,4500);check(True,f'{w} the app opens on the park you are in, though the other page was loaded')
    c=await watched(pg,EP);check(c,f'{w} the phone is told about the day')
    if not c: return
    rm=[x for x in c['reminders'] if x['id']=='hop'];check(c['park']==EP and len(rm)==1 and rm[0]['title']=='Time to go: Hollywood Studios' and rm[0]['body'].startswith('Skyliner at 3:00 PM'),f'{w} the phone is told when to go {rm}')
    check([x['name'] for x in c['stops']][-1]=='Skyliner to Hollywood Studios' or any(x['name']=='Skyliner to Hollywood Studios' for x in c['stops']),'the way there is on the lock-screen card')
    await pg.click('#hVis .vgo');await pg.wait_for_timeout(900);await pg.clock.set_system_time(datetime.datetime.fromisoformat('2026-12-28T14:52:00-05:00'));await ev("__map.checkNudges()");await pg.wait_for_timeout(300)
    t=await pg.inner_text('#toast');check('Time to go to Hollywood Studios' in t and '3:00 PM' in t,f'{w} time to go shows on the map ({t!r})');await shot(pg,f'go_{w}')
    await pg.click('#toastU');await pg.wait_for_timeout(400);k=await ev("__map.S.step");check(await ev(f"__map.STOPS[{k}].id")=='hop','Show way goes to the Skyliner stop')
    await pg.clock.set_system_time(datetime.datetime.fromisoformat('2026-12-28T15:10:00-05:00'));await ev("__map.checkNudges()")
    await pg.click('#done');await pg.wait_for_timeout(500);t=await pg.inner_text('#toast');check('On your way to Hollywood Studios' in t and '3:35 PM' in t,f'{w} marking it done: on your way, there from now ({t!r})')
    check(await ev("document.getElementById('recap').hidden"),'no end-of-day recap yet');await shot(pg,f'way_{w}')
    await pg.click('#toastU');await ready(pg,HS,2500);check(await ev("location.hash")=='#map','Open map shows the next park')
    a=await ev("[__map.hopIn().arrive,__map.STEPS[0].time,__map.STEPS[0].title,__map.PLANINFO.start]");check(a[1]=='3:35 PM' and 'Skyliner' in a[2],f'{w} the next park starts when you get there {a}');await shot(pg,f'next_{w}')
    c=await watched(pg,HS);check(c and c['park']==HS,'the phone now watches the next park')
    await pg.clock.set_system_time(datetime.datetime.fromisoformat('2026-12-28T16:30:00-05:00'));await pg.goto('about:blank');await pg.goto(BASE+EP+'.html');await ready(pg,HS,1200);check(True,'opening the app later goes to the next park')
    check(not pg.errs,f'{w} no script errors {pg.errs[:3]}');await pg.context.close()
async def universal(b,vp,scheme):
    w=vp[0];D='2026-12-30';pg=await page(b,vp,scheme,'2026-12-28T10:00:00-05:00',seed([(D,EU),(D,US)],{D:{'order':[US,EU],'go':{}}}));ev=pg.evaluate
    for q,o in ((EU,US),(US,EU)):
        await pg.goto('about:blank');await pg.goto(BASE+PG.get(q,q+'.html')+'#map');await ready(pg,q);h=await ev("(()=>{const m=__map,i=m.hopIn(),o=m.hopOut();return {i:i&&[i.from,i.by,i.leave,i.arrive],o:o&&[o.to,o.by,o.leave],t:m.STEPS[0].title,s:m.STEPS.map((x,k)=>[x.time,m.STOPS[k].id]),over:m.PLANINFO.nofit.length}})()");print('   ',q,h['i'],h['o'],h['t'],h['over'])
        if q==US: check(h['o'] and h['o'][0]==EU and h['o'][1]=='bus',f'{w} Universal Studios first, then the bus'); await ev("(()=>{const k=__map.STOPS.findIndex(s=>s.id==='hop');__map.pick(k)})()"); await pg.wait_for_timeout(500);await shot(pg,f'usf_{w}')
        else: check(h['i'] and h['i'][0]==US and h['i'][3]>h['i'][2],f'{w} Epic Universe starts after the ride')
    await ev("document.getElementById('lySetup').click()");await pg.wait_for_timeout(400);await pg.click('[data-go="hop"]');await pg.wait_for_timeout(300);t=await pg.inner_text('#setupBody');await shot(pg,f'ubus_{w}')
    check('Universal bus' in t and '3 days' in t and 'Skyliner' not in t,'bus or car, with the ticket note');check(not pg.errs,f'{w} no script errors {pg.errs[:3]}');await pg.context.close()
async def three(b,vp,scheme):   # three parks and a day the Skyliner is closed
    w=vp[0];D='2027-01-26';pg=await page(b,vp,scheme,'2026-12-28T10:00:00-05:00',seed([(D,EP),(D,HS)]));ev=pg.evaluate
    await pg.goto(BASE+EP+'.html');await ready(pg,EP);await pg.evaluate("d=>HOME.redraw()",D)
    h=await ev(f"__map.hopDay('{D}').hops.map(h=>[h.from,h.by,h.to])");check(h==[[EP,'walk',HS]],f'{w} with the Skyliner closed the walk is picked {h}')
    await ev(f"__map.hopSave(s=>s||null)");await ev(f"(()=>{{const v=JSON.parse(localStorage.parkVisits);v.visits.push({{date:'{D}',park:'{AK}'}});__map.hopAdd('{D}','{AK}');localStorage.parkVisits=JSON.stringify(v)}})()")
    d=await ev(f"(()=>{{const d=__map.hopDay('{D}');return [d.order,d.hops.map(h=>[h.by,h.leave])]}})()");check(d[0][0]==AK and len(d[1])==2 and d[1][0][1]<d[1][1][1],f'{w} the park that closes first goes first {d}')
    await pg.goto('about:blank');await pg.goto(BASE+EP+'.html#map');await ready(pg,EP);await ev(f"__map.openDay('{D}')");await pg.wait_for_timeout(500);await ev("document.getElementById('lySetup').click()");await pg.wait_for_timeout(400);await pg.click('[data-go="hop"]');await pg.wait_for_timeout(300);await shot(pg,f'three_{w}')
    t=await pg.inner_text('#setupBody');check('Closed for yearly maintenance' in t and 'Animal Kingdom to EPCOT' in t,'closed dates are shown');x=await ev("[...document.querySelectorAll('#setupBody *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1&&!e.closest('svg')).length");check(x==0,'nothing runs off the side')
    check(not pg.errs,f'{w} no script errors {pg.errs[:3]}');await pg.context.close()
async def car(b,vp,scheme):   # your own car, storms, taking a park off the day
    w=vp[0];D='2026-12-28';go=lambda by:{D:{'order':[EP,HS],'go':{EP+'>'+HS:{'by':by,'leave':900}}}}
    pg=await page(b,vp,scheme,'2026-12-28T12:00:00-05:00',seed([(D,EP),(D,HS)],go('drive'),"localStorage.setItem('parkCar:epcot:2026-12-28',JSON.stringify({x:500,y:60,t:1}));localStorage.setItem('parkDone:epcot:2026-12-28',JSON.stringify({start:520}));"));ev=pg.evaluate
    await pg.goto(BASE+EP+'.html#map');await ready(pg,EP)
    h=await ev("(()=>{const m=__map,k=m.STOPS.findIndex(s=>s.id==='hop');return [m.hopOut().by,m.STOPS[k].xy,m.STEPS[k].title,m.STEPS[k].walk]})()");check(h[0]=='drive' and h[1]==[500,60] and h[3]>1,f'{w} driving: the way out leads to your saved car {h}')
    await ev(f"__map.hopSave(()=>({json.dumps({'v':1,'days':go('skyliner')})}))");await ev("__map.WX.risk=()=>0.6;__map.checkNudges()");await pg.wait_for_timeout(200)
    n=await ev("__map.stormText(__map.hopOut())");check('Storms may stop the Skyliner around 3:00 PM' in n and 'The Disney bus is your backup' in n,f'{w} storms: the bus is the backup, never a walk in lightning ({n})')
    end=await ev("__map.dayEnd()");await pg.goto('about:blank');await pg.goto(BASE+EP+'.html');await ready(pg,EP)
    await pg.click(f'#hVis [data-edit="{D}/{HS}"]');await pg.wait_for_timeout(500)
    if await ev("__map.PACK.id")!=HS: pass
    async def gone(park):
        await pg.click('#hPage [data-del]');await pg.wait_for_timeout(900);rows=await ev(ROWS);check(len(rows)==1 and not any('hopr' in l for l in rows[0][1]),f'{w} the way there goes with the second park')
    await gone(HS);await pg.click('#hToast button');await pg.wait_for_timeout(900);check(await ev("__map.hopIn()&&__map.hopIn().from")==EP and any('hopr' in l for v in await ev(ROWS) for l in v[1]),'Undo brings the hop back')
    await pg.click(f'#hVis [data-edit="{D}/{HS}"]');await pg.wait_for_timeout(500);await gone(HS)
    await ready(pg,EP,900);e2=await ev("[__map.hopOut(),__map.dayEnd(),__map.STOPS.some(s=>s.id==='hop')]");check(end==900 and e2[0] is None and e2[1]>900 and not e2[2],f'{w} the first park runs to closing again {e2}')
    check(not pg.errs,f'{w} no script errors {pg.errs[:3]}');await pg.context.close()
async def magic(b,vp,scheme):   # Magic Kingdom: monorail to and from EPCOT with its real track, bus or car to the others, the fireworks end the day
    w=vp[0];D='2027-01-20'
    for q,to,way in ((EP,MK,'monorail'),(MK,EP,'monorail'),(HS,MK,'bus'),(MK,AK,'bus')):
        pg=await page(b,vp,scheme,'2026-12-28T10:00:00-05:00',seed([(D,q),(D,to)],{D:{'order':[q,to],'go':{q+'>'+to:{'by':way,'leave':900}}}}));ev=pg.evaluate
        await pg.goto(BASE+q+'.html#map');await ready(pg,q);await ev(f"__map.openDay('{D}')");await pg.wait_for_timeout(400)
        h=await ev("(()=>{const m=__map,o=m.hopOut(),k=m.STOPS.findIndex(s=>s.id==='hop');m.pick(k);return [o&&o.to,o&&o.by,m.STEPS[k].walk,m.STEPS[k].title,m.STOPS.map(s=>s.id)]})()");check(h[0]==to and h[1]==way and 1<=h[2]<=25,f'{w} {q} to {to}: {h[3]}, {h[2]} min walk to its stop')
        check(q!=MK or 'fireworks' not in h[4] or await ev("(()=>{const k=__map.STOPS.findIndex(s=>s.id==='fireworks');return !!__map.STEPS[k].nofit})()"),f'{w} {q}: no evening fireworks before a 3 PM hop')
        await pg.wait_for_timeout(500);await shot(pg,f'{q}_{to}_{w}')
        await ev("document.getElementById('lySetup').click()");await pg.wait_for_timeout(400);await pg.click('[data-go="hop"]');await pg.wait_for_timeout(400);t=await pg.inner_text('#setupBody')
        check(('Monorail' in t)==(way=='monorail') and 'Disney bus' in t and 'Drive' in t and '{' not in t and '$' not in t and 'Universal' not in t,f'{w} {q} to {to}: the ways there');await shot(pg,f'ways_{q}_{to}_{w}')
        await pg.goto('about:blank');await pg.goto(BASE+to+'.html#map');await ready(pg,to);await ev(f"__map.openDay('{D}')");await pg.wait_for_timeout(500);a=await ev("[__map.hopIn()&&__map.hopIn().arrive,__map.STEPS[0].title,__map.PLANINFO.start,__map.STOPS.map(s=>s.id),(__map.PLANINFO.nofit||[]).map(k=>__map.CSTOPS[k].id)]")
        check(a[0] and a[0]>900 and a[2]>=a[0]-1,f'{w} {to} starts on arrival {a[:3]}')
        night={MK:'fireworks',EP:'luminous'}.get(to);check(not night or night in a[3] and night not in a[4],f'{w} {to}: the evening fireworks are in the second half of the day')
        check(not pg.errs,f'{w} no script errors {pg.errs[:3]}');await pg.context.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        T=[(add,(412,915),'dark'),(add,(375,667),'light'),(day,(412,915),'dark'),(universal,(412,915),'dark'),(universal,(375,667),'light'),(car,(412,915),'dark'),(three,(375,667),'dark'),(three,(915,412),'dark'),(magic,(412,915),'dark')]
        T=[t for t in T if not ONLY or t[0].__name__ in ONLY]
        for i in range(0,len(T),3): await asyncio.gather(*[f(b,vp,s) for f,vp,s in T[i:i+3]])
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
if __name__=='__main__': asyncio.run(main())
