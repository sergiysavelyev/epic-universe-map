# Sergiy's Animal Kingdom notes of 2026-12-22: Pandora's rocks stand on no legs, the two Pandora rides have their own entrances,
# the lights sit on the giant tree, Multi Pass takes three return times at a time and only while the park is open, stroller
# rental on the map, Home names the month of the selected day, and tonight's closing is not shown on another day's plan.
# Run from tests/ with the site served at :8765 (or BASE=...). Writes akf_*.png.
import asyncio,json,math,re,sys
import animalkingdom as K
from animalkingdom import page,BASEP,check
from playwright.async_api import async_playwright
RIDES=["navi","safari","everest","kali","zootopia","fop","gorilla","lunch"]
async def passes(b,vp,scheme):
    w=vp['width'];pg=await page(b,vp,scheme,'2026-12-30T07:20:00-05:00',dict(BASEP,rides=RIDES,**{"pass":{"on":["multi","single"],"at":{"safari":110}}}));ev=pg.evaluate
    await ev("__map.openSetup()");await pg.clock.run_for(400);await pg.click('#setupBody [data-go="lines"]');await pg.clock.run_for(400)
    async def put(i,t):
        await ev(f"(()=>{{const e=document.querySelector('[data-pt={i}]');e.value='{t}';e.dispatchEvent(new Event('change',{{bubbles:true}}))}})()");await pg.clock.run_for(100)
    val=lambda i: ev(f"document.querySelector('[data-pt={i}]').value")
    dis=lambda i: ev(f"document.querySelector('[data-pt={i}]').disabled")
    check(await val('safari')=='13:50',f"{w}: a saved 1:50 AM is read as 1:50 PM ({await val('safari')})")
    await put('navi','11:00');await put('fop','10:00');check(not await dis('kali'),f'{w}: two Multi Pass times and the Single Pass: a third Multi Pass time can be entered')
    await put('everest','02:30');check(await val('everest')=='14:30',f'{w}: 2:30 AM becomes 2:30 PM')
    check(await dis('kali') and await dis('zootopia') and not await dis('navi'),f'{w}: no fourth time while three are booked');t=await ev("document.getElementById('setupBody').innerText");check('After you use one' in t,f'{w}: says when the next opens')
    fit=await ev("[...document.querySelectorAll('.prow input')].every(e=>e.scrollWidth<=e.clientWidth+1)");check(fit,f'{w}: the times fit their fields');await pg.screenshot(path=f'akf_pass_{w}.png')
    await pg.click('[data-ptx="everest"]');await pg.clock.run_for(100);check(not await dis('kali'),f'{w}: clearing one frees a place')
    await put('kali','23:00');t=await ev("document.getElementById('setupBody').innerText");check(await val('kali')=='' and 'Park open 8:00 AM to 8:00 PM' in t,f'{w}: a time after closing is refused, with the hours')
    check(not pg.errs,pg.errs[:2] or 'no script errors')
async def later(b):
    # planning Dec 29 on the evening of Dec 22: trails are shut tonight, one ride still runs
    K.LIVE['liveData'].append({"name":"Gorilla Falls Exploration Trail","entityType":"ATTRACTION","status":"CLOSED"})
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-22T18:26:00-05:00',dict(BASEP,rides=RIDES),home=True);ev=pg.evaluate
    await ev("localStorage.setItem('parkVisits',JSON.stringify({v:1,visits:[{date:'2026-12-29',park:'animal-kingdom'}]}));localStorage.setItem('parkDay:animal-kingdom',JSON.stringify({v:1,date:'2026-12-29',askedOn:'2026-12-22'}))");await pg.reload();await pg.wait_for_function('window.__map');await pg.clock.run_for(1500)
    m=await pg.inner_text('#hWeek .wh h2');s=await ev("document.querySelector('#hWeek .sel').dataset.day");check(s=='2026-12-29' and m.startswith('December'),f'Home names the month of the selected day ({s}: {m!r})');await pg.screenshot(path='akf_home.png')
    await ev("HOME.toMap()");await pg.clock.run_for(800);i=await ev("__map.STEPS.findIndex(s=>s.short==='Gorilla Falls')");await ev(f"__map.pick({i})");await pg.clock.run_for(500)
    x=await ev("document.body.innerText");check('now now' not in x and 'Closed now' not in x,'no "Closed now" on another day');check(not pg.errs,pg.errs[:2] or 'no script errors')
