import json,math,os
import sys
from load import source,rides
ARGS=[a for a in sys.argv[1:] if not a.startswith('--')]
# --park=<id>: the park this page is for (parks/<id>); every park gets its own page from the same template
PARKID=next((a.split('=',1)[1] for a in sys.argv[1:] if a.startswith('--park=')),'epic-universe')
TPL=ARGS[0] if len(ARGS)>0 else 'template.html'
OUT=ARGS[1] if len(ARGS)>1 else 'index.html'
t=open(TPL,encoding='utf-8').read()
# --local-libs: load three.js from vendor/three/ next to the page instead of the CDN.
# Used for the mobile app build (apps/mobile/www), which must work offline.
# Shared, UI-free modules from src/core are inlined where the template asks for them.
t=t.replace('/*__AR_CORE__*/',open('core/arview.js',encoding='utf-8').read())
t=t.replace('/*__PLANNER_CORE__*/',open('core/planner.js',encoding='utf-8').read())
t=t.replace('/*__PASS_CORE__*/',open('core/passes.js',encoding='utf-8').read())
t=t.replace('/*__SETUP_CORE__*/',open('core/setup.js',encoding='utf-8').read())
t=t.replace('/*__HOPS_CORE__*/',open('core/hops.js',encoding='utf-8').read())
t=t.replace('/*__VISITS_CORE__*/',open('core/visits.js',encoding='utf-8').read())
t=t.replace('/*__CROWD_CORE__*/',open('core/crowd.js',encoding='utf-8').read())
t=t.replace('/*__LIVE_CORE__*/',open('core/live.js',encoding='utf-8').read())
t=t.replace('/*__ALERTS_CORE__*/',open('core/alerts.js',encoding='utf-8').read())
t=t.replace('/*__SHARE_CORE__*/',open('core/share.js',encoding='utf-8').read())
t=t.replace('/*__NAMES_CORE__*/',open('core/names.js',encoding='utf-8').read())
t=t.replace('/*__UNITS_CORE__*/',open('core/units.js',encoding='utf-8').read())
t=t.replace('/*__WHEEL_CORE__*/',open('core/wheel.js',encoding='utf-8').read())
t=t.replace('/*__SUN_CORE__*/',open('core/sun.js',encoding='utf-8').read())
t=t.replace('/*__ICON_CORE__*/',open('core/icons.js',encoding='utf-8').read())
t=t.replace('/*__MARK_CORE__*/',open('core/markers.js',encoding='utf-8').read())
t=t.replace('/*__ARLOOK_CORE__*/',open('core/arlooks.js',encoding='utf-8').read())
t=t.replace('/*__SKY_CORE__*/',open('core/sky.js',encoding='utf-8').read())
t=t.replace('/*__DIVE_CORE__*/',open('core/dive.js',encoding='utf-8').read())
t=t.replace('/*__TRACK_CORE__*/',open('core/track.js',encoding='utf-8').read())
t=t.replace('/*__MOVERS_CORE__*/',open('core/movers.js',encoding='utf-8').read())
t=t.replace('/*__FRONTS_CORE__*/',open('core/fronts.js',encoding='utf-8').read())
t=t.replace('/*__PATHLIGHT_CORE__*/',open('core/pathlight.js',encoding='utf-8').read())
t=t.replace('/*__GROUNDS_CORE__*/',open('core/grounds.js',encoding='utf-8').read())
t=t.replace('/*__TERRAIN_CORE__*/',open('core/terrain.js',encoding='utf-8').read())
t=t.replace('/*__FOLLOW_CORE__*/',open('core/follow.js',encoding='utf-8').read())
t=t.replace('/*__HOLDS_CORE__*/',open('core/holds.js',encoding='utf-8').read())
# Park data pack: metadata + attractions, merged into one object for the app (minus the _about notes).
PARKDIR='../parks/%s/'%PARKID
PACK=json.load(open(PARKDIR+'park.json',encoding='utf-8'))
PACK['attractions']=json.load(open(PARKDIR+'attractions.json',encoding='utf-8'))['attractions']
PACK.pop('_about',None)
if rides(PARKDIR):PACK['coasters']=rides(PARKDIR)   # coasters and water slides (slides.json)
# Every built park has a page of its own from the same template, next to its 3D model: <id>.html and <id>.json, unless the
# pack names them (the first park keeps index.html and park.json).
def page_of(pk): return dict({'html':pk['id']+'.html','model':pk['id']+'.json'},**(pk.get('page') or {}))
# doors and entrances from OpenStreetMap (tools/osm-check/entrances.py), when the park has them
if os.path.exists(PARKDIR+'doors.json'):PACK['doors']=json.load(open(PARKDIR+'doors.json',encoding='utf-8'))['doors']
# simple illustrative entrance looks (generic shapes; spots estimated unless at an OSM door)
if os.path.exists(PARKDIR+'looks.json'):PACK['looks']=json.load(open(PARKDIR+'looks.json',encoding='utf-8'))['looks']
# parking detail from OpenStreetMap (tools/osm-check/make_parking.py), when the park has it
if os.path.exists(PARKDIR+'parking.json'):PACK['parking']={k:v for k,v in json.load(open(PARKDIR+'parking.json',encoding='utf-8')).items() if k!='_about'}
# the ground round the park's hotels, drawn by the app (tools/osm-extract/extract.py, osm.json grounds)
if os.path.exists(PARKDIR+'grounds.json'):PACK['grounds']={k:v for k,v in json.load(open(PARKDIR+'grounds.json',encoding='utf-8')).items() if k!='_about'}
# the park's hill (tools/usgs-lidar/terrain.py), when it has one
if os.path.exists(PARKDIR+'terrain.json'):PACK['terrain']={k:v for k,v in json.load(open(PARKDIR+'terrain.json',encoding='utf-8')).items() if k!='_about'}
# Park catalog for the home calendar: every park pack in parks/, with just what the calendar shows.
# map = its map is in the app; page = where it is, when that isn't this page. A pack without map data is listed as coming later.
def has_map(d): return os.path.basename(d)=='epic-universe' or os.path.exists(os.path.join(d,'legs.json'))
PARKS=[]
for d in sorted(os.listdir('../parks')):
    f=os.path.join('../parks',d,'park.json')
    if not os.path.isfile(f): continue
    pk=json.load(open(f,encoding='utf-8'))
    ic={k:v for k,v in (pk.get('icon') or {}).items() if not k.startswith('_')}
    PARKS.append(dict(id=pk['id'],name=pk['name'],short=pk.get('shortName',pk['name']),place=pk.get('place',''),group=pk.get('group',''),area=pk.get('area',''),**({'water':True} if pk.get('waterPark') else {}),hours={k:v for k,v in pk['hours'].items() if k!='note'},sched=pk['live']['entityId'],**({'passes':True} if (pk.get('lineSkip') or {}).get('products') else {}),arr=dict(by=pk['arrival']['default'],car=[m['id'] for m in pk['arrival']['modes'] if m.get('car')],**({'at':pk['arrival']['carAt']} if pk['arrival'].get('carAt') else {})),icon=ic,timeZone=pk['timeZone'],geo=[pk['geo']['lat'],pk['geo']['lon']] if pk.get('geo') else None,**({'crowdModel':{k:v for k,v in pk['crowdModel'].items() if k[0]!='_'}} if pk.get('crowdModel') else {}),map=pk['id']==PACK['id'] or has_map(os.path.join('../parks',d)),**({} if pk['id']==PACK['id'] else {'page':page_of(pk)['html']})))
