# Home: the filter icon beside the month shows only the days with visits in the day row, grouped by month (Sergiy
# 2026-12-26). The icon is there only when visits fall in more than one month. Portrait, landscape, dark, light.
# Run from tests/ with the site served at :8765; ONLY=row,few,small,side,far runs parts, SHOTS=dir also writes pictures.
import asyncio,json,os,sys
os.environ.setdefault('ONLY','')
ONLY=[x for x in os.environ['ONLY'].split(',') if x];SHOTS=os.environ.get('SHOTS')
import datetime
from helpers import FITOFF
from twoparks import NODRAW,r
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/');HS,AK,EU='hollywood-studios','animal-kingdom','epic-universe';ok=True
FIVE=[('2026-12-28',HS),('2026-12-29',AK),('2027-01-14',EU),('2027-01-15',HS),('2027-03-03',AK)]
def check(c,m):
    global ok;ok=ok and bool(c);print(('PASS ' if c else 'FAIL ')+str(m),flush=True)
def seed(vs):
    return "if(location.protocol!=='about:'&&!localStorage.getItem('parkVisits')){localStorage.setItem('parkVisits','%s');localStorage.setItem('parkVisitsSeeded','1');%s}"%(json.dumps({'v':1,'visits':[{'date':d,'park':p} for d,p in vs]}),''.join("localStorage.setItem('parkSetup:%s:%s','{\"v\":1,\"rides\":null}');localStorage.setItem('parkSetup:%s','{\"v\":1,\"rides\":null}');"%(p,d,p) for d,p in vs))