async def scene(b):
    pg=await page(b,{'width':412,'height':915},'dark','2026-12-22T12:20:00-05:00',dict(BASEP,rides=RIDES),live=False);ev=pg.evaluate
    await pg.wait_for_function("__map.scene&&__map.scene.getObjectByName('season')",timeout=60000)
    s=await ev("Object.fromEntries(__map.STOPS.map(s=>[s.id,s.xy]))");dx=s['navi'][0]-s['fop'][0];check(dx>35,f'Flight of Passage is well to the right of Na\'vi River, seen walking in from the north ({dx:.0f} m)')
    # Sergiy 2026-12-23: the two show entrances stand where you walk in, and the stops belong to the right buildings
    near=lambda q,w:min(math.dist(q,(a[0]+(b_[0]-a[0])*t/10,a[1]+(b_[1]-a[1])*t/10)) for a,b_ in zip(w,w[1:]) for t in range(11))
    s={q['id']:q['xy'] for q in json.load(open('../parks/animal-kingdom/stops.json'))}
    z,m=near(s['zootopia'],[(517.5,618.6),(507.3,613.3)]),near(s['nemo'],[(773.6,613.7),(767.8,611.7)]);check(z<2 and m<4,f'Zootopia and Nemo stops stand at the start of their mapped queue walks ({z:.1f} m, {m:.1f} m)')
    bl=await ev("([z,n])=>[['zootopia','Zootopia',z],['nemo','Nemo show',n]].map(([i,name,xy])=>(__map.stopBld({key:'s'+i,xy,name})||{}).n)",[s['zootopia'],s['nemo']]);check(bl==['Tree of Life','Theater in the Wild'],f'their buildings: {bl}')
    r=await ev("""(()=>{const M=__map,T=M.THREE||window.THREE,o=[];let tree=null;M.scene.traverse(c=>{if(c.userData&&c.userData.nm==='Tree of Life')tree=tree||c});const ms=[];tree.traverse(c=>{if(c.isMesh)ms.push(c)});
      const V=[];for(const m of ms){m.updateWorldMatrix(true,false);const p=m.geometry.attributes.position,v=new T.Vector3();for(let i=0;i<p.count;i++){v.fromBufferAttribute(p,i).applyMatrix4(m.matrixWorld);V.push([v.x,v.y,v.z])}}
      const bb=new T.Box3().setFromObject(tree),pts=[];M.scene.getObjectByName('season').traverse(c=>{if(c.isPoints||(c.geometry&&c.geometry.attributes.ph)){const p=c.geometry.attributes.position;for(let i=0;i<p.count;i++){const q=[p.getX(i),p.getY(i),p.getZ(i)];if(q[1]>18&&q[0]>bb.min.x-3&&q[0]<bb.max.x+3&&q[2]>bb.min.z-3&&q[2]<bb.max.z+3)pts.push(q)}}});
      const near=q=>{let b=9e9;for(const v of V){const d=(v[0]-q[0])**2+(v[1]-q[1])**2+(v[2]-q[2])**2;if(d<b)b=d}return Math.sqrt(b)};const d=pts.map(near);return {n:pts.length,max:Math.max(...d)}})()""")
    check(r['n']>200 and r['max']<5,f"{r['n']} lights on the giant tree, none hanging in the air (at most {r['max']:.1f} m from a corner of a leaf clump)")
    await pg.evaluate("window.__noDraw=false");await ev("Object.assign(__map.cam,{x:549,y:840,s:3,a:0,t:.7});__map.req()");await pg.clock.run_for(500);await pg.wait_for_timeout(1500);await pg.screenshot(path='akf_stroller.png');await pg.evaluate("window.__noDraw=true")
    await pg.click('#lyFind');await pg.clock.run_for(500);await pg.fill('#fq','stroller');await pg.clock.run_for(500);t=await pg.inner_text('#fres');check('Stroller & wheelchair rental' in t,f'stroller rental is on the map and in Search ({t[:70]!r})')
    check(not pg.errs,pg.errs[:2] or 'no script errors')
def legs():
    # the model: root bundles end on rock or cliff, never on the ground; the floating rocks end in the air
    import base64,struct
    g=json.load(open('../animal-kingdom.json'));n=next(x for x in g['nodes'] if x['name'].startswith('R_vines'));lo=[]
    m=g['meshes'][n['mesh']]
    a=[g['accessors'][p['attributes']['POSITION']] for p in m['primitives']]
    pack=json.load(open('../parks/animal-kingdom/model.json'));v=pack['vines']['sets'];check(all(min(q[2],q[5])>=11 for q in v),'root bundles run from rock to rock, none down to the ground')
    z=[x['rock']['z'] for x in pack['special'].values() if x.get('rock')];check(sum(q[0]>=11 for q in z)==3,f'three rocks float {z}')
async def main():
    legs()
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        await asyncio.gather(passes(b,{'width':412,'height':915},'dark'),passes(b,{'width':375,'height':667},'light'));await later(b);await scene(b);await b.close()
if __name__=='__main__':
    asyncio.run(main());sys.exit(0 if K.ok else 1)
