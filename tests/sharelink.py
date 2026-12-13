"""Shared day links: My day > Share this day sends a link with the whole plan inside it; the link page (day.html)
shows the day without the app and hands it to Parkloop on Android; the app opens it (parkloop://day?p=...) as a
visit after a confirm page. Sender's access needs, rider height and done stops stay out of the link.
Run with the site served on :8765 (python3 -m http.server 8765 from the repo root)."""
import asyncio, json, sys
from urllib.parse import unquote
from helpers import route2
from playwright.async_api import async_playwright

ANDROID_UA = 'Mozilla/5.0 (Linux; Android 15; SM-S938B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36'
GL = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']

def fake(launch):
    return ("window.__urlL=[];window.Capacitor={isNativePlatform:()=>false,Plugins:{App:{addListener:(e,f)=>{if(e==='appUrlOpen')window.__urlL.push(f)},"
            "getLaunchUrl:()=>Promise.resolve(%s),exitApp:()=>{}}}};" % (json.dumps({'url': launch}) if launch else 'undefined'))

async def loaded(pg):
    for _ in range(80):
        await pg.wait_for_timeout(500)
        if await pg.evaluate("!!window.__map") and not await pg.is_visible('#loadmsg'): break

async def main():
    ok = True
    def check(c, m):
        nonlocal ok
        print(('PASS ' if c else 'FAIL ') + m); ok = ok and bool(c)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=GL)
        # ---------- sender ----------
        ctx = await b.new_context(viewport={'width': 412, 'height': 915}, has_touch=True, is_mobile=True, color_scheme='dark')
        pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.route('**/*', route2)
        day = await pg.evaluate("(()=>{const d=new Date(Date.now()+6*864e5);return d.toISOString().slice(0,10)})()")
        setup = {'v': 1, 'rides': ['stardust', 'mario', 'monsters', 'lunch', 'cirque'], 'arrival': 'walk', 'riderIn': 40, 'needs': ['quiet'],
                 'food': {'place': 'pizza-moon', 'slot': 'early', 'at': None, 'ahead': True}, 'arriveAt': 540, 'extra': {},
                 'adds': [{'id': 'again:mario:2', 'again': 'mario'}, {'id': 'place:starbucks@376,538', 'name': 'Starbucks', 'kind': 'Coffee', 'xy': [376, 538], 'min': 15, 'dining': 'starbucks', 'after': 'stardust'}], 'keep': []}
        await pg.add_init_script("(()=>{const d=%s,s=%s;localStorage.setItem('parkSetup:epic-universe',JSON.stringify(s));localStorage.setItem('parkDay:epic-universe',JSON.stringify({v:1,date:d}));"
                          "localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:d,park:'epic-universe'}]}));localStorage.setItem('parkVisitsSeeded','1');localStorage.setItem('epicMode','standby');"
                          "localStorage.setItem('parkDone:epic-universe:'+d,JSON.stringify({stardust:600}))})()" % (json.dumps(day), json.dumps(setup)))
        await pg.goto('http://localhost:8765/index.html#map'); await loaded(pg)
        text = await pg.evaluate("__map.dayShareText()")
        print(text)
        link = [l for l in text.split('\n') if '#p=' in l]
        check(len(link) == 1 and link[0].startswith('https://sergiysavelyev.github.io/epic-universe-map/day.html#p=1'), 'share text has one link to the day page')
        link = link[0] if link else ''
        check(len(link) < 1200, f'link is short enough for any chat app ({len(link)} characters)')
        check('Open this day in Parkloop:' in text and 'Times are estimates' in text, 'the readable list stays in the message')
        plan = await pg.evaluate("l=>PARKSHARE.readToken(PARKSHARE.tokenFrom(l))", link)
        check(plan and plan['date'] == day and plan['park'] == 'epic-universe' and plan['mode'] == 'standby', 'link holds the park, date and line type')
        check(plan and plan['setup']['rides'] == setup['rides'] and plan['setup']['arrival'] == 'walk' and plan['setup']['arriveAt'] == 540, 'link holds the picks and arrival')
        check(plan and [a['id'] for a in plan['setup']['adds']] == ['again:mario:2', 'place:starbucks@376,538'] and plan['setup']['adds'][1].get('after') == 'stardust', 'link holds own stops, ride-again and where they go')
        check(plan and plan['setup']['food']['place'] == 'pizza-moon' and plan['setup']['food']['slot'] == 'early', 'link holds the meal')
        raw = json.dumps(plan)
        check('needs' not in plan['setup'] and 'riderIn' not in plan['setup'] and 'quiet' not in raw, 'access needs and rider height stay off the link')
        check(not any(w in raw.lower() for w in ('wait', 'posted')), 'no posted waits in the link')
        sd = next((s for s in plan['stops'] if s['ref'] == 'stardust'), None)
        check(sd and sd['t'] == 600, 'done stop shows its real time, but no done flag is sent')
        check(len(plan['stops']) >= 8 and plan['stops'][0]['ref'] == 'start', 'the order of the day is in the link')
        await ctx.close()

        # ---------- the link page without the app ----------
        for ua, name in ((ANDROID_UA, 'Android'), (None, 'desktop')):
            c2 = await b.new_context(viewport={'width': 412, 'height': 915}, user_agent=ua, color_scheme='dark') if ua else await b.new_context(viewport={'width': 1200, 'height': 900})
            q = await c2.new_page(); perr = []; q.on('pageerror', lambda e: perr.append(str(e)))
            reqs = []; q.on('request', lambda r: reqs.append(r.url))
            await q.goto(link.replace('https://sergiysavelyev.github.io/epic-universe-map/', 'http://localhost:8765/')); await q.wait_for_timeout(300)
            body = await q.inner_text('body')
            check('Epic Universe' in body and 'Stardust Racers' in body and 'Starbucks' in body and 'Early lunch at Pizza Moon' in body and 'Mario Kart' in body, f'{name}: page lists the day')
            check('not affiliated' in body, f'{name}: page shows the not-affiliated note')
            check(not [u for u in reqs if not u.startswith('http://localhost:8765/')], f'{name}: page loads nothing from anywhere else')
            check(not perr, f'{name}: no page errors {perr}')
            if ua:
                href = await q.get_attribute('#open', 'href')
                check(await q.is_visible('#open') and href.startswith('intent://day?p=1') and 'scheme=parkloop;package=io.github.sergiysavelyev.parkdaymap;' in href, 'Android: Open in Parkloop hands the plan to the app')
                fb = unquote(href.split('S.browser_fallback_url=')[1].split(';end')[0])
                check(fb.endswith('&noapp=1') and '#p=1' in fb, 'Android: without the app it falls back to this page')
                check(await q.is_visible('#get'), 'Android: offers the test app')
                await q.goto(fb.replace('https://sergiysavelyev.github.io/epic-universe-map/', 'http://localhost:8765/')); await q.reload(); await q.wait_for_timeout(200)
                check(await q.is_visible('#noapp'), 'fallback says Parkloop is not installed')
                await q.screenshot(path='/tmp/share-page-android.png')
            else:
                check(not await q.is_visible('#open') and await q.is_visible('#other'), 'desktop: explains to open it on an Android phone')
            await c2.close()
        c3 = await b.new_context(); q = await c3.new_page(); await q.goto('http://localhost:8765/day.html#p=1broken'); await q.wait_for_timeout(200)
        check('Link incomplete' in await q.inner_text('body'), 'broken link page explains itself'); await c3.close()

        # ---------- receiver with the app, own plan already set up ----------
        token = link.split('#p=')[1]
        ctx = await b.new_context(viewport={'width': 412, 'height': 915}, has_touch=True, is_mobile=True, color_scheme='dark')
        pg = await ctx.new_page(); errs2 = []; pg.on('pageerror', lambda e: errs2.append(str(e)))
        await pg.route('**/*', route2)
        await pg.add_init_script("if(!localStorage.getItem('seeded')){localStorage.setItem('seeded','1');localStorage.setItem('parkSetup:epic-universe',JSON.stringify({v:1,rides:['carousel','yoshi'],arrival:'drive',riderIn:null,needs:['quiet']}));"
                                 "localStorage.setItem('parkVisitsSeeded','1');localStorage.setItem('epicMode','express')}")
        await pg.add_init_script(fake('parkloop://day?p=' + token))
        await pg.goto('http://localhost:8765/index.html'); await loaded(pg); await pg.wait_for_timeout(600)
        check(await pg.is_visible('#hPage') and 'Shared day' in await pg.inner_text('#hPage'), 'opening the link shows the shared day page')
        pt = await pg.inner_text('#hPage')
        check('Replace my plan' in pt and 'replaces your current' in pt, 'it asks before replacing your own plan')
        check('Smart standby' in pt and 'Walk' in pt, 'it shows arrival and line type')
        check('left out' in pt, 'a ride that clashes with your own access needs is flagged')
        await pg.screenshot(path='/tmp/share-confirm.png')
        await pg.click('#hPage .cta'); await pg.wait_for_timeout(900)
        st = await pg.evaluate("(()=>{const m=__map;return {home:document.getElementById('home').hidden,date:m.VDAY.date,s:m.SETUP,vis:HOME.visits.visits.map(v=>v.id),mode:localStorage.getItem('epicMode'),msg:document.getElementById('gpsmsg').textContent}})()")
        check(st['home'] and st['date'] == day, 'the map opens on the shared date')
        check(f'{day}/epic-universe' in st['vis'], 'the day is added to the calendar')
        check(st['s']['arrival'] == 'walk' and st['s']['arriveAt'] == 540 and st['s']['food']['place'] == 'pizza-moon' and st['mode'] == 'standby', 'arrival, meal and line type come from the shared day')
        check(st['s']['needs'] == ['quiet'] and st['s']['riderIn'] is None, "the receiver's own access needs stay")
        check('stardust' in st['s']['rides'] and 'mario' in st['s']['rides'] and 'cirque' not in st['s']['rides'] and 'carousel' not in st['s']['rides'], 'the picks come from the shared day, minus the one that clashes with your needs')
        check([a['id'] for a in st['s']['adds']][-1] == 'place:starbucks@376,538', 'own stops come along')
        check('Shared day added' in st['msg'], 'a note confirms it: ' + st['msg'])
        steps = await pg.evaluate("__map.STEPS.map(s=>s.short)")
        check('Starbucks' in steps, 'Starbucks is a stop on the map plan')
        await pg.screenshot(path='/tmp/share-imported.png')
        # a broken link while the app is open
        await pg.evaluate("window.__urlL.forEach(f=>f({url:'parkloop://day?p=1zzz'}));0"); await pg.wait_for_timeout(700)
        check('incomplete' in await pg.inner_text('#hToast'), 'a broken link says so')
        check(not errs2, f'no page errors {errs2}')
        await ctx.close()

        # ---------- receiver with no plan yet: plain add ----------
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True)
        pg = await ctx.new_page(); await pg.route('**/*', route2); await pg.add_init_script(fake(None))
        await pg.goto('http://localhost:8765/index.html'); await loaded(pg)
        await pg.evaluate("l=>window.__urlL.forEach(f=>f({url:l}))", 'parkloop://day?p=' + token); await pg.wait_for_timeout(600)
        pt = await pg.inner_text('#hPage')
        check('Add to my days' in pt and 'replaces' not in pt, 'a first-time user just adds the day')
        await pg.screenshot(path='/tmp/share-confirm-light.png')
        await pg.click('#hPage .cta'); await pg.wait_for_timeout(900)
        check(await pg.evaluate("document.getElementById('home').hidden&&__map.SETUP.rides.includes('cirque')"), 'first-time user lands on the shared plan')
        await pg.evaluate("history.back();0"); await pg.wait_for_timeout(500)
        check(await pg.evaluate("!document.getElementById('home').hidden"), 'Back from the map goes to the calendar')
        await ctx.close()
        check(not errs, f'no sender page errors {errs}')
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED'); sys.exit(0 if ok else 1)

asyncio.run(main())