async def start(b,vs,w=412,h=915,scheme='dark'):
    ctx=await b.new_context(viewport={'width':w,'height':h},device_scale_factor=2 if SHOTS else 1,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York',reduced_motion='reduce')
    ctx.set_default_timeout(15000);pg=await ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-26T10:00:00-05:00'))
    for s in (NODRAW,FITOFF,seed(vs)): await pg.add_init_script(s)
    await pg.route('**/*',r);await pg.goto(BASE+HS+'.html');await ready(pg,HS);return pg
async def ready(pg,park):
    await pg.wait_for_function(f"window.__map&&__map.PACK.id==='{park}'");await pg.wait_for_timeout(900)
async def shot(pg,n):
    if SHOTS: await pg.screenshot(path=f'{SHOTS}/{n}.png')
# the row as read: month names and dates, * = the picked day
ROW="[...document.querySelector('#hWeek .wd').children].map(x=>x.dataset.day?(x.classList.contains('sel')?'*':'')+x.dataset.day:x.textContent).join(' ')"
TITLE="document.querySelector('#hWeek .wh h2').innerText.trim()"
ON="document.getElementById('hOnly').getAttribute('aria-pressed')"
ALL5='Dec *2026-12-28 2026-12-29 Jan 2027-01-14 2027-01-15 Mar 2027-03-03'
BOX="qs=>qs.map(q=>{const r=document.querySelector(q).getBoundingClientRect();return [r.left,r.top,r.right,r.bottom].map(Math.round)})"
async def row(b):
    pg=await start(b,FIVE);ev=pg.evaluate
    check(await pg.is_visible('#hOnly') and await ev(ON)=='false' and await ev("document.querySelectorAll('#hWeek .wd [data-day]').length")>=126,'visits in several months: the icon is there, off, with every day in the row')
    pk,ad,fi,num=await ev(BOX,['#hPeek','#hAddV','#hOnly','#hWeek .wd b']);mon=(await ev(BOX,['#hWeek .mpk']))[0]
    check(fi[2]-fi[0]==44 and fi[3]-fi[1]==44 and mon[2]<=pk[0] and pk[2]<=ad[0]+2 and ad[2]<=fi[0]+2 and fi[3]<=num[1]+1 and pk[1]==ad[1]==fi[1],f'map, plus and filter sit in a row beside the month {pk} {ad} {fi}')
    await shot(pg,'off');await pg.click('#hOnly');await pg.wait_for_timeout(300)
    x=await ev(ROW);check(x==ALL5 and await ev(TITLE)=='Visits' and await ev(ON)=='true',f'on: only the days with visits, by month: {x}')
    fits=await ev("(()=>{const w=document.querySelector('#hWeek .wd'),l=[...w.children].map(x=>x.getBoundingClientRect());return [w.scrollLeft,l[0].left>=0,l[l.length-1].right<=innerWidth,l.every((r,i)=>!i||r.left>=l[i-1].right-1)]})()")
    check(fits==[0,True,True,True],f'five visits in three months fit the row, nothing overlaps {fits}');await shot(pg,'on')
    await pg.click('#hWeek [data-day="2027-03-03"]');await pg.wait_for_timeout(300)
    check('Animal Kingdom' in await pg.inner_text('#hVis') and '*2027-03-03' in await ev(ROW),'a tap opens that day');await shot(pg,'on-mar')
    # another park's page and back: the filter stays on
    await pg.click('#hVis .vgo');await ready(pg,AK);await ev("document.getElementById('lyHome').click()");await pg.wait_for_timeout(700)
    x=await ev(ROW);check(await ev(ON)=='true' and x==ALL5.replace('*','').replace('2027-03','*2027-03'),f'still on after the map of another park ({x})')
    await pg.click('#hOnly');await pg.wait_for_timeout(300)
    v=await ev("(()=>{const w=document.querySelector('#hWeek .wd').getBoundingClientRect(),s=document.querySelector('#hWeek .sel').getBoundingClientRect();return [document.querySelector('#hWeek .sel').dataset.day,s.left>=w.left-1&&s.right<=w.right+1]})()")
    check(v==['2027-03-03',True] and (await ev(TITLE)).startswith('March') and await ev(ON)=='false',f'off: every day again, on the same day, month March ({v})')
    # on from a free day: the next visit after it is picked; the icon does not move
    await ev("document.querySelector('#hWeek [data-day=\"2027-01-02\"]').click()");await pg.wait_for_timeout(300)
    f0=(await ev(BOX,['#hOnly']))[0];check(f0==fi and await pg.locator('#hAddV .vt').is_visible(),f'a free day keeps its big Add a visit, the icon stays in place {f0}');await shot(pg,'off-free')
    await pg.click('#hOnly');await pg.wait_for_timeout(300);check('*2027-01-14' in await ev(ROW) and (await ev(BOX,['#hOnly']))[0]==fi,'on from a free day: the next visit is picked')
    # add and remove while on
    await pg.click('#hAddV');await pg.wait_for_timeout(500);await ev("document.getElementById('hBack').click()");await pg.wait_for_timeout(500);check(await ev(ON)=='true','the add page and back: still on')
    for d,p in (('2027-03-03',AK),('2027-01-15',HS),('2027-01-14',EU)):
        await ev("d=>document.querySelector('#hWeek [data-day=\"'+d+'\"]').click()",d);await pg.wait_for_timeout(200)
        if p!=await ev("__map.PACK.id"):
            await pg.click(f'#hVis [data-edit="{d}/{p}"]');await ready(pg,p)
        else: await pg.click(f'#hVis [data-edit="{d}/{p}"]')
        await pg.wait_for_timeout(500);await pg.click('#hPage .row.del');await pg.wait_for_timeout(600)
        if d=='2027-03-03': x=await ev(ROW);check(x=='Dec 2026-12-28 2026-12-29 Jan 2027-01-14 *2027-01-15',f'a removed visit leaves the row and a day with a visit is picked ({x})')
    check(not await pg.is_visible('#hOnly') and await ev("document.querySelectorAll('#hWeek .wd [data-day]').length")>=126 and (await ev(TITLE)).startswith('December'),'one month left: the icon is gone and every day is back')
    await pg.click('#hToastB');await pg.wait_for_timeout(400);check(await pg.is_visible('#hOnly') and await ev(ON)=='false','Undo brings the visit and the icon back, off')
    check(not pg.errs,f'no script errors {pg.errs[:3]}');await pg.context.close()
async def few(b):
    for vs,m in (([],'no visits'),(FIVE[:2],'visits in one month'),([('2026-11-20',HS),('2026-12-28',HS)],'a past visit in another month')):
        pg=await start(b,vs);ad=(await pg.evaluate(BOX,['#hAddV']))[0]
        check(not await pg.is_visible('#hOnly') and (not vs or ad[2]==396),f'{m}: no filter icon, the rest as before {ad}');await pg.context.close()
async def small(b):
    pg=await start(b,FIVE,375,667,'light');ev=pg.evaluate;await pg.click('#hOnly');await pg.wait_for_timeout(300)
    check(await ev(ROW)==ALL5,'375 px: the same row');await shot(pg,'on-light-375')
    await ev("document.querySelector('#hWeek .wd').scrollLeft=1e4");await pg.wait_for_timeout(500);x=await ev("Math.round(document.querySelector('#hWeek .wd').lastElementChild.getBoundingClientRect().right)")
    check(x<=375,f'the last visit can be reached ({x})');await ev("document.querySelector('#hWeek .wd').scrollLeft=0");await pg.wait_for_timeout(500)
    check(await ev("document.querySelector('#hWeek .wd').scrollLeft")==0,'and back to the first month name')
    check(not pg.errs,f'no script errors {pg.errs[:3]}');await pg.context.close()
async def side(b):
    for w,h in ((915,412),(667,375)):
        pg=await start(b,FIVE,w,h);ev=pg.evaluate
        a,p,f,v,wd=await ev(BOX,['#hAddV','#hPeek','#hOnly','#hVis','#hWeek .wd'])
        check(f[3]<=h and f[2]<=v[0] and min(f[3]-f[1],f[2]-f[0])>=44 and all(q[3]<=o[1] or o[3]<=q[1] for q,o in ((a,p),(p,f),(a,f))) and wd[3]<=min(a[1],p[1],f[1]) and wd[3]-wd[1]>=96,f'{w}x{h}: the icon joins the left column, days above it {a} {p} {f} {wd}')
        await pg.click('#hOnly');await pg.wait_for_timeout(300)
        c=await ev("(()=>{const w=document.querySelector('#hWeek .wd'),l=[...w.children].map(x=>x.getBoundingClientRect());return [l.every((r,i)=>!i||r.top>=l[i-1].bottom-1),Math.max(...l.map(r=>r.right))<=document.querySelector('#hVis').getBoundingClientRect().left]})()")
        check(await ev(ROW)==ALL5 and await ev(TITLE)=='Visits' and c==[True,True],f'{w}x{h}: visits run down the column {c}');await shot(pg,f'on-side-{w}')
        check(not pg.errs,f'no script errors {pg.errs[:3]}');await pg.context.close()
async def far(b):
    pg=await start(b,FIVE+[('2027-03-04',HS),('2027-05-20',EU),('2027-12-02',AK),('2027-12-28',HS)]);ev=pg.evaluate;await pg.click('#hOnly');await pg.wait_for_timeout(300)
    x=await ev(ROW);check(x.endswith('Mar 2027-03-03 2027-03-04 May 2027-05-20 Dec ’27 2027-12-02 2027-12-28'),f'the same month a year on carries its year ({x})')
    await ev("document.querySelector('#hWeek [data-day=\"2027-12-28\"]').click()");await pg.wait_for_timeout(300);l=await ev("document.querySelector('#hWeek .wd').scrollLeft")
    s=await ev("(()=>{const r=document.querySelector('#hWeek .sel').getBoundingClientRect();return [r.left>=0,r.right<=innerWidth]})()");check(l>0 and s==[True,True],f'the row scrolls to a later visit ({l}, {s})')
    await pg.click('#hOnly');await pg.wait_for_timeout(300);await pg.click('#hOnly');await pg.wait_for_timeout(300)
    s=await ev("(()=>{const r=document.querySelector('#hWeek .sel').getBoundingClientRect();return [document.querySelector('#hWeek .sel').dataset.day,r.left>=0,r.right<=innerWidth]})()");check(s==['2027-12-28',True,True],f'off and on again keeps the same day in view {s}');await shot(pg,'far')
    check(not pg.errs,f'no script errors {pg.errs[:3]}');await pg.context.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for n,f in (('row',row),('few',few),('small',small),('side',side),('far',far)):
            if not ONLY or n in ONLY: await f(b)
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
asyncio.run(main())