PARKS.sort(key=lambda p:(not p['group'],p['group']))   # one company's parks together, in folder order
# park hopping: which parks are linked and how to get from one to the next (parks/links.json), with the ways drawn from
# OpenStreetMap (links-lines.json, made by tools/osm-extract/links.py)
LINKS=json.load(open('../parks/links.json',encoding='utf-8'));LL=json.load(open('../parks/links-lines.json',encoding='utf-8'))
for p in PARKS:   # the company's colour in the park lists
    tint=(LINKS['groups'].get(p['group']) or {}).get('tint')
    if tint: p['tint']=tint
LINKS=dict(groups={g:{k:v for k,v in d.items() if k!='tint'} for g,d in LINKS['groups'].items()},links=[dict(parks=l['parks'],**({'ticket':l['ticket']} if l.get('ticket') else {}),options=[dict({k:v for k,v in o.items() if k!='osm'},**({'osm':{'stops':o['osm']['stops']}} if (o.get('osm') or {}).get('stops') else {})) for o in l['options']]) for l in LINKS['links']],lines=LL['lines'],water=LL['water'])
def trench_ring(t):
    """Outline of a track trench (model.json trenches): the app's endless ground has a hole there too."""
    L=t['line'];l=[];r=[]
    for i,p in enumerate(L):
        a,b=L[max(0,i-1)],L[min(len(L)-1,i+1)];d=((b[0]-a[0])**2+(b[1]-a[1])**2)**.5 or 1;n=(-(b[1]-a[1])/d*t['half'],(b[0]-a[0])/d*t['half']);l.append((p[0]+n[0],p[1]+n[1]));r.append((p[0]-n[0],p[1]-n[1]))
    return l+r[::-1]
