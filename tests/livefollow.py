# Walking your route (Sergiy 2026-12-19): on the visit day, with Find me on and you in the park, the red line to your next
# stop starts where you are, the part you have walked is gone, finished legs are no longer drawn, and when you leave
# the line the route re-plans from where you are. Fixed clock (Sat Dec 19 2026, Orlando), mocked live feed, fake GPS.
import asyncio,json,datetime,math
from helpers import route,FITOFF
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html'
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
D='2026-12-19'
async def r(rt):
    u=rt.request.url
    if 'api.weather.gov' in u or 'themeparks.wiki' in u: return await rt.abort()
    return await route(rt)
INIT=(FITOFF+"localStorage.setItem('parkSetup:epic-universe:"+D+"',JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null}));"
      "localStorage.setItem('parkSetupSplit:epic-universe','1');localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'"+D+"',askedOn:'2026-12-18'}));"
      "localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'"+D+"',park:'epic-universe'}]}));localStorage.setItem('parkVisitsSeeded','1');"
      "localStorage.setItem('epicMode','standby');")
LEN="(p=>{let m=0;for(let i=1;i<p.length;i++)m+=Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]);return Math.round(m)})"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':412,'height':915},device_scale_factor=1,color_scheme='dark',timezone_id='America/New_York',
                                permissions=['geolocation'],geolocation={'latitude':28.4387,'longitude':-81.4451,'accuracy':6},has_touch=True,is_mobile=True)
        pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T11:00:00-05:00'))
        await pg.add_init_script(INIT);await pg.route('**/*',r);await pg.goto(URL)
        await pg.wait_for_timeout(7000);await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(1500)
        print('setup open:',await pg.is_visible('#setup'))
        # Security done: the next stop is a ride inside; stand on the walk to it
        await pg.evaluate("__map.markDone(0)");await pg.wait_for_timeout(600)
        k=await pg.evaluate("__map.STEPS.findIndex((s,k)=>k>0&&__map.DONEID[__map.STOPS[k].id]===undefined)")
        await pg.evaluate(f"__map.pick({k})");await pg.wait_for_timeout(400)
        full=await pg.evaluate(f"__map.LEGS[{k-1}].path");L=await pg.evaluate(LEN+f"(__map.LEGS[{k-1}].path)")
        # a point about 40% along the planned walk
        acc=0;target=L*0.4;pt=full[0]
        for i in range(1,len(full)):
            s=math.dist(full[i-1],full[i])
            if acc+s>=target: f=(target-acc)/s;pt=[full[i-1][0]+(full[i][0]-full[i-1][0])*f,full[i-1][1]+(full[i][1]-full[i-1][1])*f];break
            acc+=s
        ll=await pg.evaluate(f"__map.toLL({pt[0]},{pt[1]})");await ctx.set_geolocation(dict(ll,accuracy=6))
        await pg.click('#loc');await pg.wait_for_timeout(2000)
        lp=await pg.evaluate(f"__map.legPath({k-1})");ln=await pg.evaluate(LEN+f"(__map.legPath({k-1}))")
        g=await pg.evaluate("[__map.S.gps.x,__map.S.gps.y]");print('leg',L,'m; drawn',ln,'m; starts',lp[0],'you',g)
        check(math.dist(lp[0],g)<3,'the line starts where you are')
        check(abs(ln-(L-target))<L*0.2+15,'the part you walked is gone (about 60% left)')
        check(lp[-1]==full[-1] or math.dist(lp[-1],full[-1])<2,'it still ends at your stop')
        # walk on along the line: it gets shorter
        acc=0;t2=L*0.7
        for i in range(1,len(full)):
            s=math.dist(full[i-1],full[i])
            if acc+s>=t2: f=(t2-acc)/s;pt2=[full[i-1][0]+(full[i][0]-full[i-1][0])*f,full[i-1][1]+(full[i][1]-full[i-1][1])*f];break
            acc+=s
        await ctx.set_geolocation(dict(await pg.evaluate(f"__map.toLL({pt2[0]},{pt2[1]})"),accuracy=6));await pg.wait_for_timeout(2000)
        ln2=await pg.evaluate(LEN+f"(__map.legPath({k-1}))");print('after walking on:',ln2)
        check(ln2<ln-L*0.2,'walking on shortens the line')
        # step well off the line (60 m sideways): after a few seconds it re-routes from where you are
        q=[pt2[0]+60,pt2[1]+40]
        await ctx.set_geolocation(dict(await pg.evaluate(f"__map.toLL({q[0]},{q[1]})"),accuracy=6));await pg.wait_for_timeout(1000)
        await pg.clock.fast_forward(5000);await ctx.set_geolocation(dict(await pg.evaluate(f"__map.toLL({q[0]+1},{q[1]})"),accuracy=6));await pg.wait_for_timeout(2000)
        lp3=await pg.evaluate(f"__map.legPath({k-1})");g3=await pg.evaluate("[__map.S.gps.x,__map.S.gps.y]");print('re-routed from',lp3[0],'you',g3)
        check(math.dist(lp3[0],g3)<25 and math.dist(lp3[-1],full[-1])<20,'off the line: a new route from where you are to the same stop')
        # at the stop (within 25 m): no line at all, even if the paths would loop round to its door
        e=full[-1];await ctx.set_geolocation(dict(await pg.evaluate(f"__map.toLL({e[0]+12},{e[1]+8})"),accuracy=6));await pg.wait_for_timeout(1500)
        check(await pg.evaluate(f"__map.legPath({k-1}).length")==0,'at your stop the line is gone')
        msg=await pg.inner_text('#gpsmsg') if await pg.is_visible('#gpsmsg') else ''
        check(await pg.evaluate("!!__map.ARRV.key") and "You're at" in msg,'arriving shows rings, a tick and names the stop: '+msg)
        await pg.screenshot(path='arrived.png')
        # the leg into Security (done) is no longer drawn grey; another stop (not the next) shows its planned walk
        await pg.evaluate(f"__map.pick({k+1})");await pg.wait_for_timeout(500)
        check(await pg.evaluate(f"__map.legPath({k})===__map.LEGS[{k}].path"),'a later stop shows its planned walk, not one from you')
        await pg.screenshot(path='livefollow.png')
        check(not errs,'no page errors '+str(errs))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
