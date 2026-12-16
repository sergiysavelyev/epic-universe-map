# AR look: My day > AR look picks how the walking line looks through the camera (12 looks, Seasonal switch like Your marker),
# the line curves through turns along the surveyed walkways, the route stays red in every look, the view stops redrawing
# when the phone is still, and reduced motion keeps the look still. Fake camera, fixed GPS spot, simulated compass.
# Run from tests/ with the site served at :8765. Writes arlook_*.png (arlook_ar_<look>.png for every look).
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
async def open_at(b,D,hm,reduced=False,dpr=1):
    ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=dpr,has_touch=True,is_mobile=True,timezone_id='America/New_York',
        reduced_motion='reduce' if reduced else 'no-preference',permissions=['geolocation','camera'],geolocation={'latitude':0,'longitude':0})
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.set_fixed_time(datetime.datetime.fromisoformat(f'{D}T{hm}:00-05:00'))
    await pg.add_init_script(SEED+f";localStorage.setItem('parkDay:epic-universe',JSON.stringify({{v:1,date:'{D}',askedOn:'{D}'}}));localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{D}',park:'epic-universe'}}]}}));localStorage.setItem('parkVisitsSeeded','1')")
    await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map')
    for i in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    return ctx,pg,errs
# stand a little past security, heading for stop 1, then face along the route
async def open_ar(ctx,pg):
    geo=await pg.evaluate("""()=>{const m=__map,s=m.STOPS[0].xy,t=m.STOPS[1].xy;const x=s[0]+(t[0]-s[0])*0.15,y=s[1]+(t[1]-s[1])*0.15;
      const KX=Math.cos(%s*Math.PI/180)*111320,KY=110574,X0=-470,Y0=-180;return {latitude:%s-(y+Y0)/KY,longitude:(x+X0)/KX+%s}}"""%(LAT0,LAT0,LON0))
    await ctx.set_geolocation({'latitude':geo['latitude'],'longitude':geo['longitude'],'accuracy':6})
    await pg.evaluate("__map.pick(1)");await pg.click('#arB');await pg.wait_for_timeout(1500)
    await ori(pg,0,8);await pg.wait_for_timeout(300)
    hd=await pg.evaluate("""()=>{const A=__ar.AR,g=__map.S.gps,ra=__ar.ARVIEW.routeAhead(A.path,g.x,g.y,60,1),q=ra.pts.find(p=>p[2]>=8);return Math.atan2(q[0]-g.x,-(q[1]-g.y))*180/Math.PI}""")
    a=(360-hd)%360;await ori(pg,a,30);await pg.wait_for_timeout(400);return a
async def ori(pg,alpha,n,beta=75):
    for _ in range(n):
        await pg.evaluate(f"window.dispatchEvent(new DeviceOrientationEvent('deviceorientationabsolute',{{alpha:{alpha},beta:{beta},gamma:0,absolute:true}}))");await pg.wait_for_timeout(40)