# 3D model settings the app needs (estimated building heights, for labels on top of the model)
if os.path.exists(PARKDIR+'model.json'):
    MD=json.load(open(PARKDIR+'model.json',encoding='utf-8'));PACK['model']={k:MD[k] for k in ('heights','defaultHeights') if k in MD};PACK['model']['trees']={k:v['trees'] for k,v in (MD.get('lands') or {}).items() if v.get('trees')};PACK['model']['lowWalls']={k:v['lowWall'] for k,v in (MD.get('lands') or {}).items() if v.get('lowWall')};PR=json.load(open(PARKDIR+'props.json',encoding='utf-8')) if os.path.exists(PARKDIR+'props.json') else {};PACK['model']['statues']=[q['at'] for q in (MD.get('statues') or {}).get('list',[])]+[q['at'] for q in PR.get('props',[]) if q.get('artwork')];PACK['model']['clear']=[[round(q['at'][i]+q.get('face',[0,1])[i]*q['clear']*0.55,1) for i in (0,1)]+[q['clear']] for q in PR.get('props',[]) if q.get('clear')]+(MD.get('clear') or [])+[[p[0],p[1],t['half']+3] for t in MD.get('trenches') or [] for p in t['line']];PACK['model']['dug']=[[[round(v,2) for v in q] for q in trench_ring(t)] for t in MD.get('trenches') or []];PACK['model']['rails']={k:v['rail'] for k,v in (MD.get('lands') or {}).items() if v.get('rail')};PACK['model']['ghostFirst']=(MD.get('ghost') or {}).get('firstPoints',[])
    # special shapes have no flat roofline: seasonal lights are laid over a great tree's crown and left off rock and plain ride boxes
    PACK['model']['bigTrees']={k:[*v['greatTree']['at'],v['greatTree']['h'],v['greatTree']['crown']] for k,v in (MD.get('special') or {}).items() if v.get('greatTree')};PACK['model']['noTrim']=[k for k,v in (MD.get('special') or {}).items() if v.get('mountain') or v.get('greatTree') or v.get('noTrim')]
    # a themed front lower than the box behind it (special front.top): its seasonal lights hang at the front's own height: x, y, radius, height
    PACK['model']['lowFronts']={k:[*v['front']['near'],v['front']['r'],v['front']['top']] for k,v in (MD.get('special') or {}).items() if (v.get('front') or {}).get('top')}
    if os.path.exists(PARKDIR+'movers.json'): MV=json.load(open(PARKDIR+'movers.json',encoding='utf-8'));PACK['movers']=[{k:v for k,v in m.items() if k not in ('osm','name')} for m in MV['movers']];PACK['moverShapes']=MV['shapes']
    if PR.get('spinRides'): PACK['spins']=[r['ride'] for r in PR['spinRides']]   # the ride each turning part (R_spin0, 1, ...) belongs to
    if MD.get('fronts'): PACK['model']['fronts']={k:v for k,v in MD['fronts'].items() if k[0]!='_'}   # looks of the room fronts the app draws on hotels (special lodge)
    if MD.get('hill'): PACK['model']['hill']={k:v for k,v in MD['hill'].items() if k[0]!='_'}   # how the bare slopes of the park's hill are painted
    if MD.get('docks'): PACK['model']['docks']={k:v for k,v in MD['docks'].items() if k[0]!='_'}   # planked piers with railings and mooring posts
    if MD.get('woods'): PACK['model']['woods']=MD['woods'].get('mix',{});PACK['model'].update({'woodSize':MD['woods']['size']} if MD['woods'].get('size') else {})
