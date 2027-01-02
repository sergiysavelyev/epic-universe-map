# The ticket at the bottom of the map (Sergiy 2026-12-26): a coupon per stop with a hill as high as the time in line,
# punched when done, the selected one highlighted with its time and Mark done; the menu's live icons; Layers unfolds as a
# coupon; the paper's pieces always meet. Run from tests/ with the site served at :8765:  python3 ticket.py
import asyncio,datetime,json,sys
from helpers import route,SEED,visit
from playwright.async_api import async_playwright
ok=True
def check(c,t):
    global ok;ok&=bool(c);print('PASS' if c else 'FAIL',t)
NAMES=["Stardust Racers","Constellation Carousel","Dragon Racer's Rally","Hiccup's Wing Gliders","Fyre Drill","Harry Potter and the Battle at the Ministry™","Mario Kart™: Bowser's Challenge","Mine-Cart Madness™","Yoshi's Adventure™"]
LIVE={"liveData":[{"name":n,"entityType":"ATTRACTION","status":"DOWN" if n=='Fyre Drill' else "OPERATING","queue":{"STANDBY":{"waitTime":10+i*9}}} for i,n in enumerate(NAMES)]}
SCHED={"schedule":[{"date":"2026-12-19","type":"OPERATING","openingTime":"2026-12-19T09:00:00-05:00","closingTime":"2026-12-19T21:00:00-05:00"}]}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u: return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(SCHED if '/schedule' in u else LIVE),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov' in u: return await rt.abort()
    return await route(rt)
async def ready(pg):
    for _ in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    if await pg.is_visible('#home'): await pg.evaluate("HOME.toMap()")
    await pg.wait_for_timeout(1200)
COLS="""[...document.querySelectorAll('#strip .col')].map((c,k)=>{const d=c.querySelector('.ln').getAttribute('d'),y=[...d.matchAll(/[\\d.]+/g)].map(Number),w=c.querySelector('.wt');
 return {k,on:c.classList.contains('on'),dn:c.classList.contains('dn'),hill:d.includes('C')?46-Math.min(...y.filter((v,i)=>i%2&&v>5)):0,wt:w?+w.textContent.replace(/\\D/g,''):null,hole:!!c.querySelector('.hole'),car:!!c.querySelector('.car'),now:!!c.querySelector('#now'),done:!!c.querySelector('#done'),lab:c.querySelector('.cap').getAttribute('aria-label')}})"""
# the paper: every piece, top to bottom, and whether they meet
PAPER="""(()=>{const q=s=>document.querySelector(s).getBoundingClientRect(),b=q('#bar'),l=q('#layersP'),n=q('nav.layers'),A=q('#tkt .ta'),B=q('#tkt .tb');
 return {barTop:b.top,barBot:b.bottom,layTop:l.top,layBot:l.bottom,layH:l.height,navTop:n.top,A:[A.top,A.bottom],B:[B.top,B.bottom],BH:B.height}})()"""
