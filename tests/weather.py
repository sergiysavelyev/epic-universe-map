# Smarter standby: storm risk for outdoor rides, down rides re-slotted, park forecasts, status notices.
# Fixed clock (Sat Dec 19 2026, 11:00 AM in Orlando) and mocked live + weather feeds.
import asyncio,json,datetime
from helpers import route,SEED,visit
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html#map'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
T=lambda h,m=0:f"2026-12-19T{h:02d}:{m:02d}:00-05:00"
def live(stardust):
    rides={"Stardust Racers":stardust,"Constellation Carousel":"OPERATING","Dragon Racer's Rally":"OPERATING","Hiccup's Wing Gliders":"OPERATING","Fyre Drill":"OPERATING",
      "Harry Potter and the Battle at the Ministry™":"OPERATING","Mario Kart™: Bowser's Challenge":"OPERATING","Mine-Cart Madness™":"OPERATING","Yoshi's Adventure™":"OPERATING",
      "Monsters Unchained: The Frankenstein Experiment":"OPERATING","Curse of the Werewolf":"OPERATING"}
    out=[]
    for n,stt in rides.items():
        x={"name":n,"entityType":"ATTRACTION","status":stt}
        if stt=="OPERATING":x["queue"]={"STANDBY":{"waitTime":30}}
        if n.startswith("Mine-Cart"):x["forecast"]=[{"time":T(h),"waitTime":w,"percentage":50} for h,w in [(10,20),(12,60),(14,80),(16,50),(18,30),(20,20)]]
        out.append(x)
    return {"liveData":out}
STATE={'stardust':'DOWN'}
HOURLY={"properties":{"periods":[{"startTime":T(h),"endTime":T(h+1),"probabilityOfPrecipitation":{"value":80 if h in(13,14) else 5},"shortForecast":"Showers And Thunderstorms Likely" if h in(13,14) else "Mostly Sunny"} for h in range(9,23)]}}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u: return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(live(STATE['stardust'])),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov/points' in u: return await rt.fulfill(status=200,content_type='application/geo+json',body=json.dumps({"properties":{"forecastHourly":"https://api.weather.gov/gridpoints/MLB/1,1/forecast/hourly"}}),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov/gridpoints' in u: return await rt.fulfill(status=200,content_type='application/geo+json',body=json.dumps(HOURLY),headers={'access-control-allow-origin':'*'})
    return await route(rt)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=2,color_scheme='dark',timezone_id='America/New_York')
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(T(11)))
        await pg.add_init_script(SEED);await pg.add_init_script(visit('2026-12-19'));await pg.add_init_script("localStorage.setItem('epicMode','standby')")
        await pg.route('**/*',r);await pg.goto(URL)
        for i in range(80):
            await pg.wait_for_timeout(400)
            if not await pg.is_visible('#loadmsg'): break
        await pg.wait_for_timeout(4000)
        plan=await pg.evaluate("__map.planText()");print('PLAN:',plan)
        check('thunderstorms possible 1:00 PM to 3:00 PM' in plan,'weather summary from the forecast')
        check('Stardust Racers is down' in plan and 'likely back' in plan,'down ride is planned for after it is likely back')
        steps=await pg.evaluate("__map.STEPS.map((s,k)=>({id:__map.STOPS[k].id,time:s.time,meta:s.meta}))")
        for s in steps: print(' ',s['time'],s['id'],'|',s['meta'][:110])
        # Mine-Cart is the only ride with a forecast in the feed (posted 30 now, forecast 20 to 80 through the day): its
        # planned wait follows the forecast at that time (My day no longer says so in words, simplify pass 2026-12-15)
        import re
        fc=await pg.evaluate("Object.keys(__map.PLANINFO.st).filter(ci=>__map.PLANINFO.st[ci].fc).length");check(fc==1 and await pg.evaluate("__map.PLANINFO.fc"),f'uses the park forecast when the feed has one ({fc} ride)')
        def mins(t):
            h,m=t.split(' ')[0].split(':');h=int(h)%12+(12 if t.endswith('PM') else 0);return h*60+int(m)
        mc=[s for s in steps if s['id']=='mine'][0];w=int(re.search(r'wait ~(\d+) min',mc['meta']).group(1));t=mins(mc['time'])/60
        P=[(10,20),(12,60),(14,80),(16,50),(18,30),(20,20)];want=P[-1][1] if t>=20 else next(a[1]+(b[1]-a[1])*(t-a[0])/(b[0]-a[0]) for a,b in zip(P,P[1:]) if a[0]<=t<=b[0])
        check(abs(w-want)<=5,f"Mine-Cart's planned wait at {mc['time']} is the forecast's ({w} min, forecast {want:.0f}, posted 30)")
        outdoor={'stardust','carousel','drr','wing','fyre','mine','yoshi','werewolf'}
        storm=[s['id'] for s in steps[1:] if ':' in s['time'] and 780<=mins(s['time'])<900]
        print('in the storm window:',storm)
        check(sum(1 for x in storm if x in outdoor)<=1,'at most one outdoor ride planned in the storm window')
        sd=[s for s in steps if s['id']=='stardust'][0]
        check(mins(sd['time'])>=690 and 'Down now' in sd['meta'],'Stardust card says it is down and when it is planned')
        live_line=await pg.evaluate("__map.planText()")
        check('National Weather Service' not in live_line,'the plan has no weather credit (it is in About)')
        STATE['stardust']='OPERATING';await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(1500)
        msg=await pg.inner_text('#gpsmsg');print('notice:',msg)
        check('Stardust Racers is back up' in msg,'tells you when a ride comes back')
        STATE['stardust']='DOWN';await pg.evaluate("__map.pullLive()");await pg.wait_for_timeout(1500)
        msg=await pg.inner_text('#gpsmsg');check('Stardust Racers just went down' in msg,f'tells you when a ride goes down: {msg}')
        await pg.click('#now');await pg.wait_for_timeout(400);await pg.screenshot(path='weather_plan.png')
        check(errs==[],f'no page errors {errs[:3]}')
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