# Dining: each place is located by its name in the OpenStreetMap-derived map data (a building's
# centre or a point), never by hand. The build stops if a name is missing from the map data.
def map_xy(name):
    for line in open(source(PARKDIR,'data.txt'),encoding='utf-8'):
        f=line.rstrip('\n').split('|')
        if len(f)<5 or f[1]!=name: continue
        if f[0].startswith('.'): x,y=map(float,f[4].split(',')); return [round(x,1),round(y,1)]
        if f[0]=='B':
            pts=[];x=y=0
            for i,c in enumerate(f[4].split()):
                a,b=map(float,c.split(','))
                if i==0: x,y=a,b
                else: x+=a;y+=b
                pts.append((x,y))
            return [round(sum(p[0] for p in pts)/len(pts),1),round(sum(p[1] for p in pts)/len(pts),1)]
    if os.path.exists(PARKDIR+'places.json'):   # not mapped yet: an estimated spot from places.json (the app labels it approximate)
        for a in json.load(open(PARKDIR+'places.json',encoding='utf-8')).get('approx',[]):
            if a['n']==name: return a['xy']
    raise SystemExit('dining.json: "%s" is not in the map data'%name)
DIN=json.load(open(PARKDIR+'dining.json',encoding='utf-8'));DIN.pop('_about',None)
# a place the map calls something else keeps that name (osm), so a tap or a search on the map still finds its dining entry
for pl in DIN['places']:
    o=pl.pop('osm');pl['xy']=map_xy(o)
    if o!=pl['name']: pl['osm']=o
PACK['dining']=DIN
# Version stamp: the app bundle built on GitHub says which test build it is; the website says "Website".
BUILD=('Test build %s, commit %s' % (os.environ['GITHUB_RUN_NUMBER'], os.environ.get('GITHUB_SHA','')[:7])) if '--local-libs' in sys.argv and os.environ.get('GITHUB_RUN_NUMBER') else ('App, local build' if '--local-libs' in sys.argv else 'Website')
ARR0=next(m for m in PACK['arrival']['modes'] if m['id']==PACK['arrival']['default'])
# arrival texts say when the doors open as {open}; the app fills in the visit date's hours, static pages the posted ones
ARR0={k:(v.replace('{open}',PACK['hours']['open']) if isinstance(v,str) else v) for k,v in ARR0.items()}
CDN_THREE='https://cdn.jsdelivr.net/npm/three@0.128.0/'
if '--local-libs' in sys.argv and CDN_THREE in t:
    t=t.replace(CDN_THREE,'vendor/three/')
t=t.replace("if(!fitted){fitAll();fitted=true}","if(!fitted){focus(S.step);fitted=true}")
data=open(source(PARKDIR,'data.txt'),encoding='utf-8').read()
# Place corrections from the park pack (places.json): official spellings for OSM typos (applied to the
# map data text) and park-listed places OSM has not mapped yet (PACK.approx, labelled approximate).
# country holidays (holidays/<code>.json, named by park.json "holidays"): one-day map touches, park seasons win
if isinstance(PACK.get('holidays'),str):
    HD=json.load(open('../holidays/%s.json'%PACK['holidays'],encoding='utf-8'))
    PACK['holidays']=[{k:h[k] for k in ('id','name','date','observed','style') if k in h} for h in HD['holidays']]
if os.path.exists(PARKDIR+'places.json'):
    PL=json.load(open(PARKDIR+'places.json',encoding='utf-8'))
    def _fix(line):
        f=line.split('|')
        if len(f)>1 and f[1] in PL.get('names',{}): f[1]=PL['names'][f[1]]
        return '|'.join(f)
    data='\n'.join(_fix(l) for l in data.split('\n'))
    PACK['approx']=[{k:a[k] for k in ('n','k','xy','where') if k in a} for a in PL.get('approx',[])]
    if PL.get('labels'): PACK['placeLabels']=PL['labels']
