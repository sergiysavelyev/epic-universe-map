# Your location marker: pick one of 14 styles in My day > Your marker (not in Layers) (same drawing as the map), Seasonal swaps in the
# season's marker (Dec 19 is in the park's holiday season, so the snowman), the pick survives a reload,
# no red, and nothing breaks at night or with reduced motion. Run from tests/ with the site served at :8765.
# Writes marker_*.png.
import asyncio,datetime,sys,os
from helpers import route,SEED,mday
from playwright.async_api import async_playwright
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    if 'themeparks.wiki' in rt.request.url or 'weather.gov' in rt.request.url: return await rt.abort()
    return await route(rt)
D='2026-12-19'
GPS="(()=>{const m=__map,S=m.S;const p=m.STOPS[5].xy;S.gps={x:p[0]+30,y:p[1]+40,acc:8};S.head=40;const c=m.cam;c.x=S.gps.x;c.y=S.gps.y;c.s=3;m.req()})()"
async def open_at(b,hm,reduced=False,keep=None):
    ctx=keep or await b.new_context(viewport={'width':412,'height':915},device_scale_factor=2,has_touch=True,is_mobile=True,timezone_id='America/New_York',reduced_motion='reduce' if reduced else 'no-preference')
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.set_fixed_time(datetime.datetime.fromisoformat(f'{D}T{hm}:00-05:00'))
    await pg.add_init_script(SEED+f";localStorage.setItem('parkDay:epic-universe',JSON.stringify({{v:1,date:'{D}',askedOn:'{D}'}}));localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{D}',park:'epic-universe'}}]}}));localStorage.setItem('parkVisitsSeeded','1')")
    await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map')
    for i in range(60):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    await pg.evaluate(GPS);await pg.wait_for_timeout(600)
    return ctx,pg,errs
MK="__map.MARK"
async def main():
    async with async_playwright() as p:
        ex='/opt/pw-browsers/chromium';kw={'executable_path':ex} if os.path.exists(ex) else {}
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'],**kw)
        ctx,pg,errs=await open_at(b,'13:00')
        m=await pg.evaluate(MK)
        check(m['id']=='halo' and m['seasonal'] and m['now']=='snowman',f'default: Glass halo with Seasonal on, snowman in the holiday season {m}')
        await pg.screenshot(path='marker_day_map.png')
        await pg.click('#lyLayers');await pg.wait_for_timeout(300)
        check(await pg.evaluate("!document.querySelector('#layersP [data-mark]')"),'Layers has no marker picker (one way in: My day)')
        await pg.click('#lyLayers');await pg.wait_for_timeout(200)
        await pg.evaluate("__map.openSetup(false)");await pg.wait_for_timeout(400)
        row=await pg.inner_text('[data-go="marker"]')
        check('Your marker' in row and 'Snowman' in row,f'My day has a Your marker row showing the marker now ({row!r})')
        await mday(pg,'marker')
        n=await pg.evaluate("document.querySelectorAll('#setupBody [data-mark]').length")
        check(n==14,f'Your marker page shows 14 tiles ({n})')
        sel=await pg.evaluate("[...document.querySelectorAll('#setupBody [data-mark][aria-checked=true]')].map(b=>b.dataset.mark)")
        check(sel==['snowman'],f'the tile of the marker on the map is selected {sel}')
        ink=await pg.evaluate("(()=>{const c=document.querySelector('#setupBody [data-mark=balloon] canvas');const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=3;i<d.length;i+=4)if(d[i]>40)n++;return n})()")
        check(ink>200,f'tiles are drawn ({ink} px)')
        check(await pg.is_checked('[data-mseason]'),'Seasonal is on')
        await pg.screenshot(path='marker_day_page.png')
        await pg.click('#setupBody [data-mark=balloon]');await pg.wait_for_timeout(300)
        m=await pg.evaluate(MK)
        check(m['now']=='balloon' and not m['seasonal'],f'tapping Balloon shows it and turns Seasonal off {m}')
        check(not await pg.is_checked('[data-mseason]'),'Seasonal switch shows off')
        await pg.click('[data-mseason]');await pg.wait_for_timeout(200)
        m=await pg.evaluate(MK);check(m['now']=='snowman' and m['id']=='balloon',f'Seasonal on again: snowman for the season, balloon kept {m}')
        await pg.click('[data-mseason]');await pg.click('#setupBody [data-mark=ghost]');await pg.wait_for_timeout(200)
        m=await pg.evaluate(MK);check(m['now']=='ghost',f'a seasonal marker can be picked any day {m}')
        await pg.click('#setupBody [data-mark=comet]');await pg.wait_for_timeout(200)
        await pg.reload()
        for k in range(60):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        m=await pg.evaluate(MK);check(m['id']=='comet' and not m['seasonal'],f'the pick survives a reload {m}')
        check(not errs,f'day: no page errors {errs[:2]}')
        await ctx.close()
        # night: the tiles and the map marker use the night look
        ctx,pg,errs=await open_at(b,'21:00')
        check(await pg.evaluate("document.documentElement.dataset.night||''")=='1','9 PM is night')
        await pg.screenshot(path='marker_night_map.png')
        await pg.evaluate("__map.openSetup(false)");await pg.wait_for_timeout(400);await mday(pg,'marker');await pg.screenshot(path='marker_night_page.png')
        check(not errs,f'night: no page errors {errs[:2]}')
        await ctx.close()
        # reduced motion: the marker is drawn still
        ctx,pg,errs=await open_at(b,'13:00',reduced=True)
        a=await pg.screenshot(clip={'x':150,'y':380,'width':120,'height':120});await pg.evaluate("__map.req()");await pg.wait_for_timeout(700)
        c=await pg.screenshot(clip={'x':150,'y':380,'width':120,'height':120})
        check(a==c,'reduced motion: the marker does not move')
        check(not errs,f'reduced motion: no page errors {errs[:2]}')
        await ctx.close();await b.close()
asyncio.run(main())
print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