RED="(()=>{const c=document.getElementById('arC'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=0;i<d.length;i+=16)if(d[i]>150&&d[i+1]<110&&d[i+2]<110&&d[i+3]>100)n++;return n})()"
LOOK="__ar.LOOK"
async def main():
    async with async_playwright() as p:
        ex='/opt/pw-browsers/chromium';kw={'executable_path':ex} if os.path.exists(ex) else {}
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'],**kw)
        ctx,pg,errs=await open_at(b,'2026-12-19','13:00',dpr=2)
        m=await pg.evaluate(LOOK)
        check(m['id']=='classic' and m['seasonal'] and m['now']=='snow',f'default: Classic with Seasonal on, Snowfall in the holiday season {m}')
        await pg.evaluate("__map.openSetup(false)");await pg.wait_for_timeout(400)
        row=await pg.inner_text('[data-go="arlook"]')
        check('Route and AR' in row and 'Snowfall' in row,f'My day has an AR look row showing the look now ({row!r})')
        same=await pg.evaluate("document.querySelector('[data-go=arlook]').parentElement===document.querySelector('[data-go=marker]').parentElement")
        check(same,'AR look sits next to Your marker')
        await mday(pg,'arlook')
        n=await pg.evaluate("document.querySelectorAll('#setupBody [data-arlook]').length")
        check(n==12,f'AR look page shows 12 tiles ({n})')
        sel=await pg.evaluate("[...document.querySelectorAll('#setupBody [data-arlook][aria-checked=true]')].map(b=>b.dataset.arlook)")
        check(sel==['snow'],f'the tile of the look in use is selected {sel}')
        ink=await pg.evaluate("(()=>{const c=document.querySelector('#setupBody [data-arlook=neon] canvas');const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=0;i<d.length;i+=4)if(d[i]>180&&d[i+1]<90)n++;return n})()")
        check(ink>200,f'tiles are drawn with the red route ({ink} px)')
        check(await pg.is_checked('[data-aseason]'),'Seasonal is on')
        await pg.screenshot(path='arlook_page.png')
        await pg.click('#setupBody [data-arlook=neon]');await pg.wait_for_timeout(300)
        m=await pg.evaluate(LOOK);check(m['now']=='neon' and not m['seasonal'],f'tapping Neon glow uses it and turns Seasonal off {m}')
        check(not await pg.is_checked('[data-aseason]'),'Seasonal switch shows off')
        await pg.click('[data-aseason]');await pg.wait_for_timeout(200)
        m=await pg.evaluate(LOOK);check(m['now']=='snow' and m['id']=='neon',f'Seasonal on again: Snowfall for the season, Neon glow kept {m}')
        mk=await pg.evaluate("__map.MARK");check(mk['now']=='snowman',f'the marker keeps its own setting {mk}')
        await pg.evaluate("__map.closeSetup()");await pg.wait_for_timeout(300)
        # AR: the line curves, stays red, takes the look's colours
        await open_ar(ctx,pg)
        st=await pg.evaluate("""()=>{const P=__ar.AR.path;let mx=0;for(let i=1;i<P.length-1;i++){const a=Math.atan2(P[i][1]-P[i-1][1],P[i][0]-P[i-1][0]),b=Math.atan2(P[i+1][1]-P[i][1],P[i+1][0]-P[i][0]);let d=Math.abs(b-a)*180/Math.PI;if(d>180)d=360-d;
          const L=Math.min(Math.hypot(P[i][0]-P[i-1][0],P[i][1]-P[i-1][1]),Math.hypot(P[i+1][0]-P[i][0],P[i+1][1]-P[i][1]));if(L>0.3)mx=Math.max(mx,d)}
          return {n:P.length,mx,chip:getComputedStyle(document.getElementById('arWord')).backgroundColor,ring:getComputedStyle(document.getElementById('arGuide')).borderTopColor}}""")
        check(st['mx']<40,f"the AR line has no sharp corners left (largest bend {st['mx']:.1f} deg over {st['n']} points)")
        check('18, 36, 72' in st['chip'],f"labels take the Snowfall colours ({st['chip']}, ring {st['ring']})")
        red=await pg.evaluate(RED);check(red>200,f'the route is red on the ground ({red})')
        await pg.screenshot(path='arlook_ar_snow.png')
        for L in ['classic','neon','minimal','steps','stardust','bubbles','lights','stars','leaves','pumpkins','ghosts']:
            await pg.evaluate(f"__ar.setArLook({{id:'{L}',seasonal:false}})");await pg.wait_for_timeout(250)
            await pg.screenshot(path=f'arlook_ar_{L}.png');red=await pg.evaluate(RED)
            check(red>200,f'{L}: the route is still red ({red})')
        # still phone: after 3 s the view stops redrawing and the animation clock stops
        await pg.evaluate("__ar.setArLook({id:'snow',seasonal:true})");await pg.wait_for_timeout(3800)
        s1=await pg.evaluate("[__ar.AR.idle,__ar.AR.t,document.getElementById('arC').toDataURL().length]");await pg.wait_for_timeout(700)
        s2=await pg.evaluate("[__ar.AR.idle,__ar.AR.t,document.getElementById('arC').toDataURL().length]")
        check(s1[0] and s2[0] and s1[1]==s2[1],f'idle: the view is still and the snow stops {s1} {s2}')
        a=await pg.evaluate("__ar.AR.axes.fwd[0]");await ori(pg,40,10);await pg.wait_for_timeout(200)
        s3=await pg.evaluate("[__ar.AR.idle,__ar.AR.t]");check(not s3[0] and s3[1]>s2[1],f'moving the phone wakes it up {s3}')
        await pg.click('#arX');await pg.wait_for_timeout(300)
        await pg.reload()
        for k in range(80):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        m=await pg.evaluate(LOOK);check(m['id']=='snow' and m['seasonal'],f'the pick survives a reload {m}')
        check(not errs,f'day: no page errors {errs[:2]}')
        await ctx.close()
        # the look follows the same season as the marker: Christmas Day is inside the park's holiday season (snowman, snowfall);
        # July 4 is a one-day holiday outside any park season (star marker, sparkler stars)
        for D,want,wm in (('2026-12-25','snow','snowman'),('2027-07-04','stars','star')):
            ctx,pg,errs=await open_at(b,D,'10:00')
            m=await pg.evaluate(LOOK);mk=await pg.evaluate("__map.MARK")
            check(m['now']==want and mk['now']==wm,f'{D}: {want} with the {wm} marker {m} {mk}')
            await ctx.close()
        # night: tiles in the night look
        ctx,pg,errs=await open_at(b,'2026-12-19','21:00',dpr=2)
        await pg.evaluate("__map.openSetup(false)");await pg.wait_for_timeout(400);await mday(pg,'arlook');await pg.screenshot(path='arlook_night_page.png')
        check(not errs,f'night: no page errors {errs[:2]}')
        await ctx.close()
        # reduced motion: the look is drawn still
        ctx,pg,errs=await open_at(b,'2026-12-19','13:00',reduced=True)
        a=await open_ar(ctx,pg);t1=await pg.evaluate("__ar.AR.t");await ori(pg,a+3,20);t2=await pg.evaluate("__ar.AR.t")
        check(t1==0 and t2==0,f'reduced motion: snow and arrows do not move ({t1}, {t2})')
        check(await pg.evaluate(RED)>200,'reduced motion: the route still shows')
        check(not errs,f'reduced motion: no page errors {errs[:2]}')
        await ctx.close()
        await b.close()
    print('PASS' if ok else 'FAIL');sys.exit(0 if ok else 1)
asyncio.run(main())
