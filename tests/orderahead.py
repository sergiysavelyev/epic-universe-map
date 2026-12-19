# Sergiy 2026-12-19: "as we approach lunch I need a reminder to preorder via mobile, only if applicable, ahead of time
# within the optimal timeframe". Only a chosen place that takes mobile orders, Order ahead on, no table booked; about
# 30 min (pack leadMin, estimate) before you get there; once more 10 min before unless you tapped Done.
import asyncio,datetime,json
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
def init(food):
    st="JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null,food:"+json.dumps(food)+"})"
    return (FITOFF+"localStorage.setItem('parkSetup:epic-universe:"+D+"',"+st+");localStorage.setItem('parkSetup:epic-universe',"+st+");"
      "localStorage.setItem('parkSetupSplit:epic-universe','1');localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:'"+D+"',askedOn:'2026-12-18'}));"
      "localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'"+D+"',park:'epic-universe'}]}));localStorage.setItem('parkVisitsSeeded','1');"
      "localStorage.setItem('epicMode','standby');")
SOON="(m=>{const d=__map.PLANINFO.det[__map.MCI];if(d)d.arr=m;return !!d})"
NOW="(()=>{const d=new Date();return d.getHours()*60+d.getMinutes()})()"
async def page(b,food):
    ctx=await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York',has_touch=True,is_mobile=True)
    pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat(D+'T11:00:00-05:00'))
    await pg.add_init_script(init(food));await pg.route('**/*',r);await pg.goto(URL);await pg.wait_for_timeout(7000)
    await pg.evaluate("HOME.toMap()");await pg.wait_for_timeout(1200);await pg.evaluate("__map.markDone(0)");await pg.wait_for_timeout(500)
    return ctx,pg,errs
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx,pg,errs=await page(b,{'place':'mead-hall','slot':'lunch','at':None,'ahead':True})
        now=await pg.evaluate(NOW)
        print('dbg',await pg.evaluate("JSON.stringify({mci:__map.MCI,food:__map.SETUP.food,det:__map.PLANINFO.det[__map.MCI],mo:!!__map.PACK.mobileOrder,done:__map.DONEID})"))
        await pg.evaluate(f"{SOON}({now+50})");check(not await pg.evaluate("__map.orderNudge(%d)"%now),'50 min before: not yet')
        await pg.evaluate(f"{SOON}({now+28})");check(await pg.evaluate("__map.orderNudge(%d)"%now),'28 min before you get there: the reminder shows')
        t=await pg.inner_text('#toast');print(t.replace('\n',' | '))
        check('Order lunch ahead' in t and 'Universal Orlando Resort app' in t and 'Prepare My Order' in t,'it says where and how to order')
        check(not await pg.evaluate("__map.orderNudge(%d)"%(now+1)),'not again right away')
        await pg.evaluate("document.getElementById('toast').classList.remove('show');0")  # the first one went away (60 s)
        await pg.evaluate(f"{SOON}({now+9})");check(await pg.evaluate("__map.orderNudge(%d)"%(now+6)),'not tapped Done: once more about 10 min before')
        await pg.evaluate("document.getElementById('toastU').click()");await pg.wait_for_timeout(200)
        check(not await pg.evaluate("__map.orderNudge(%d)"%(now+8)),'after that, never a third time')
        # the native "time to go" reminder list carries it too (fires in the background when Time to go is on)
        pl=await pg.evaluate(f"({SOON}({now+60}),__map.ALERTS.go=false,__map.alertPayload().reminders)")
        print(pl);check(any(x['id'].endswith(':order') and x['title'].startswith('Order ahead') for x in pl),'the phone reminder for ordering ahead is scheduled, also with Time to go off')
        await ctx.close()
        # build 181 bug: in the background without notifications it was counted as said, then never shown
        ctx,pg,e4=await page(b,{'place':'mead-hall','slot':'lunch','at':None,'ahead':True});errs+=e4;now=await pg.evaluate(NOW)
        await pg.evaluate(f"{SOON}({now+28})");await pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});0")
        check(not await pg.evaluate("__map.orderNudge(%d)"%now),'in the background with no way to notify: not counted as shown')
        await pg.evaluate("delete document.hidden;0")
        # the minute check shows it without waiting for the next live update
        await pg.clock.fast_forward(61000);await pg.wait_for_timeout(500)
        t=await pg.inner_text('#toast') if await pg.is_visible('#toast') else '';print('after a minute:',t[:40])
        check('Order lunch ahead' in t,'back on screen: the reminder shows within a minute')
        # GPS outside the park: no reminder (mobile orders only work on property)
        await ctx.close()
        ctx,pg,errs2=await page(b,{'place':'mead-hall','slot':'lunch','at':None,'ahead':True})
        now=await pg.evaluate(NOW);await pg.evaluate("__map.S.gps={x:2000,y:2000,acc:10};0")
        await pg.evaluate(f"{SOON}({now+25})");check(not await pg.evaluate("__map.orderNudge(%d)"%now),'outside the park: no reminder')
        errs+=errs2;await ctx.close()
        for food,why in (({'place':'oak-star','slot':'lunch','at':None,'ahead':True},'a place without mobile ordering'),({'place':'mead-hall','slot':'lunch','at':None,'ahead':False},'Order ahead turned off'),({'place':None,'slot':'lunch','at':None,'ahead':True},'no place chosen')):
            ctx,pg,e3=await page(b,food);now=await pg.evaluate(NOW);await pg.evaluate(f"{SOON}({now+25})")
            check(not await pg.evaluate("__map.orderNudge(%d)"%now),why+': no reminder');errs+=e3;await ctx.close()
        check(not errs,'no page errors '+str(errs))
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
