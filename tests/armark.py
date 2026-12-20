# AR entrance marker (Sergiy 2026-12-20: the line on the ground floated off the walkways, so it was removed): facing the
# stop, a pin stands on its entrance near the middle of the screen; facing away, none is drawn; no route line is drawn on
# the camera; the marker knows when survey building outlines hide the entrance; the view stops redrawing when still and
# reduced motion keeps it still. My day > Route colour keeps only the colour. Fake camera, fixed GPS spot, simulated compass.
# Run from tests/ with the site served at :8765. Writes armark_*.png.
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
LAT0,LON0=28.4435,-81.4477
async def open_at(b,D,hm,reduced=False):
    ctx=await b.new_context(viewport={'width':412,'height':915},has_touch=True,is_mobile=True,timezone_id='America/New_York',
        reduced_motion='reduce' if reduced else 'no-preference',permissions=['geolocation','camera'],geolocation={'latitude':0,'longitude':0})
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.set_fixed_time(datetime.datetime.fromisoformat(f'{D}T{hm}:00-05:00'))
    await pg.add_init_script(SEED+f";localStorage.setItem('parkDay:epic-universe',JSON.stringify({{v:1,date:'{D}',askedOn:'{D}'}}));localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{D}',park:'epic-universe'}}]}}));localStorage.setItem('parkVisitsSeeded','1')")
    await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map')
    for i in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    return ctx,pg,errs
async def ori(pg,alpha,n,beta=80):
    for _ in range(n):
        await pg.evaluate(f"window.dispatchEvent(new DeviceOrientationEvent('deviceorientationabsolute',{{alpha:{alpha},beta:{beta},gamma:0,absolute:true}}))");await pg.wait_for_timeout(40)
# stand `f` of the way from the previous stop to stop k (map metres converted to GPS), open AR, face the entrance
async def stand(ctx,pg,k,f):
    geo=await pg.evaluate("""([k,f])=>{const m=__map,s=m.STOPS[k-1].xy,t=m.STOPS[k].xy;const x=s[0]+(t[0]-s[0])*f,y=s[1]+(t[1]-s[1])*f;
      const KX=Math.cos(%s*Math.PI/180)*111320,KY=110574,X0=-470,Y0=-180;return {latitude:%s-(y+Y0)/KY,longitude:(x+X0)/KX+%s}}"""%(LAT0,LAT0,LON0),[k,f])
    await ctx.set_geolocation({'latitude':geo['latitude'],'longitude':geo['longitude'],'accuracy':6})
    await pg.evaluate(f"__map.pick({k})")
    if await pg.evaluate("document.getElementById('ar').hidden"): await pg.click('#arB');await pg.wait_for_timeout(1500)
    await ori(pg,0,6);await pg.wait_for_timeout(300)
    hd=await pg.evaluate("(()=>{const g=__map.S.gps,t=__ar.arTarget().xy;return Math.atan2(t[0]-g.x,-(t[1]-g.y))*180/Math.PI})()")
    a=(360-hd)%360;await ori(pg,a,30);await pg.wait_for_timeout(400);return a
RED="(()=>{const c=document.getElementById('arC'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=0;i<d.length;i+=16)if(d[i]>150&&d[i+1]<110&&d[i+2]<110&&d[i+3]>100)n++;return n})()"
MK="(()=>{const m=__ar.AR.mk,g=__map.S.gps,t=__ar.arTarget().xy;return {spot:m&&m.spot,hid:m&&m.hid,want:__ar.ARVIEW.sightBlocked([g.x,g.y],t,__ar.sightPolys(),6)}})()"
async def main():
    async with async_playwright() as p:
        ex='/opt/pw-browsers/chromium';kw={'executable_path':ex} if os.path.exists(ex) else {}
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'],**kw)
        ctx,pg,errs=await open_at(b,'2026-12-19','13:00')
        await pg.evaluate("__map.openSetup(false)");await pg.wait_for_timeout(400)
        row=await pg.inner_text('[data-go="arlook"]')
        check('Route colour' in row and 'Red' in row,f'My day has a Route colour row ({row!r})')
        await mday(pg,'arlook')
        n=await pg.evaluate("[document.querySelectorAll('#setupBody [data-route]').length,document.querySelectorAll('#setupBody [data-arlook],#setupBody [data-aseason]').length]")
        check(n==[5,0],f'the page has the 5 route colours and no AR line looks {n}')
        await pg.evaluate("__map.closeSetup()");await pg.wait_for_timeout(300)
        found=None
        for k in range(1,8):
            for f in (0.5,0.75,0.9):
                await stand(ctx,pg,k,f);m=await pg.evaluate(MK)
                check(m['spot'] is not None and abs(m['spot']['x']-206)<30,f'stop {k} at {f}: facing the entrance puts the marker near the middle {m["spot"]}')
                check(m['hid']==m['want'],f'stop {k} at {f}: behind buildings = {m["hid"]} matches the survey outlines')
                if found is None or (found[2] and not m['hid']): found=(k,f,m['hid'])
        check(await pg.evaluate(RED)==0,'no route line is drawn over the camera')
        k,f,_=found;a=await stand(ctx,pg,k,f);await pg.screenshot(path='armark_facing.png')
        await ori(pg,(a+120)%360,30);await pg.wait_for_timeout(300)
        m=await pg.evaluate(MK);check(m['spot'] is None,f'turned away: no marker {m["spot"]}')
        await ori(pg,a,30);await pg.wait_for_timeout(3800)
        s1=await pg.evaluate("[__ar.AR.idle,__ar.AR.t]");await pg.wait_for_timeout(700);s2=await pg.evaluate("[__ar.AR.idle,__ar.AR.t]")
        check(s1[0] and s2[0] and s1[1]==s2[1],f'idle: the view is still {s1} {s2}')
        await ori(pg,(a+30)%360,10);await pg.wait_for_timeout(200)
        s3=await pg.evaluate("[__ar.AR.idle,__ar.AR.t]");check(not s3[0] and s3[1]>s2[1],f'moving the phone wakes it up {s3}')
        check(not errs,f'no page errors {errs[:2]}')
        await ctx.close()
        ctx,pg,errs=await open_at(b,'2026-12-19','13:00',reduced=True)
        a=await stand(ctx,pg,1,0.75);t1=await pg.evaluate("__ar.AR.t");await ori(pg,a+3,20);t2=await pg.evaluate("__ar.AR.t")
        check(t1==0 and t2==0,f'reduced motion: the marker rings do not move ({t1}, {t2})')
        check(await pg.evaluate("!!(__ar.AR.mk&&__ar.AR.mk.spot)"),'reduced motion: the marker still shows')
        check(not errs,f'reduced motion: no page errors {errs[:2]}')
        await ctx.close();await b.close()
    print('PASS' if ok else 'FAIL');sys.exit(0 if ok else 1)
asyncio.run(main())