stops=json.load(open(source(PARKDIR,'stops.json'))); legs=json.load(open(source(PARKDIR,'legs.json')))
for l in legs: l['path']=[[round(p[0],1),round(p[1],1)] for p in l['path']]
W=lambda m: max(1,math.ceil(m/65))
STEPS=json.load(open(PARKDIR+'steps.json',encoding='utf-8'))['steps']
S=[(x['id'],x['time'],x['type'],x['badge'],x.get('title',ARR0['title']),x.get('short',ARR0['short']),x.get('desc',ARR0['desc'])) for x in STEPS]
CUES={x['id']:x.get('cue',ARR0['cue']) for x in STEPS}
steps=[]
for i,(sid,tm,ty,badge,title,short,desc) in enumerate(S):
    assert stops[i]['id']==sid
    if i==0: meta=ARR0['meta']; walk=ARR0['walk']
    else:
        m=legs[i-1]['m'];walk=W(m);meta=f'Walk about {walk} min · {m} m from stop {i-1}'
    # line-skip coverage comes from the park pack, not from the hand-made order
    a=next((x for x in PACK['attractions'] if x['id']==sid),None)
    if a and a.get('kind')=='ride' and PACK.get('lineSkip') and ty in ('ex','no'):
        ty='no' if a.get('lineSkip') is False else 'ex'
        badge=PACK['lineSkip'].get('noneBadge','No line skip') if ty=='no' else PACK['lineSkip'].get('badge',PACK['lineSkip']['name'].split()[-1])
    steps.append(dict(time=tm,type=ty,badge=badge,title=title,short=short,desc=desc,meta=meta,walk=walk,cue=CUES[sid]))
park=open(source(PARKDIR,'parking.txt'),encoding='utf-8').read().strip()
extra=open(source(PARKDIR,'extra.txt'),encoding='utf-8').read().strip()
out=t.replace('__EXTRA__',extra).replace('__PARK__',park).replace('__DATA__',data).replace('__STOPS__',json.dumps(stops,separators=(',',':'))).replace('__LEGS__',json.dumps(legs,separators=(',',':'))).replace('__STEPS__',json.dumps(steps,ensure_ascii=False)).replace('__BUILD__',BUILD).replace('__PARKS__',json.dumps(PARKS,ensure_ascii=False,separators=(',',':'))).replace('__LINKS__',json.dumps(LINKS,ensure_ascii=False,separators=(',',':'))).replace('__PACK__',json.dumps(PACK,ensure_ascii=False,separators=(',',':')))
# the interface typeface (Bricolage Grotesque, SIL OFL 1.1, src/fonts/), inlined so the app works offline
import base64
FONTS=''.join("@font-face{font-family:Bricolage;font-style:normal;font-display:swap;font-weight:%s;src:url(data:font/woff2;base64,%s) format('woff2')}"%(w,base64.b64encode(open('fonts/bricolage-grotesque-latin-%s-normal.woff2'%w,'rb').read()).decode()) for w in (400,600))
out=out.replace('/*__FONTS__*/',FONTS)
PAGES={}
for d in sorted(os.listdir('../parks')):
    f=os.path.join('../parks',d,'park.json')
    if os.path.isfile(f) and has_map(os.path.join('../parks',d)): q=json.load(open(f,encoding='utf-8'));PAGES[q['id']]=page_of(q)['html']
out=out.replace('__PAGES__',json.dumps(PAGES,separators=(',',':'))).replace('__ZONES__',json.dumps({p['id']:p['timeZone'] for p in PARKS if p['id'] in PAGES},separators=(',',':'))).replace('__PARK_ID__',PACK['id']).replace('__PARK_SHORT__',PACK.get('shortName',PACK['name'])).replace('__PARK_NAME__',PACK['name']).replace('__PARK_MODEL__',page_of(PACK)['model'])
open(OUT,'w',encoding='utf-8',newline='\n').write(out)   # the same bytes on Windows as on the build server
print('built',len(out))
