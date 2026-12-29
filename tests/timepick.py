# The time wheels (hour, minutes, AM/PM or a 24-hour clock) that replaced the phone's round clock (Sergiy 2026-12-29): they open
# from every time field, roll by finger, keep to the allowed hours, and only Done changes the time.
# Run from tests/ with the site served at :8765 (or BASE=...). Writes tp_*.png.
import asyncio,datetime,json,os
from helpers import route,FITOFF,rollt,pickt
from twoparks import NODRAW
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/');ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
AK='animal-kingdom';D='2026-12-30'
SETUP={"v":1,"rides":None,"stay":"partner","arrival":"drive","arriveAt":570,"pass":{"on":["multi"],"at":{}}}
async def page(b,vp,scheme,park=AK,html=AK+'.html',phone=None,locale='en-US',setup=SETUP,hops=None):
    ctx=await b.new_context(viewport={'width':vp[0],'height':vp[1]},device_scale_factor=2,color_scheme=scheme,has_touch=True,is_mobile=True,timezone_id='America/New_York',locale=locale)
    pg=await ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)));await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T07:20:00-05:00'))
    for s in (NODRAW,FITOFF): await pg.add_init_script(s)
    if phone is not None: await pg.add_init_script("window.__h24=%s;window.Capacitor={isNativePlatform:()=>false,Plugins:{ParkPhone:{clock:async()=>({h24:window.__h24})}}};"%json.dumps(phone))
    seed="if(!localStorage.getItem('parkSetup:%s')){localStorage.setItem('parkSetup:%s',%s);localStorage.setItem('parkDay:%s',JSON.stringify({date:'%s',askedOn:'%s'}));"%(park,park,json.dumps(json.dumps(setup)),park,D,D)
    if hops: seed+="localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:%s}));localStorage.setItem('parkVisitsSeeded','1');"%json.dumps([{'date':D,'park':p} for p in hops])
    await pg.add_init_script("if(location.protocol!=='about:'){"+seed+"}}")
    await pg.route('**/*',route);await pg.goto(BASE+html+'#map');await pg.wait_for_function('window.__map');await pg.wait_for_timeout(1500);return pg
async def go(pg,p): await pg.evaluate("__map.setupOpen||__map.openSetup()");await pg.wait_for_timeout(300);await pg.click(f'#setupBody [data-go="{p}"]');await pg.wait_for_timeout(300)
SHOWN="[...document.querySelectorAll('#tPick .dr')].map(d=>{const c=d.getBoundingClientRect(),y=c.top+c.height/2,s=[...d.querySelectorAll('span')].find(q=>{const r=q.getBoundingClientRect();return r.top<=y&&r.bottom>=y});return s.textContent+(s.classList.contains('on')?'':'?')}).join(' ')"
async def drag(pg,w,rows):   # a finger on a wheel, moved so many rows (up = later)
    r=await pg.evaluate("k=>{const r=document.querySelector(`#tPick [data-w=\"${k}\"]`).getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]}",w)
    c=await pg.context.new_cdp_session(pg);y=r[1];await c.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':r[0],'y':y}]})
    n=12;d=-(rows*46+(15 if rows>0 else -15))/n
    for i in range(n): y+=d;await c.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':r[0],'y':y}]});await pg.wait_for_timeout(16)
    await pg.wait_for_timeout(250);await c.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});await pg.wait_for_timeout(900)
