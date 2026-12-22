"""AR edge cases: no ground line drawn; weak GPS says the marker is rough; outside the park the distance shows,
in miles on a US phone and km elsewhere (units follow the phone's region)."""
import asyncio,sys

from helpers import route2,SEED
from playwright.async_api import async_playwright
async def run(b,lat,lon,acc,tag,loc='en-US'):
    ctx=await b.new_context(locale=loc,viewport={'width':412,'height':915},has_touch=True,is_mobile=True,permissions=['geolocation','camera'],geolocation={'latitude':lat,'longitude':lon,'accuracy':acc})
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));await pg.add_init_script(SEED);await pg.route('**/*',route2);await pg.goto('http://localhost:8765/index.html#map')
    for _ in range(80):
      await pg.wait_for_timeout(500)
      if not await pg.is_visible('#loadmsg'):break
    await pg.evaluate("__map.pick(__map.STOPS.findIndex(s=>s.id==='stardust'))")   # always the same stop: the first one changes with the time of day
    await pg.click('#arB');await pg.wait_for_timeout(1500)
    for _ in range(25):
      await pg.evaluate("window.dispatchEvent(new DeviceOrientationEvent('deviceorientationabsolute',{alpha:10,beta:75,gamma:0,absolute:true}))");await pg.wait_for_timeout(40)
    await pg.wait_for_timeout(400)
    r=await pg.evaluate("""()=>({hint:document.querySelector('#arHint span').textContent,dest:document.getElementById('arDest').textContent,to:document.getElementById('arTo').textContent,
      red:(()=>{const c=document.getElementById('arC'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=0;i<d.length;i+=16)if(d[i]>150&&d[i+1]<110&&d[i+2]<110&&d[i+3]>100)n++;return n})()})""")
    print(tag,r,errs[:2]);await ctx.close();return r,errs
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
    w,e1=await run(b,28.438753857145443,-81.44515765966317,50,'weak')
    o,e2=await run(b,28.4700,-81.4300,10,'outside')
    k,e3=await run(b,28.4700,-81.4300,10,'outside, Germany','de-DE')
    await b.close()
    ok=w['red']==0 and w['hint'].startswith('GPS is weak') and o['hint']=='' and o['red']==0 and 'away' in o['to'] and o['dest'].endswith('2.2 mi') and k['dest'].endswith('3.6 km') and not e1 and not e2 and not e3
    print('PASS' if ok else 'FAIL');sys.exit(0 if ok else 1)
asyncio.run(main())
