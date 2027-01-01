# The round park icons: no part of a drawing reaches the edge of its circle (Sergiy 2026-12-31), and the water parks' strip has its pool
# background, no icon and no word. Run from tests/ with the site served at :8765 (or BASE=...).
import asyncio,os,sys
from helpers import route,SEED
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE','http://localhost:8765/');ok=True
def check(c,msg):
    global ok
    print(('PASS ' if c else 'FAIL ')+str(msg),flush=True); ok=ok and bool(c)
# how far from the middle each icon is painted, in units of its 48 wide box (the circle's edge is at 24)
REACH="""()=>Promise.all([...document.querySelectorAll('#hPage .ptile')].map(async t=>{const S=480,c=document.createElement('canvas'),x=(c.width=c.height=S,c.getContext('2d')),i=new Image(),
  e=t.querySelector('.pi svg').cloneNode(true);e.setAttribute('xmlns','http://www.w3.org/2000/svg');e.setAttribute('viewBox','-6 -6 60 60');e.setAttribute('width',S);e.setAttribute('height',S);
  i.src='data:image/svg+xml,'+encodeURIComponent(e.outerHTML);await i.decode();x.drawImage(i,0,0);const d=x.getImageData(0,0,S,S).data;let m=0;
  for(let y=0;y<S;y++)for(let q=0;q<S;q++)if(d[(y*S+q)*4+3]>40)m=Math.max(m,Math.hypot((q+.5)/8-30,(y+.5)/8-30));return [t.dataset.peek,+m.toFixed(1)]}))"""
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch();c=await b.new_context(viewport={'width':412,'height':915},reduced_motion='reduce');pg=await c.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.route('**/*',route);await pg.add_init_script(SEED);await pg.goto(BASE+'index.html');await pg.wait_for_function('window.__map')
        await pg.evaluate("document.getElementById('hPeek').click()");await pg.wait_for_selector('#hPage .ptile')
        r=await pg.evaluate(REACH);n=await pg.evaluate("document.querySelectorAll('#hPage .ptile').length");check(len(r)==n>=13 and all(8<m<=21.5 for _,m in r),f'every icon stays inside its circle (edge 24) {r}')
        w=await pg.evaluate("[...document.querySelectorAll('#hPage .pwater')].map(e=>[e.querySelectorAll('.pwet svg').length,e.querySelector('.pwet').textContent+e.querySelector('.pwet').offsetWidth,getComputedStyle(e,'::before').animationName,getComputedStyle(e,'::before').maskImage.slice(0,3),e.scrollWidth<=e.clientWidth||getComputedStyle(e).overflow])")
        check(len(w)>=2 and all(x[0]==0 and x[1]=='Water parks1' and x[2]=='none' and x[3]=='url' and x[4] in (True,'hidden') for x in w),f'water parks: a pool and no icon, still with reduced motion {w}')
        l=await pg.evaluate("[...document.querySelectorAll('#hPage .pwater')].map(e=>[e.closest('.pfold').querySelector('.pgrid .ptile'),e.querySelector('.ptile')].map(t=>Math.round(t.getBoundingClientRect().left)))")
        check(all(a==b for a,b in l),f'water parks start at the left like the other parks {l}')
        check(not errs,f'no errors {errs}');await b.close()
asyncio.run(main());sys.exit(0 if ok else 1)