async def arrive(b,vp,scheme):
    w=f'{vp[0]}_{scheme}';pg=await page(b,vp,scheme);ev=pg.evaluate;T=lambda: ev("[document.getElementById('sArr').value,document.getElementById('sArr').textContent].join()")
    await go(pg,'arrive');check(await ev("!document.querySelector('input[type=time]')") and await T()=='09:30,9:30 AM',f'{w}: the arrival time is a field of our own ({await T()})')
    g=await ev("(()=>{const a=document.querySelector('[data-arr-at]').parentElement.getBoundingClientRect(),b=document.getElementById('sArr').getBoundingClientRect();return [b.top-a.bottom,b.height]})()");check(g[0]>=8 and g[1]>=44,f'{w}: it stands clear of the buttons above {g}')
    await pg.locator('#sArr').scroll_into_view_if_needed();await pg.screenshot(path=f'tp_field_{w}.png')
    await pg.click('#sArr');await pg.wait_for_timeout(500);check(await ev(SHOWN)=='9 30 AM',f'{w}: the wheels open at the time ({await ev(SHOWN)})');await pg.screenshot(path=f'tp_wheels_{w}.png')
    fit=await ev("(()=>{const r=document.querySelector('#tPick .dp').getBoundingClientRect(),g=document.querySelector('#tPick .tgo').getBoundingClientRect();return r.top>=0&&g.bottom<=innerHeight&&g.height>=44})()");check(fit,f'{w}: the sheet and Done fit the screen')
    if vp[0]>vp[1]: return
    await drag(pg,'h',1);await drag(pg,'m',-3);check(await ev(SHOWN)=='10 15 AM',f'{w}: a finger rolls the hour and the minutes ({await ev(SHOWN)})')
    await drag(pg,'p',1);s=await ev(SHOWN);check(s=='10 15 AM',f'{w}: 10:15 PM is after closing, so it rolls back ({s})')
    check(await T()=='09:30,9:30 AM',f'{w}: nothing changes before Done')
    await pg.mouse.click(vp[0]/2,60);await pg.wait_for_timeout(500);check(await ev("document.getElementById('tPick').hidden&&!document.getElementById('setup').hidden") and await T()=='09:30,9:30 AM',f'{w}: a tap outside closes only the wheels and keeps the old time')
    await pg.click('#sArr');await pg.wait_for_timeout(400);await drag(pg,'h',6);s=await ev(SHOWN);check(s=='3 30 PM',f'{w}: rolling 9 AM on to 3 gives 3 PM ({s})')
    await pg.click('#tPick .tgo');await pg.wait_for_timeout(500);check(await T()=='15:30,3:30 PM' and await ev("document.activeElement.id")=='sArr',f'{w}: Done sets it ({await T()})')
    await pg.wait_for_timeout(900);check(await ev(f"JSON.parse(localStorage.getItem('parkSetup:{AK}:{D}')||localStorage.getItem('parkSetup:{AK}')).arriveAt")==930,f'{w}: and the plan is saved with it')
    await pg.click('#sArr');await pg.wait_for_timeout(400);await pg.keyboard.press('ArrowUp');await pg.keyboard.press('Tab');await pg.keyboard.press('ArrowDown');await pg.wait_for_timeout(300);s=await ev(SHOWN);check(s=='4 25 PM',f'{w}: arrow keys roll too ({s})')
    a=await ev("[...document.querySelectorAll('#tPick .dr')].map(d=>d.getAttribute('aria-label')+' '+d.getAttribute('aria-valuetext')).join()");check(a=='Hour 4,Minutes 25,AM or PM PM',f'{w}: and are read out ({a})')
    await pg.keyboard.press('Escape');await pg.wait_for_timeout(400);check(await ev("!document.getElementById('setup').hidden&&document.getElementById('setup').dataset.page")=='arrive' and await T()=='15:30,3:30 PM',f'{w}: Escape closes only the wheels')
    await pg.click('#sArr');await pg.wait_for_timeout(400);await ev("__map.closeTop()");await pg.wait_for_timeout(400);check(await ev("document.getElementById('tPick').hidden&&!document.getElementById('setup').hidden"),f'{w}: so does Back')
    # a return time of a pass: not set yet, the ride's name over the wheels
    await pg.click('#setupBack');await pg.wait_for_timeout(300);await pg.click('#setupBody [data-go="lines"]');await pg.wait_for_timeout(300);f=await ev("document.querySelector('[data-pt]').id")
    check(await ev(f"document.getElementById('{f}').textContent")=='Set',f'{w}: a return time not booked yet reads Set');await pg.click('#'+f);await pg.wait_for_timeout(400);t=await ev("document.querySelector('#tPick .tt').textContent");check(len(t)>2,f'{w}: the wheels say which ride ({t})');await pg.screenshot(path=f'tp_pass_{w}.png')
    await rollt(pg,'11:20');await pg.wait_for_timeout(400);await pg.click('#tPick .tgo');await pg.wait_for_timeout(500);check(await ev(f"document.getElementById('{f}').textContent")=='11:20 AM',f'{w}: and Done books it');await pg.screenshot(path=f'tp_passes_{w}.png')
    check(not pg.errs,pg.errs[:2] or f'{w}: no script errors');await pg.context.close()
async def clock24(b):
    pg=await page(b,(412,915),'dark',phone=True);ev=pg.evaluate;await go(pg,'arrive');check(await ev("document.getElementById('sArr').textContent")=='09:30','US English phone on a 24-hour clock: the field reads 09:30')
    await pg.locator('#sArr').scroll_into_view_if_needed();await pg.click('#sArr');await pg.wait_for_timeout(500);check(await ev(SHOWN)=='09 30',f'and there is no AM/PM wheel ({await ev(SHOWN)})');await pg.screenshot(path='tp_wheels_24h.png')
    await drag(pg,'h',4);check(await ev(SHOWN)=='13 30',f'hours go on past 12 ({await ev(SHOWN)})');await pg.click('#tPick .tgo');await pg.wait_for_timeout(500);check(await ev("document.getElementById('sArr').textContent")=='13:30','Done sets 13:30');await pg.screenshot(path='tp_field_24h.png')
    await ev("window.__h24=false;document.dispatchEvent(new Event('visibilitychange'))");await pg.wait_for_timeout(200);check(await ev("document.getElementById('sArr').textContent")=='1:30 PM','the phone switched to AM/PM: the field follows')
    check(not pg.errs,pg.errs[:2] or 'no script errors');await pg.context.close()
    pg=await page(b,(390,844),'light',locale='en-GB');await go(pg,'arrive');check(await pg.evaluate("document.getElementById('sArr').textContent")=='09:30','a British phone gets 24 hours from its language');await pg.context.close()
async def hop(b):
    pg=await page(b,(412,915),'dark',hops=[AK,'epcot']);ev=pg.evaluate;await go(pg,'hop');v=await ev("document.getElementById('hopT0').textContent");check(v[-1]=='M',f'park hop: the leave time is a field ({v})');r=await ev("(()=>{const c=getComputedStyle(document.getElementById('hopT0'));return [c.borderRadius,c.fontSize].join()})()");check(r=='12px,16px',f'park hop: it looks like the other time fields ({r})');await pg.locator('#hopT0').scroll_into_view_if_needed();await pg.screenshot(path='tp_hop.png')
    await pickt(pg,'#hopT0','15:20');await pg.wait_for_timeout(300);check(await ev("document.getElementById('hopT0').textContent")=='3:20 PM' and await ev("__map.hopOut().leave")==920,'park hop: Done sets when to leave')
    check(not pg.errs,pg.errs[:2] or 'no script errors');await pg.context.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        await arrive(b,(412,915),'dark');await arrive(b,(375,667),'light');await arrive(b,(915,412),'dark');await clock24(b);await hop(b)
        await b.close();print('ALL OK' if ok else 'SOME FAILED')
if __name__=='__main__': asyncio.run(main())
