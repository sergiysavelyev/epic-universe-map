# Every "you are here" marker draws its body at about the same size (Sergiy 2026-12-15: same size and scale).
# Draws each marker (no heading beam, day look, t=0) on a canvas and measures the opaque body's box.
# Run from tests/: python3 markersize.py   (prints each marker's box; fails if one is more than 15% off the median)
import asyncio,math,statistics,sys
from playwright.async_api import async_playwright
JS=open('../src/core/markers.js').read()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch();pg=await b.new_page()
        await pg.set_content('<canvas id=c width=300 height=300></canvas>');await pg.add_script_tag(content=JS)
        r=await pg.evaluate("""()=>{const c=document.getElementById('c'),x=c.getContext('2d'),out={};
          for(const m of PARKMARK.LIST){x.clearRect(0,0,300,300);PARKMARK.draw(x,m.id,{x:150,y:170,dir:null,t:0,night:false});
            const d=x.getImageData(0,0,300,300).data;let x0=999,y0=999,x1=-1,y1=-1;
            for(let j=0;j<300;j++)for(let i=0;i<300;i++)if(d[(j*300+i)*4+3]>140){if(i<x0)x0=i;if(i>x1)x1=i;if(j<y0)y0=j;if(j>y1)y1=j}
            out[m.id]=[x1-x0+1,y1-y0+1]}return out}""")
        await b.close()
    g={k:math.sqrt(w*h) for k,(w,h) in r.items()};med=statistics.median(g.values());bad=[]
    for k,v in g.items():
        print(f'{k:8} {r[k][0]:3}x{r[k][1]:<3} size {v:5.1f}  {v/med*100-100:+.0f}%')
        if abs(v/med-1)>0.15:bad.append(k)
    print('FAIL: '+', '.join(bad) if bad else 'PASS: every marker within 15% of the median size');sys.exit(1 if bad else 0)
asyncio.run(main())
