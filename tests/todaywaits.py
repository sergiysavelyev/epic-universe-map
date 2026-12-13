# Today's live waits show on the map, card and bar even when the open visit is another day (labelled as today's;
# that day is still planned with typical waits). On the visit day itself they show as before.
import asyncio,json,datetime,sys
from helpers import route,SEED
from playwright.async_api import async_playwright
NAMES={"Yoshi's Adventure™":40,"Constellation Carousel":15,"Monsters Unchained: The Frankenstein Experiment":15,"Fyre Drill":5,"Mario Kart™: Bowser's Challenge":65,"Stardust Racers":70,"Mine-Cart Madness™":50,"Hiccup's Wing Gliders":45,"Dragon Racer's Rally":30,"Harry Potter and the Battle at the Ministry™":90,"Curse of the Werewolf":25}
def feed():
    out=[]
    for n,w in NAMES.items():
        out.append({"id":"x","name":n,"entityType":"ATTRACTION","parkId":"p","externalId":"e","queue":{"STANDBY":{"waitTime":w},"PAID_STANDBY":{"waitTime":None},"RETURN_TIME":{"state":"TEMP_FULL","returnStart":None,"returnEnd":None}},"status":"OPERATING","lastUpdated":"2026-12-13T20:47:18.565Z"})
    return {"id":"12dbb85b","name":"Epic Universe","entityType":"PARK","timezone":"America/New_York","liveData":out}
async def r(rt):
    u=rt.request.url
    if 'themeparks.wiki' in u and '/live' in u: return await rt.fulfill(status=200,content_type='application/json',body=json.dumps(feed()),headers={'access-control-allow-origin':'*'})
    if 'api.weather.gov' in u or 'themeparks.wiki' in u: return await rt.abort()
    return await route(rt)
ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+msg); ok=ok and c
async def run(b,day):
    pg=await (await b.new_context(viewport={'width':412,'height':915},timezone_id='America/New_York')).new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.clock.install(time=datetime.datetime.fromisoformat("2026-12-13T15:50:00-05:00"))
    await pg.add_init_script(SEED);await pg.add_init_script(f"localStorage.setItem('parkDay:epic-universe',JSON.stringify({{v:1,date:'{day}',askedOn:'{day}'}}))")
    await pg.route('**/*',r);await pg.goto('http://localhost:8765/index.html#map')
    for i in range(80):
        await pg.wait_for_timeout(400)
        if not await pg.is_visible('#loadmsg'): break
    await pg.wait_for_timeout(2500)
    await pg.evaluate('__map.pick(1)');await pg.wait_for_timeout(300)
    out={'list':await pg.inner_text('#list'),'bar':await pg.inner_text('#now'),'card':await pg.inner_text('#infoBody'),'plan':await pg.evaluate('__map.planText()'),
      'times':await pg.evaluate("__map.STEPS.map(s=>s.time).join(',')"),'errs':errs}
    await pg.context.close();return out
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        fut=await run(b,'2026-12-19');tod=await run(b,'2026-12-13')
        check('30m' in fut['list'] and '90m' in fut['list'],'another day: the day list shows today\'s waits')
        check('30m wait now' in fut['bar'],'another day: the bar says the wait is now')
        check('Right now (today): 30 min posted wait' in fut['card'] and 'plan uses typical waits' in fut['card'],'another day: the card labels it today\'s and says the plan uses typical waits')
        check("today's live waits" in fut['plan'],'another day: My day says the same')
        check('30m wait' in tod['bar'] and 'now' not in tod['bar'].split('wait')[1][:4] and 'Now: 30 min posted wait' in tod['card'],'visit day: waits as before')
        check(not fut['errs'] and not tod['errs'],'no page errors')
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
