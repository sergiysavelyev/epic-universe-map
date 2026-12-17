import json
LOC={'three.min.js':'/tmp/node_modules/three/build/three.min.js','GLTFLoader.js':'/tmp/node_modules/three/examples/js/loaders/GLTFLoader.js'}
async def route(r):
    u=r.request.url
    for k,v in LOC.items():
        if u.endswith(k): return await r.fulfill(path=v,content_type='application/javascript')
    if 'fonts.g' in u: return await r.abort()
    await r.continue_()
LIVEJ={"liveData":[
 {"name":"Dragon Racer's Rally","entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":35}}},
 {"name":"Hiccup's Wing Gliders","entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":55}}},
 {"name":"Fyre Drill","entityType":"ATTRACTION","status":"DOWN"},
 {"name":"The Untrainable Dragon","entityType":"SHOW","status":"OPERATING","showtimes":[{"startTime":"2099-01-01T11:10:00-05:00"},{"startTime":"2099-01-01T12:00:00-05:00"}]},
 {"name":"Harry Potter and the Battle at the Ministry™","entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":120}}},
 {"name":"Mario Kart™: Bowser's Challenge","entityType":"ATTRACTION","status":"OPERATING","queue":{"STANDBY":{"waitTime":90}}}]}

async def route2(r):
    if 'themeparks.wiki' in r.request.url: return await r.fulfill(status=200,content_type='application/json',body=json.dumps(LIVEJ),headers={'access-control-allow-origin':'*'})
    return await route(r)

# Tests that are not about the first-run setup sheet start as a returning visitor with the default
# picks (every stop, arriving by car), so the sheet does not cover the map.
# The "Not everything fits" sheet (tests/fitday.py) opens by itself when a planned day runs past close; tests about other
# things set window.__keepFit=false through SEED so it stays out of their way (fitday.py tests it without SEED's hook).
FITOFF="new MutationObserver(()=>{const f=document.getElementById('fit');if(f&&!f.hidden&&!window.__keepFit)f.hidden=true}).observe(document,{subtree:true,attributes:true,attributeFilter:['hidden'],childList:true});"
SEED=FITOFF+"try{if(!localStorage.getItem('parkSetup:epic-universe'))localStorage.setItem('parkSetup:epic-universe',JSON.stringify({v:1,rides:null,arrival:'drive',riderIn:null}))}catch(e){}"

# My day is a hub with pages (rides, meal, stops, add, where, arrive): go to one by tapping its row
async def mday(pg,page='hub'):
    cur=lambda: pg.evaluate("document.getElementById('setup').dataset.page||'hub'")
    c=await cur()
    while c!='hub' and c!=page:
        await pg.click('#setupBack');await pg.wait_for_timeout(150);c=await cur()
    if page!='hub' and c!=page:
        await pg.click(f'[data-go="{page}"]');await pg.wait_for_timeout(200)
