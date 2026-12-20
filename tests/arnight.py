"""AR walking view and night mode, with a fake camera, a fixed GPS spot and simulated compass readings.
Run from tests/ with the site served on :8765 (see README). Writes arnight_*.png."""
import asyncio, math, sys
from helpers import route2,SEED
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:8765/index.html#map'

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader',
                                          '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'])
        ok = True
        for vp in ({'width': 412, 'height': 915}, {'width': 375, 'height': 667}):
            ctx = await b.new_context(viewport=vp, color_scheme='dark', has_touch=True, is_mobile=True,
                                      permissions=['geolocation', 'camera'], geolocation={'latitude': 0, 'longitude': 0})
            pg = await ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.add_init_script(SEED);await pg.route('**/*', route2)
            await pg.goto(URL)
            for _ in range(80):
                await pg.wait_for_timeout(500)
                if not await pg.is_visible('#loadmsg'): break
            # stand a little past security, heading for stop 1
            geo = await pg.evaluate("""()=>{const m=__map,s=m.STOPS[0].xy,t=m.STOPS[1].xy;const x=s[0]+(t[0]-s[0])*0.15,y=s[1]+(t[1]-s[1])*0.15;
              const LAT0=28.4435,LON0=-81.4477,KX=Math.cos(LAT0*Math.PI/180)*111320,KY=110574,X0=-470,Y0=-180;
              return {latitude:LAT0-(y+Y0)/KY,longitude:(x+X0)/KX+LON0,hd:Math.atan2(t[0]-x,-(t[1]-y))*180/Math.PI}}""")
            await ctx.set_geolocation({'latitude': geo['latitude'], 'longitude': geo['longitude'], 'accuracy': 6})
            await pg.evaluate("__map.pick(1)")
            # the map light follows the sun; the moon button flips to the other look (night at daytime), screenshot the map
            was = await pg.evaluate("document.documentElement.dataset.night||''")
            await pg.click('#nightB'); await pg.wait_for_timeout(1500)
            night = await pg.evaluate("document.documentElement.dataset.night||''")
            night = '1' if night != was else 'same'
            await pg.screenshot(path=f"arnight_night_{vp['width']}.png")
            # AR: open, then feed compass readings facing roughly toward the stop, phone tilted a bit down
            await pg.click('#arB'); await pg.wait_for_timeout(1500)
            # first reading starts the route; then face along it (toward the point 8 m ahead)
            await pg.evaluate("window.dispatchEvent(new DeviceOrientationEvent('deviceorientationabsolute',{alpha:0,beta:75,gamma:0,absolute:true}))")
            await pg.wait_for_timeout(400)
            hd = await pg.evaluate("""()=>{const A=__ar.AR,g=__map.S.gps,ra=__ar.ARVIEW.routeAhead(A.path,g.x,g.y,60,1),q=ra.pts.find(p=>p[2]>=8);
              return Math.atan2(q[0]-g.x,-(q[1]-g.y))*180/Math.PI}""")
            alpha = (360 - hd) % 360
            for _ in range(30):
                await pg.evaluate(f"window.dispatchEvent(new DeviceOrientationEvent('deviceorientationabsolute',{{alpha:{alpha},beta:75,gamma:0,absolute:true}}))")
                await pg.wait_for_timeout(40)
            await pg.wait_for_timeout(600)
            st = await pg.evaluate("""()=>({open:!document.getElementById('ar').hidden,live:document.getElementById('ar').classList.contains('live'),load:getComputedStyle(document.getElementById('arLoad')).display,video:document.getElementById('arV').videoWidth,
              word:document.getElementById('arWord').textContent,dest:document.getElementById('arDest').textContent,to:document.getElementById('arTo').textContent,
              hint:document.getElementById('arHint').style.display,
              mini:(()=>{const c=document.getElementById('arMini'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let r=0;for(let i=0;i<d.length;i+=4)if(d[i]>200&&d[i+1]<80&&d[i+2]<80)r++;return r})(),
              red:(()=>{const c=document.getElementById('arC'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=0;i<d.length;i+=16)if(d[i]>150&&d[i+1]<110&&d[i+2]<110&&d[i+3]>100)n++;return n})()})""")
            # face the stop's entrance itself: the marker stands on it
            hd2 = await pg.evaluate("(()=>{const g=__map.S.gps,t=__ar.arTarget().xy;return Math.atan2(t[0]-g.x,-(t[1]-g.y))*180/Math.PI})()")
            for _ in range(30):
                await pg.evaluate(f"window.dispatchEvent(new DeviceOrientationEvent('deviceorientationabsolute',{{alpha:{(360-hd2)%360},beta:80,gamma:0,absolute:true}}))")
                await pg.wait_for_timeout(40)
            await pg.wait_for_timeout(300)
            sp = await pg.evaluate("__ar.AR.mk&&__ar.AR.mk.spot")
            st['spot'] = bool(sp) and abs(sp['x'] - vp['width'] / 2) < 30
            await pg.screenshot(path=f"arnight_ar_{vp['width']}.png")
            # turn away: the guide should say to turn around
            for _ in range(30):
                await pg.evaluate(f"window.dispatchEvent(new DeviceOrientationEvent('deviceorientationabsolute',{{alpha:{(alpha+180)%360},beta:75,gamma:0,absolute:true}}))")
                await pg.wait_for_timeout(40)
            await pg.wait_for_timeout(300)
            back = await pg.evaluate("document.getElementById('arWord').textContent")
            first_open = await pg.evaluate("!document.getElementById('arMore').hidden")
            await pg.click('#arX'); await pg.wait_for_timeout(300)
            await pg.click('#arB'); await pg.wait_for_timeout(800)
            later_closed = await pg.evaluate("document.getElementById('arMore').hidden")
            await pg.screenshot(path=f"arnight_ar_compact_{vp['width']}.png")
            await pg.click('#arInfo'); await pg.wait_for_timeout(200)
            info_opens = await pg.evaluate("!document.getElementById('arMore').hidden")
            await pg.click('#arX'); await pg.wait_for_timeout(300)
            closed = await pg.evaluate("document.getElementById('ar').hidden")
            cam_off = await pg.evaluate("!document.getElementById('arV').srcObject")
            await pg.click('#nightB'); await pg.wait_for_timeout(300)
            day = await pg.evaluate("document.documentElement.dataset.night||''") == was
            nxt = await pg.evaluate("__map.STEPS[__map.STEPS.findIndex((s,k)=>k>0)].short")  # the plan's first stop
            print(vp['width'], {'night': night, **st, 'turned_away': back, 'closed': closed, 'camera_released': cam_off, 'day_again': day, 'info': [first_open, later_closed, info_opens], 'errors': errs[:3]})
            good = (not first_open) and later_closed and info_opens and night == '1' and st['dest'].startswith(nxt+' · ') and st['word'] == 'Straight ahead' and st['open'] and st['live'] and st['load'] == 'none' and st['video'] > 0 and st['red'] == 0 and st['spot'] and st['mini'] > 20 and back == 'Turn around' and closed and cam_off and day and not errs
            ok = ok and good
            await ctx.close()
        await b.close()
        print('PASS' if ok else 'FAIL')
        sys.exit(0 if ok else 1)

asyncio.run(main())
