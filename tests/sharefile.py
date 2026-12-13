"""Shared day files: My day > Share this day sends the readable text plus a small plan file (.json) through the share
sheet; a friend opens the file with Parkloop (or picks it under Add a visit > Open a shared day) and the app adds the
day as a visit after a confirm page. Sender's access needs, rider height and done stops stay out of the file.
The APK's file plumbing is ParkFilesPlugin; here a fake plugin stands in for it.
Run with the site served on :8765 (python3 -m http.server 8765 from the repo root)."""
import asyncio, json, sys
from helpers import route2
from playwright.async_api import async_playwright

GL = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']

def fake(incoming=None):
    return ("window.__pf=[];window.__sent=null;window.Capacitor={isNativePlatform:()=>true,Plugins:{App:{addListener:()=>{},exitApp:()=>{}},"
            "ParkFiles:{addListener:(e,f)=>{if(e==='planFile')window.__pf.push(f)},takeIncoming:()=>Promise.resolve(%s),"
            "share:o=>{window.__sent=o;return Promise.resolve()}}}};" % (json.dumps({'text': incoming}) if incoming else '{}'))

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
        await pg.add_init_script(fake())
        await pg.goto('http://localhost:8765/index.html#map'); await loaded(pg)
        await pg.click('#lySetup'); await pg.wait_for_timeout(400)
        await pg.click('[data-share]'); await pg.wait_for_timeout(400)
        sent = await pg.evaluate("window.__sent")
        check(sent and sent['name'] == f'parkloop-epic-universe-{day}.json', 'Share this day sends a plan file: ' + (sent or {}).get('name', ''))
        print(sent and sent['message'])
        check(sent and 'Stardust Racers' in sent['message'] and 'open it with Parkloop' in sent['message'] and 'Times are estimates' in sent['message'], 'the readable list goes with it')
        check(sent and 'http' not in sent['message'], 'no web link in the message')
        f = sent['text'] if sent else ''
        check(len(f) < 4000, f'the file is small ({len(f)} bytes)')
        plan = await pg.evaluate("t=>PARKSHARE.readPlanFile(t)", f)
        check(plan and plan['date'] == day and plan['park'] == 'epic-universe' and plan['mode'] == 'standby', 'file holds the park, date and line type')
        check(plan and plan['setup']['rides'] == setup['rides'] and plan['setup']['arrival'] == 'walk' and plan['setup']['arriveAt'] == 540, 'file holds the picks and arrival')
        check(plan and [a['id'] for a in plan['setup']['adds']] == ['again:mario:2', 'place:starbucks@376,538'] and plan['setup']['adds'][1].get('after') == 'stardust', 'file holds own stops, ride-again and where they go')
        check(plan and plan['setup']['food']['place'] == 'pizza-moon' and plan['setup']['food']['slot'] == 'early', 'file holds the meal')
        check(not any(w in f for w in ('needs', 'riderIn', 'quiet', 'done', 'wait', 'posted')), 'access needs, rider height, done stops and waits stay off the file')
        sd = next((s for s in plan['stops'] if s['ref'] == 'stardust'), None)
        check(sd and sd['t'] == 600 and plan['stops'][0]['ref'] == 'start' and len(plan['stops']) >= 8, 'the order and times of the day are in the file')
        await ctx.close()

        # ---------- receiver opens the file with Parkloop, own plan already set up ----------
        ctx = await b.new_context(viewport={'width': 412, 'height': 915}, has_touch=True, is_mobile=True, color_scheme='dark')
        pg = await ctx.new_page(); errs2 = []; pg.on('pageerror', lambda e: errs2.append(str(e)))
        await pg.route('**/*', route2)
        await pg.add_init_script("if(!localStorage.getItem('seeded')){localStorage.setItem('seeded','1');localStorage.setItem('parkSetup:epic-universe',JSON.stringify({v:1,rides:['carousel','yoshi'],arrival:'drive',riderIn:null,needs:['quiet']}));"
                                 "localStorage.setItem('parkVisitsSeeded','1');localStorage.setItem('epicMode','express')}")
        await pg.add_init_script(fake(f))
        await pg.goto('http://localhost:8765/index.html'); await loaded(pg); await pg.wait_for_timeout(600)
        check(await pg.is_visible('#hPage') and 'Shared day' in await pg.inner_text('#hPage'), 'opening the file shows the shared day page')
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
        check(any(x.startswith('Starbucks') for x in await pg.evaluate("__map.STEPS.map(s=>s.short)")), 'Starbucks is a stop on the map plan')
        await pg.screenshot(path='/tmp/share-imported.png')
        # a file that isn't a plan, opened while the app runs
        await pg.evaluate("window.__pf.forEach(f=>f({text:'{\"hello\":1}'}));0"); await pg.wait_for_timeout(700)
        check("isn't a Parkloop day plan" in await pg.inner_text('#hToast'), 'a wrong file says so')
        check(not errs2, f'no page errors {errs2}')
        await ctx.close()

        # ---------- receiver with no plan picks the file under Add a visit ----------
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True)
        pg = await ctx.new_page(); errs3 = []; pg.on('pageerror', lambda e: errs3.append(str(e)))
        await pg.route('**/*', route2); await pg.add_init_script(fake())
        await pg.goto('http://localhost:8765/index.html'); await loaded(pg)
        await pg.click('#hAddV'); await pg.wait_for_timeout(500)
        check(await pg.is_visible('[data-import]'), 'Add a visit offers Open a shared day')
        await pg.screenshot(path='/tmp/share-import-row.png')
        await pg.set_input_files('#hImport', files=[{'name': f'parkloop-epic-universe-{day}.json', 'mimeType': 'application/json', 'buffer': f.encode()}]); await pg.wait_for_timeout(600)
        pt = await pg.inner_text('#hPage')
        check('Shared day' in pt and 'Add to my days' in pt and 'replaces' not in pt, 'a first-time user just adds the day')
        await pg.screenshot(path='/tmp/share-confirm-light.png')
        await pg.click('#hPage .cta'); await pg.wait_for_timeout(900)
        check(await pg.evaluate("document.getElementById('home').hidden&&__map.SETUP.rides.includes('cirque')"), 'first-time user lands on the shared plan')
        await pg.evaluate("history.back();0"); await pg.wait_for_timeout(500)
        check(await pg.evaluate("!document.getElementById('home').hidden"), 'Back from the map goes to the calendar')
        check(not errs3, f'no page errors {errs3}')
        await ctx.close()
        check(not errs, f'no sender page errors {errs}')
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED'); sys.exit(0 if ok else 1)

asyncio.run(main())
