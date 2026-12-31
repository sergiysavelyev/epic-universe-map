# Map light follows the real sun over the park right now: morning, day, evening and night from the clock, for any visit day,
# a cool blue night with lit windows and street lights, and the moon button flips day/night until the light changes.
# Run from tests/ with the site served at :8765. Writes daylight_*.png.
import asyncio,datetime,sys
from helpers import route,SEED,PICTURES
from playwright.async_api import async_playwright
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def r(rt):
    if 'themeparks.wiki' in rt.request.url or 'weather.gov' in rt.request.url: return await rt.abort()
    return await route(rt)
D='2026-12-19'
INFO="(()=>{const L=__map.LIGHT,b=__map.scene.background;let g=0;__map.scene.traverse(o=>{if(o.name==='lampGlow'&&o.visible)g=1});return {phase:L.phase,alt:L.alt,lit:L.lit,forced:L.forced,night:document.documentElement.dataset.night||'',sky:[b.r,b.g,b.b],glow:g}})()"
async def open_at(b,hm,shot=None,zoom=None):
    ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,has_touch=True,is_mobile=True,timezone_id='America/New_York')
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.set_fixed_time(datetime.datetime.fromisoformat(f'{D}T{hm}:00-05:00'))
    await pg.add_init_script(SEED+f";localStorage.setItem('parkDay:epic-universe',JSON.stringify({{v:1,date:'{D}',askedOn:'{D}'}}));localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{D}',park:'epic-universe'}}]}}));localStorage.setItem('parkVisitsSeeded','1')")
    await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map')
    for i in range(60):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    if zoom: await pg.evaluate(f"(()=>{{const c=__map.cam;c.x={zoom[0]};c.y={zoom[1]};c.s={zoom[2]};__map.req()}})()")
    await pg.wait_for_timeout(1500)
    if shot: await pg.screenshot(path=shot)
    return ctx,pg,errs
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        res={}
        for hm,want in (('08:00','morning'),('13:00','day'),('17:25','evening'),('21:00','night')):
            ctx,pg,errs=await open_at(b,hm,f'daylight_{hm[:2]}.png')
            i=await pg.evaluate(INFO);res[hm]=i
            check(i['phase']==want,f'{hm}: {want} light (sun {i["alt"]:.1f} deg)')
            check(not errs,f'{hm}: no page errors {errs[:2]}')
            if hm=='13:00':
                check(i['night']=='' and i['lit']==0 and not i['glow'],'midday: light theme, windows and street lights off')
                await pg.click('#nightB');await pg.wait_for_timeout(400);j=await pg.evaluate(INFO)
                check(j['night']=='1' and j['forced'] and j['glow'],'moon button at midday: night look with street lights')
                await pg.click('#nightB');await pg.wait_for_timeout(400);j=await pg.evaluate(INFO)
                check(j['night']=='' and not j['forced'],'tap again: back to the real light')
            if hm=='21:00':
                s=i['sky'];check(i['night']=='1' and i['lit']==1 and i['glow'],'night: dark theme, windows and street lights on')
                check(s[2]>s[0]*1.5 and s[2]>s[1],f'night sky is blue, not brown {[round(x,3) for x in s]}')
                bg=await pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--bg').trim()")
                check(bg=='#0b1328',f'night cards use night blue ({bg})')
                await pg.click('#nightB');await pg.wait_for_timeout(400);j=await pg.evaluate(INFO)
                check(j['night']=='' and j['forced'] and j['phase']=='day','moon button at night: day look until morning')
                await pg.reload()
                for k in range(60):
                    await pg.wait_for_timeout(400)
                    if not await pg.is_visible('#loadmsg'): break
                j=await pg.evaluate(INFO);check(j['forced'] and j['night']=='','the choice survives a reload the same night')
            await ctx.close()
        check(res['17:25']['lit']>0.3,'at sunset the lights are coming on')
        # another visit day open (Dec 19) at 6:43 PM on Dec 13, after dusk (5:57 PM): the map is dark like outside,
        # whichever stop is selected (Sergiy saw an evening-looking map then: it showed the 9 AM stop's low sun)
        for hm,want in (('18:43','night'),('10:00','day')):
            ctx,pg,errs=await open_at(b,'10:00')
            await pg.clock.set_fixed_time(datetime.datetime.fromisoformat(f'2026-12-13T{hm}:00-05:00'))
            await pg.reload()
            for k in range(60):
                await pg.wait_for_timeout(400)
                if not await pg.is_visible('#loadmsg'): break
            n=await pg.evaluate("__map.STEPS.length")
            await pg.evaluate("__map.pick(0)");await pg.wait_for_timeout(300);a=await pg.evaluate(INFO)
            await pg.evaluate(f"__map.pick({n-1})");await pg.wait_for_timeout(300);z=await pg.evaluate(INFO)
            print('  Dec 13',hm,'first stop',a['phase'],round(a['alt'],1),'last stop',z['phase'])
            check(a['phase']==want and z['phase']==want and abs(a['alt']-z['alt'])<0.5,f'visit on Dec 19 open at {hm} on Dec 13: {want} look from the clock, any stop')
            if want=='night': check(a['night']=='1' and a['lit']==1,'after dusk: dark theme, lights on')
            check(not errs,f'no page errors {errs[:2]}')
            await ctx.close()
        # close-ups for the eye
        for hm in ('13:00','17:25','21:00') if PICTURES else ():
            ctx,pg,errs=await open_at(b,hm,f'daylight_zoom_{hm[:2]}.png',zoom=(470,300,2.4));await ctx.close()
        await b.close()
asyncio.run(main())
print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
