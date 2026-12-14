# Weather on the map: the hourly forecast for the light's moment gives an overcast, wet, rainy or stormy look.
# Today uses the hour now; another day uses the selected stop's hour. A drop or bolt marks the moon button, and the
# rain freezes when the map rests. Run from tests/ with the site served at :8765. Writes rain_*.png.
import asyncio,datetime,json,re,sys
from helpers import route,SEED
from playwright.async_api import async_playwright
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
D='2026-12-19'
T=lambda d,h:f"{d}T{h:02d}:00:00-05:00"
def wx(h):
    if h in (13,14): return ("Rain Showers Likely",75)
    if h in (15,16): return ("Showers And Thunderstorms Likely",80)
    if h==17: return ("Chance Rain Showers",40)
    if h in (18,19): return ("Rain Showers",85)
    return ("Mostly Sunny",5)
PER=[{"startTime":T(d,h),"endTime":T(d,h+1) if h<23 else T(d,23).replace('23:00','23:59'),"probabilityOfPrecipitation":{"value":wx(h)[1]},"shortForecast":wx(h)[0]} for d in (D,'2026-12-20') for h in range(0,24)]
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u: return await rt.abort()
    if 'api.weather.gov/points' in u: return await rt.fulfill(status=200,content_type='application/geo+json',body=json.dumps({"properties":{"forecastHourly":"https://api.weather.gov/gridpoints/MLB/1,1/forecast/hourly"}}),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov/gridpoints' in u: return await rt.fulfill(status=200,content_type='application/geo+json',body=json.dumps({"properties":{"periods":PER}}),headers={'access-control-allow-origin':'*'})
    return await route(rt)
INFO="(()=>{const W=__map.SKYW,b=document.getElementById('nightB'),fx=document.getElementById('rainfx');return {kind:W.kind,rain:W.rain,storm:W.storm,wet:W.wet,cloud:W.cloud,badge:b.dataset.wx||'',on:fx.classList.contains('on'),go:fx.classList.contains('go'),stormc:fx.classList.contains('storm'),sky:(c=>[c.r,c.g,c.b])(__map.scene.background),toast:(document.getElementById('gpsmsg')||{}).textContent||''}})()"
async def open_at(b,day,hm,reduced=False):
    ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,has_touch=True,is_mobile=True,timezone_id='America/New_York',reduced_motion='reduce' if reduced else 'no-preference')
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat(f'{day}T{hm}:00-05:00'))
    await pg.add_init_script(SEED+f";localStorage.setItem('parkDay:epic-universe',JSON.stringify({{v:1,date:'{D}',askedOn:'{D}'}}));localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{D}',park:'epic-universe'}}]}}));localStorage.setItem('parkVisitsSeeded','1')")
    await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map')
    for i in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    await pg.clock.run_for(2500);await pg.wait_for_timeout(1200)
    return ctx,pg,errs
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        res={}
        for hm,kind in (('11:00','clear'),('13:30','rain'),('15:30','storm'),('18:30','rain')):
            ctx,pg,errs=await open_at(b,D,hm)
            await pg.evaluate("(()=>{const c=__map.cam;c.x=470;c.y=300;c.s=2.2;__map.req()})()");await pg.wait_for_timeout(1500)
            i=await pg.evaluate(INFO);res[hm]=i
            check(i['kind']==kind,f'today {hm}: {kind} look ({i["kind"]})')
            check(not errs,f'{hm}: no page errors {errs[:2]}')
            await pg.screenshot(path=f'rain_{hm[:2]}.png')
            if kind=='clear': check(not i['on'] and not i['badge'] and i['wet']==0,'clear hour: no rain, no badge, dry ground')
            if kind in('rain','storm'):
                check(i['on'] and i['badge']==kind and i['wet']==1,f'{hm}: rain layer on, {kind} badge, wet ground')
                check(i['go'],'rain falls while the map animates')
                check('estimate' in i['toast'] and ('Rain' in i['toast'] or 'Thunder' in i['toast']),f'notice says it is a forecast estimate: {i["toast"]!r}')
            if kind=='storm': check(i['stormc'],'storm: flashes enabled')
            if hm=='15:30':
                await pg.clock.run_for(50000);await pg.wait_for_timeout(600);j=await pg.evaluate(INFO)
                check(not j['go'] and j['on'],'map at rest: rain freezes (animation paused)')
            await ctx.close()
        s0,s1,s2=res['11:00']['sky'],res['13:30']['sky'],res['15:30']['sky']
        check(abs(s1[0]-s1[2])<abs(s0[0]-s0[2]) or sum(s1)<sum(s0),f'rain sky is greyer than the clear sky {s0} {s1}')
        check(sum(s2)<sum(s1),'storm sky is darker than rain')
        # reduced motion: the light changes, no moving rain
        ctx,pg,errs=await open_at(b,D,'13:30',reduced=True);i=await pg.evaluate(INFO)
        vis=await pg.evaluate("getComputedStyle(document.querySelector('#rainfx i')).display")
        check(i['kind']=='rain' and not i['go'] and vis=='none','reduced motion: rain look without falling streaks');await ctx.close()
        # another day: the selected stop's hour decides
        ctx,pg,errs=await open_at(b,'2026-12-18','10:00')
        await pg.clock.run_for(1000)
        steps=await pg.evaluate("__map.STEPS.map(s=>s.time)")
        def mins(t):
            h,m=t.split(' ')[0].split(':');h=int(h)%12+(12 if 'PM' in t else 0);return h*60+int(m)
        k=next((n for n,t in enumerate(steps) if t and 13*60+5<=mins(t)<14*60+55),None)
        k2=next((n for n,t in enumerate(steps) if t and 9*60<=mins(t)<12*60),None)
        print('  stops',steps[:3],'...',k,k2)
        if k is not None and k2 is not None:
            await pg.evaluate(f"__map.pick({k2})");await pg.wait_for_timeout(500);a=await pg.evaluate(INFO)
            await pg.evaluate(f"__map.pick({k})");await pg.wait_for_timeout(500);z=await pg.evaluate(INFO)
            check(a['kind']=='clear' and z['kind']=='rain',f'tomorrow: a morning stop is dry, an afternoon stop shows the forecast rain ({a["kind"]}, {z["kind"]})')
        else: check(False,'found a morning and an afternoon stop')
        t=await pg.evaluate("__map.planText()");check(re.search(r'Sunrise 7:1[0-4] AM',t) and re.search(r'Sunset 5:3[1-5] PM',t),'My day shows sunrise and sunset for the visit day')
        await ctx.close()
        # beyond the forecast: no look at all
        ctx,pg,errs=await open_at(b,D,'13:30')
        await pg.evaluate("__map.WX.all=[];__map.req()");await pg.wait_for_timeout(200)
        await ctx.close()
        await b.close()
if __name__=='__main__':
    asyncio.run(main())
    print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
