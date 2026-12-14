# Rain now comes from radar at the park, not just the hourly forecast. Sergiy, Dec 14 2:11 PM: the forecast said
# "Showers And Thunderstorms Likely" (73%) and the map showed a storm, but it wasn't raining at the park; NOAA radar had
# showers a few km away. Mocked NWS forecast + mocked radar images. Run from tests/ with the site served at :8765.
import asyncio,datetime,io,json,sys
from helpers import route,SEED
from playwright.async_api import async_playwright
from PIL import Image
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
D='2026-12-14'
T=lambda h:f"{D}T{h:02d}:00:00-05:00"
PER=[{"startTime":T(h),"endTime":T(h+1),"probabilityOfPrecipitation":{"value":73},"shortForecast":"Showers And Thunderstorms Likely"} for h in range(8,23)]
def png(cells):
    im=Image.new('RGBA',(41,41),(0,0,0,0))
    for (i,j),c in cells.items(): im.putpixel((i,j),c+(255,))
    b=io.BytesIO();im.save(b,'PNG');return b.getvalue()
GREEN=(13,175,18);ORANGE=(253,149,0)
RADARS={'nearby':png({(13,20):GREEN,(12,20):GREEN,(13,21):GREEN}),'here':png({(20,20):GREEN,(21,20):GREEN}),'heavy':png({(20,20):ORANGE,(20,21):ORANGE}),'clear':png({})}
ST={'radar':'nearby','hits':0}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u: return await rt.abort()
    if 'api.weather.gov/points' in u: return await rt.fulfill(status=200,content_type='application/geo+json',body=json.dumps({"properties":{"forecastHourly":"https://api.weather.gov/gridpoints/MLB/1,1/forecast/hourly"}}),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov/gridpoints' in u: return await rt.fulfill(status=200,content_type='application/geo+json',body=json.dumps({"properties":{"periods":PER}}),headers={'access-control-allow-origin':'*'})
    if 'opengeo.ncep.noaa.gov' in u:
        ST['hits']+=1
        if ST['radar']=='down': return await rt.fulfill(status=503,body='')
        return await rt.fulfill(status=200,content_type='image/png',body=RADARS[ST['radar']],headers={'access-control-allow-origin':'*'})
    return await route(rt)
INFO="(()=>{const W=__map.SKYW,b=document.getElementById('nightB'),fx=document.getElementById('rainfx');return {kind:W.kind,rain:W.rain,src:W.s&&W.s.src,here:W.s&&W.s.here,near:W.s&&W.s.near,badge:b.dataset.wx||'',on:fx.classList.contains('on'),toast:(document.getElementById('gpsmsg')||{}).textContent||''}})()"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,has_touch=True,is_mobile=True,timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(f'{D}T14:11:00-05:00'))
        await pg.add_init_script(SEED+f";localStorage.setItem('parkDay:epic-universe',JSON.stringify({{v:1,date:'{D}',askedOn:'{D}'}}));localStorage.setItem('parkVisits',JSON.stringify({{v:1,visits:[{{date:'{D}',park:'epic-universe'}}]}}));localStorage.setItem('parkVisitsSeeded','1')")
        await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map')
        for i in range(80):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        await pg.clock.run_for(3000);await pg.wait_for_timeout(1500)
        i=await pg.evaluate(INFO)
        check(ST['hits']>=1,'radar is read when the map opens')
        check('Thunderstorms likely' not in i['toast'],f'no storm notice from the forecast alone while radar shows it dry: {i["toast"]!r}')
        check(i['src']=='radar' and i['near']==2 and i['here']==0,f'radar: showers nearby, none at the park ({i})')
        check(i['kind']=='cloudy' and i['rain']==0 and not i['on'] and not i['badge'],'storm forecast but dry at the park: clouds only, no rain, no badge')
        await pg.screenshot(path='rainnow_dry.png')
        await pg.click('#nightB');await pg.wait_for_timeout(300);t=await pg.evaluate("document.getElementById('gpsmsg').textContent");await pg.click('#nightB')
        check('Showers nearby' in t,f'moon button notice says showers nearby: {t!r}')
        # radar every 5 minutes: rain reaches the park
        await pg.evaluate("(()=>{const m=document.getElementById('gpsmsg');window.__says=[];new MutationObserver(()=>__says.push(m.textContent)).observe(m,{childList:true,characterData:true,subtree:true})})()")
        ST['radar']='here';h0=ST['hits'];await pg.clock.run_for(5*60000+500);await pg.wait_for_timeout(800);await pg.clock.run_for(300);await pg.wait_for_timeout(300);await pg.clock.run_for(300);await pg.wait_for_timeout(300);i=await pg.evaluate(INFO)
        check(ST['hits']>h0,'radar refreshes every 5 minutes')
        check(i['kind']=='rain' and i['on'] and i['badge']=='rain','rain at the park on radar: rain falls')
        await pg.clock.run_for(300);await pg.wait_for_timeout(300);tt=' | '.join(await pg.evaluate("__says"))
        check('radar' in tt and 'estimate' in tt,f'notice names radar as the source: {tt!r}')
        ST['radar']='heavy';await pg.clock.run_for(5*60000+500);await pg.wait_for_timeout(800);i=await pg.evaluate(INFO)
        check(i['kind']=='storm' and i['badge']=='storm','heavy rain on radar + storms in the forecast: storm look')
        ST['radar']='clear';await pg.clock.run_for(5*60000+500);await pg.wait_for_timeout(800);i=await pg.evaluate(INFO)
        w=await pg.evaluate("__map.SKYW.wet")
        check(i['rain']==0 and not i['on'] and w>0.3,f'rain stops: no streaks, ground still wet for a while ({w:.2f})')
        # coming back to the app reads radar again
        h0=ST['hits'];await pg.clock.run_for(4*60000);await pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))");await pg.wait_for_timeout(800)
        check(ST['hits']>h0,'coming back to the app reads radar again when it is over 3 minutes old')
        # radar unreachable for 15+ minutes: the forecast decides again
        ST['radar']='down';await pg.clock.run_for(16*60000);await pg.wait_for_timeout(800);i=await pg.evaluate(INFO)
        check(i['src']=='forecast' and i['kind']=='storm','radar down: back to the forecast look')
        t=await pg.evaluate("__map.planText()");check('Radar: NOAA/NWS MRMS radar' in t,'My day credits the radar')
        check(not errs,f'no page errors {errs[:2]}')
        await ctx.close();await b.close()
asyncio.run(main())
print('ALL PASS' if ok else 'SOME FAILED');sys.exit(0 if ok else 1)
