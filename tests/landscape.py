# Phone held sideways (Sergiy 2026-12-19): the menu is a rail at the lower left, the stop bar and cards sit in one
# column beside it, the map buttons at the lower right, Home and the guided steps in two columns. Portrait stays as it was.
# Run from tests/ with the site served at :8765:  python3 landscape.py
import asyncio,datetime,sys
from helpers import route,SEED,GO
from playwright.async_api import async_playwright
URL='http://localhost:8765/index.html'
fails=[]
def ok(c,msg):
    print(('ok   ' if c else 'FAIL ')+msg)
    if not c: fails.append(msg)
RECT="s=>{const e=document.querySelector(s);if(!e)return null;const r=e.getBoundingClientRect();return {l:r.left,r:r.right,t:r.top,b:r.bottom,w:r.width,h:r.height}}"
async def rect(pg,s): return await pg.evaluate(RECT,s)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for vp in ({'width':915,'height':412},{'width':667,'height':375}):
            W,H=vp['width'],vp['height']
            ctx=await b.new_context(viewport=vp,has_touch=True,is_mobile=True,timezone_id='America/New_York',reduced_motion='reduce')
            pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.clock.install(time=datetime.datetime.fromisoformat('2026-12-14T10:00:00-05:00'))
            await pg.add_init_script(SEED);await pg.add_init_script("localStorage.setItem('epicMode','standby')")
            await pg.route('**/*',route);await pg.goto(URL);await pg.wait_for_timeout(2000)
            # guided steps: title and buttons on the left, choices on the right
            await pg.click('#hAddV');await pg.wait_for_timeout(500)
            await pg.click('#hPage [data-d="2026-12-19"]');await pg.wait_for_timeout(300)
            await pg.click('[data-pick="epic-universe"]');await pg.wait_for_timeout(900)
            h2,body,go=await rect(pg,'#setupH'),await rect(pg,'#setupBody'),await rect(pg,'#setupGo')
            ok(h2['r']<=body['l']+1 and go['r']<=body['l']+1,f'{W}: setup steps put the title and Next left of the choices')
            ok(go['b']<=H+0.5,f'{W}: Next button is on screen')
            await pg.evaluate(GO);await pg.wait_for_timeout(700)
            # Home: week on the left, the day's timeline on the right
            wk,vis,add=await rect(pg,'#hWeek'),await rect(pg,'#hVis'),await rect(pg,'#hAddV')
            ok(wk['r']<=vis['l']+1 and add['r']<=vis['l']+1,f'{W}: Home shows the week and Add a visit beside the timeline')
            pk=await rect(pg,'#hPeek');ok(pk['r']<=vis['l']+1 and add['b']<=pk['t'] and pk['b']<=H and pk['h']>=44 and add['h']>=44,f'{W}: Add a visit and Preview stay small in the left column')
            ok(vis['h']>H*0.6,f'{W}: timeline gets most of the height ({vis["h"]:.0f}px)')
            # the days run down the left side (Sergiy 2026-12-20), today first, and scroll up and down
            dd=await pg.evaluate("""(()=>{const wd=document.querySelector('#hWeek .wd'),b=[...wd.children].map(x=>x.getBoundingClientRect());return {col:getComputedStyle(wd).flexDirection,first:wd.children[0].dataset.day,down:b[1].top>b[0].top+20&&Math.abs(b[1].left-b[0].left)<2,scroll:wd.scrollHeight>wd.clientHeight*3,w:wd.getBoundingClientRect().width}})()""")
            ok(dd['col']=='column' and dd['down'] and dd['scroll'] and dd['first']=='2026-12-14' and wk['w']<=80,f'{W}: days run down a slim left column from today {dd} ({wk["w"]:.0f}px)')
            m0=await pg.inner_text('#hWeek .wh h2');await pg.evaluate("document.querySelector('#hWeek .wd').scrollTop=48*25");await pg.wait_for_timeout(300)
            m1=await pg.inner_text('#hWeek .wh h2');ok(m0.startswith('December') and m1.startswith('January'),f'{W}: the month follows the scroll ({m0!r} -> {m1!r})')
            await pg.evaluate("document.querySelector('#hWeek .wd').scrollTop=0")
            await pg.click('#hVis [data-open="2026-12-19/epic-universe"]')
            for i in range(60):
                await pg.wait_for_timeout(400)
                if not await pg.is_visible('#loadmsg'): break
            await pg.wait_for_timeout(1500)
            await pg.evaluate("__map.pick(1)");await pg.wait_for_timeout(800)
            nav,bar,ctl=await rect(pg,'nav.layers'),await rect(pg,'#bar'),await rect(pg,'.ctl')
            ok(nav['h']>nav['w'] and nav['w']<=72,f'{W}: menu is a slim rail ({nav["w"]:.0f}x{nav["h"]:.0f})')
            ok(bar['l']>=nav['r'] and bar['w']<=380.5,f'{W}: stop bar sits beside the rail, {bar["w"]:.0f}px wide')
            ok(abs(bar['b']-nav['b'])<1,f'{W}: rail and stop bar line up at the bottom')
            ok(ctl['l']>bar['r'] and ctl['b']>H-60,f'{W}: map buttons at the lower right')
            free=(W*H-nav['w']*nav['h']-bar['w']*bar['h']-ctl['w']*ctl['h'])/(W*H)
            ok(free>0.72,f'{W}: map keeps {free*100:.0f}% of the screen')
            await pg.click('#now');await pg.wait_for_timeout(400)
            inf=await rect(pg,'#info')
            ok(inf['l']>=bar['l']-1 and inf['r']<=bar['r']+1 and inf['b']<=bar['t']+0.5 and inf['t']>=0,f'{W}: stop card opens in the same column, above the bar')
            await pg.evaluate("document.getElementById('infoX').click()");await pg.wait_for_timeout(300)
            await pg.click('#lySetup');await pg.wait_for_timeout(600)
            sb=await rect(pg,'#setup .sbox')
            ok(sb['l']>=nav['r'] and sb['w']<=381 and sb['h']>H*0.8,f'{W}: My day is a tall panel in the column, map still visible beside it')
            await pg.evaluate("__map.closeSetup&&__map.closeSetup()");await pg.wait_for_timeout(300)
            # turning the phone: portrait keeps the bottom tab bar, no errors
            await pg.set_viewport_size({'width':H,'height':W});await pg.wait_for_timeout(900)
            nav2=await rect(pg,'nav.layers')
            ok(nav2['w']>nav2['h'],f'{W}: portrait again: menu is the bottom tab bar ({nav2["w"]:.0f}x{nav2["h"]:.0f})')
            ok(not errs,f'{W}: no page errors {errs[:2]}')
            await ctx.close()
        await b.close()
    print('FAILED' if fails else 'All landscape checks passed')
    sys.exit(1 if fails else 0)
asyncio.run(main())
