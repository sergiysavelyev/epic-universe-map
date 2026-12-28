# Past visits on the add-a-visit page (Sergiy 2026-12-28): each shows its park and date, and a bin deletes it with everything
# saved for it (any park, whichever park's page is open), with Undo.
# Run from tests/ with the site served at :8765.
import asyncio,datetime,json
from helpers import route,FITOFF
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
E,M='epic-universe','magic-kingdom'
# newest first; the last one has no saved picks
PAST=[('2026-12-06',E),('2026-12-05',M),('2026-11-21',M),('2026-11-14','epcot'),('2026-10-03',E),('2026-09-12','animal-kingdom'),('2025-12-20',M)]
AHEAD=[('2026-12-20',M)]
KEYS=['parkSetup','parkDone','parkFit','parkCar','parkDayView']
def seed():
    o={'parkVisits':{'v':1,'visits':[{'date':d,'park':p} for d,p in PAST+AHEAD]},'parkVisitsSeeded':1,'parkSetupSplit:'+E:1}
    for d,p in PAST[:-1]+AHEAD:
        o[f'parkSetup:{p}:{d}']={'v':1,'rides':['drr','wing','fyre'] if p==E else ['space','bigthunder'] if p==M else ['x1','x2'],'arrival':'drive','riderIn':None}
        o[f'parkDone:{p}:{d}']={'start':530,'drr':600} if p==E else {'start':530,'space':600}
        o[f'parkFit:{p}:{d}']='1';o[f'parkCar:{p}:{d}']={'x':1,'y':2}
        if p!=E: o[f'parkDayView:{p}:{d}']={'sum':'9 rides, lunch'}
    return FITOFF+"if(!sessionStorage.getItem('seeded')){sessionStorage.setItem('seeded','1');const o="+json.dumps(o)+";for(const k in o)localStorage.setItem(k,typeof o[k]==='string'?o[k]:JSON.stringify(o[k]))}"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York',color_scheme='dark')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-09T10:00:00-05:00'))
        await pg.add_init_script(seed());await pg.route('**/*',route);await pg.goto(URL);await pg.wait_for_timeout(2500)
        saved=lambda park,d: pg.evaluate("([p,d,ks])=>ks.map(k=>localStorage.getItem(k+':'+p+':'+d))",[park,d,KEYS])
        visits=lambda: pg.evaluate("JSON.parse(localStorage.getItem('parkVisits')).visits.map(v=>v.date+'/'+v.park)")
        rows=lambda: pg.evaluate("[...document.querySelectorAll('#hPage .prow')].map(r=>[r.querySelector('.pdel').dataset.pastdel,r.querySelector('.rt').innerText,r.querySelector('.row').disabled])")
        bin=lambda park,d: pg.click(f'[data-pastdel="{d}/{park}"]')
        async def add(day):
            await pg.evaluate("document.getElementById('hAddV').click()");await pg.wait_for_timeout(600)
            if await pg.locator(f'#hPage [data-d="{day}"]').count(): await pg.click(f'#hPage [data-d="{day}"]')
            await pg.wait_for_timeout(400)
        await add('2026-12-23')
        R=await rows()
        check([r[0] for r in R]==[f'{d}/{q}' for d,q in PAST[:5]],f'the newest five are listed ({len(R)})')
        check('Magic Kingdom\nSaturday, December 5' in R[1][1] and 'Magic Kingdom\nSaturday, November 21' in R[2][1],'two visits to the same park tell apart by date')
        await pg.click('[data-pastall]');await pg.wait_for_timeout(200);R=await rows()
        check(len(R)==7 and 'December 20, 2025' in R[6][1],"all are shown on a tap, last year's with its year")
        check(R[6][2] and 'no saved picks' in R[6][1] and not R[1][2],'a visit with no picks can only be deleted')
        # another park's visit
        was=await saved(M,'2026-12-05');keep=await saved(M,'2026-11-21');ahead=await saved(M,'2026-12-20')
        await bin(M,'2026-12-05');await pg.wait_for_timeout(300)
        check(all(was) and not any(await saved(M,'2026-12-05')) and '2026-12-05/'+M not in await visits() and len(await rows())==6,"another park's past visit goes, with all that was saved for it")
        check(await saved(M,'2026-11-21')==keep and await saved(M,'2026-12-20')==ahead and '2026-12-20/'+M in await visits(),'the other visits to that park keep theirs')
        check(await pg.is_visible('#hPage') and 'Deleted Magic Kingdom, December 5.' in await pg.inner_text('#hToast'),'the page stays, with a note')
        await pg.click('#hToastB');await pg.wait_for_timeout(300)
        check(await saved(M,'2026-12-05')==was and '2026-12-05/'+M in await visits() and len(await rows())==7,'Undo brings it all back')
        # this page's park, then a second one right after: one Undo for both
        w1=await saved(E,'2026-12-06');w2=await saved(M,'2026-12-05')
        await bin(E,'2026-12-06');await pg.wait_for_timeout(200)
        check(not any(await saved(E,'2026-12-06')),"this park's past visit goes too")
        await bin(M,'2026-12-05');await pg.wait_for_timeout(200)
        check('Deleted 2 past visits.' in await pg.inner_text('#hToast'),'two in a row are counted together')
        await pg.click('#hToastB');await pg.wait_for_timeout(300)
        check(await saved(E,'2026-12-06')==w1 and await saved(M,'2026-12-05')==w2 and len(await rows())==7,'one Undo brings both back')
        # after the note is gone the delete stays, also after a restart
        await bin(M,'2026-11-21');await pg.wait_for_timeout(200);await pg.clock.run_for(7000)
        await pg.reload();await pg.wait_for_timeout(2500)
        check('2026-11-21/'+M not in await visits() and not any(await saved(M,'2026-11-21')),'a deleted visit stays deleted after a restart')
        # picking one still starts from it, and says which visit it is
        await pg.evaluate("history.replaceState(null,'',location.pathname)");await pg.goto(URL);await pg.wait_for_timeout(2500)
        await add('2026-12-23');await pg.click(f'#hPage [data-like="2026-12-05"]');await pg.wait_for_timeout(300)
        t=await pg.inner_text('#hPage')
        check('Like December 5' in t and ('Magic Kingdom · 9 rides, lunch' in t or 'Magic Kingdom · 2 rides' in t),f'the next step names the park and the date ({t[:90]!r})')
        await pg.click('#hBack');await pg.wait_for_timeout(300);await pg.click('#hBack');await pg.wait_for_timeout(300)
        # a day with that park already planned: not offered twice, still deletable
        await pg.click('#hPage [data-d="2026-12-20"]');await pg.wait_for_timeout(300);R={r[0]:r for r in await rows()}
        check(R['2026-12-05/'+M][2] and 'already planned' in R['2026-12-05/'+M][1] and not R['2026-12-06/'+E][2],'a park planned that day is dimmed, its bin still there')
        # removing a visit ahead of another park also takes its picks with it, and Undo returns them
        await pg.click('#hBack');await pg.wait_for_timeout(300);await pg.click('#hBack');await pg.wait_for_timeout(700)
        await pg.click('#hWeek [data-day="2026-12-20"]');await pg.wait_for_timeout(400);ahead=await saved(M,'2026-12-20')
        await pg.evaluate("document.querySelector('.ved').click()");await pg.wait_for_timeout(600);await pg.click('#hPage [data-del]');await pg.wait_for_timeout(600)
        check(not any(await saved(M,'2026-12-20')),"Remove visit on another park's day leaves nothing behind")
        await pg.click('#hToastB');await pg.wait_for_timeout(400)
        check((await saved(M,'2026-12-20'))[:4]==ahead[:4] and '2026-12-20/'+M in await visits(),'and Undo brings it back')
        check(not errs,f'no page errors {errs}')
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