near=lambda a,b,d=1.6:abs(a-b)<=d
async def phone(b,w,h,errs):
    ctx=await b.new_context(viewport={'width':w,'height':h},color_scheme='light',has_touch=True,is_mobile=True,timezone_id='America/New_York')
    pg=await ctx.new_page();pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-19T09:20:00-05:00'))
    await pg.add_init_script(SEED);await pg.add_init_script(visit('2026-12-19'));await pg.add_init_script("localStorage.setItem('epicMode','standby')")
    await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map');await ready(pg);return ctx,pg
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for w,h in ((412,915),(375,667),(915,412)):
            errs=[];ctx,pg=await phone(b,w,h,errs);land=w>h;print(f'--- {w}x{h}')
            c=await pg.evaluate(COLS);s=[x for x in c if x['wt']]
            check(len(s)>=3 and all((x['wt']<y['wt'])==(x['hill']<y['hill']) or x['wt']==y['wt'] for x in s for y in s),f"longer lines have higher hills {[(x['wt'],round(x['hill'],1)) for x in s]}")
            check(all('minutes in line' in x['lab'] for x in s),'a screen reader hears the minutes too')
            on=[x for x in c if x['on']];check(len(on)==1 and on[0]['now'] and on[0]['done'],'time and Mark done sit in the selected coupon')
            check([x['k'] for x in c if x['car']]==[1],'the car waits before the next stop')
            await pg.click('#done');await pg.wait_for_timeout(900);await pg.click('#done');await pg.wait_for_timeout(900)
            waited=(await pg.evaluate(COLS))[1]['hill']
            await pg.click('#done');await pg.wait_for_timeout(900);c=await pg.evaluate(COLS)
            check([x['hole'] for x in c[:4]]==[True,True,True,False] and [x['dn'] for x in c[:4]]==[True,True,True,False],'finished stops are punched')
            check(waited>0 and c[1]['hill']>0,'a finished ride keeps its hill')
            pr=await pg.evaluate("[+document.getElementById('icProg').getAttribute('stroke-dasharray').split(' ')[0],__map.STEPS.filter((s,k)=>k&&__map.DONEID[__map.STOPS[k].id]!==undefined).length/(__map.STEPS.length-1)*100]")
            check(pr[0]>0 and near(pr[0],pr[1],.2),f"My day's ring shows the day's progress {pr}")
            check(await pg.evaluate("document.getElementById('icDay').textContent")=='19',"Home shows today's date")
            # a tap on the selected ride opens its card, like the time over it
            await pg.evaluate("document.getElementById('toast').classList.remove('show')");await pg.click('#strip .cap.on .nm');await pg.wait_for_timeout(300)
            check(await pg.evaluate("document.getElementById('info').classList.contains('open')"),'a tap on the selected ride opens its card')
            await pg.click('#now');await pg.wait_for_timeout(300);check(not await pg.evaluate("document.getElementById('info').classList.contains('open')"),'a tap on its time closes it')
            # a finished stop picked again: punched, no Mark done; its card takes it back, and the button returns
            await pg.evaluate("__map.pick(1)");await pg.wait_for_timeout(300);x=(await pg.evaluate(COLS))[1]
            check(x['on'] and x['dn'] and x['hole'] and not await pg.is_visible('#done'),'a finished stop has no Mark done button')
            await pg.click('#strip .cap.on .nm');await pg.wait_for_timeout(300);await pg.click('#infoBody [data-adj=undo]');await pg.wait_for_timeout(600)
            x=next(y for y in await pg.evaluate(COLS) if y['on']);check(not x['dn'] and not x['hole'] and await pg.is_visible('#done'),'Undo on its card brings the button back')
            await pg.click('#done');await pg.wait_for_timeout(900);await pg.evaluate("document.getElementById('info').classList.remove('open')")
            # the paper
            q=await pg.evaluate(PAPER);check(near(q['A'][0],q['barTop']) and near(q['A'][1],q['barBot'] if land else q['navTop']) and q['BH']==0,'the ticket has two parts that meet')
            await pg.click('#lyLayers');await pg.wait_for_timeout(700);q=await pg.evaluate(PAPER)
            check(near(q['A'][1],q['layTop']) and near(q['B'][0],q['layTop']) and near(q['B'][1],q['layBot']) and near(q['barBot'],q['layTop']) and (land or near(q['layBot'],q['navTop'])),f'Layers unfolds as a part between them {q}')
            n0=await pg.locator('#lyLayers .sh.on').count();await pg.click('#lyFood');await pg.wait_for_timeout(200);n1=await pg.locator('#lyLayers .sh.on').count()
            check((n0,n1)==(1,2),f'Layers lights a sheet for each thing switched on {n0}->{n1}');await pg.click('#lyFood');await pg.click('#lyLayers');await pg.wait_for_timeout(500)
            check((await pg.evaluate(PAPER))['BH']==0,'and folds away')
            # a ride that is down says so instead of a line
            await pg.evaluate("__map.pick(__map.STOPS.findIndex(s=>s.id==='fyre'))");await pg.wait_for_timeout(300);t=await pg.inner_text('#now');check('Down' in t or "Won't fit" in t,f'a ride that is down: {t!r}')
            # nothing sticks out of its coupon, whatever the name
            bad=await pg.evaluate("""(()=>{const o=[];for(let k=0;k<__map.STEPS.length;k++){__map.pick(k);const c=document.querySelector('#strip .col.on').getBoundingClientRect(),d=(document.querySelector('#strip .col.on .hole')||document.getElementById('done')).getBoundingClientRect(),n=document.querySelector('#strip .on .nm').getBoundingClientRect(),t=document.querySelector('#now .tx');
              if(t.scrollWidth>t.clientWidth+1||n.right>d.left+8||d.right>c.right+1)o.push(k)}return o})()""");check(bad==[],f'names, times and Mark done never overlap {bad}')
            if w==412:
                await pg.evaluate("__map.pick(3)");hb=(await pg.evaluate(COLS))[1]['hill'];await pg.reload();await ready(pg)
                c=await pg.evaluate(COLS);check(c[1]['dn'] and near(c[1]['hill'],hb,6) and c[1]['hill']>0,'the hills behind you survive a restart')
                sl=await pg.evaluate("(()=>{const s=document.getElementById('strip');s.scrollLeft=300;return s.scrollLeft})()");await pg.evaluate("__map.render&&__map.render()");await pg.wait_for_timeout(300)
                check(near(await pg.evaluate("document.getElementById('strip').scrollLeft"),sl,60),'looking ahead in the strip is not undone by an update')
            check(errs==[],f'no page errors {errs[:3]}');await ctx.close()
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
asyncio.run(main())
