import json,math,os
import sys
ARGS=[a for a in sys.argv[1:] if not a.startswith('--')]
TPL=ARGS[0] if len(ARGS)>0 else 'template.html'
OUT=ARGS[1] if len(ARGS)>1 else 'index.html'
t=open(TPL,encoding='utf-8').read()
# --local-libs: load three.js from vendor/three/ next to the page instead of the CDN.
# Used for the mobile app build (apps/mobile/www), which must work offline.
# Shared, UI-free modules from src/core are inlined where the template asks for them.
t=t.replace('/*__AR_CORE__*/',open('core/arview.js',encoding='utf-8').read())
t=t.replace('/*__PLANNER_CORE__*/',open('core/planner.js',encoding='utf-8').read())
t=t.replace('/*__SETUP_CORE__*/',open('core/setup.js',encoding='utf-8').read())
t=t.replace('/*__VISITS_CORE__*/',open('core/visits.js',encoding='utf-8').read())
t=t.replace('/*__CROWD_CORE__*/',open('core/crowd.js',encoding='utf-8').read())
t=t.replace('/*__LIVE_CORE__*/',open('core/live.js',encoding='utf-8').read())
t=t.replace('/*__ALERTS_CORE__*/',open('core/alerts.js',encoding='utf-8').read())
t=t.replace('/*__SHARE_CORE__*/',open('core/share.js',encoding='utf-8').read())
t=t.replace('/*__NAMES_CORE__*/',open('core/names.js',encoding='utf-8').read())
t=t.replace('/*__UNITS_CORE__*/',open('core/units.js',encoding='utf-8').read())
t=t.replace('/*__SUN_CORE__*/',open('core/sun.js',encoding='utf-8').read())
t=t.replace('/*__ICON_CORE__*/',open('core/icons.js',encoding='utf-8').read())
t=t.replace('/*__MARK_CORE__*/',open('core/markers.js',encoding='utf-8').read())
t=t.replace('/*__ARLOOK_CORE__*/',open('core/arlooks.js',encoding='utf-8').read())
t=t.replace('/*__SKY_CORE__*/',open('core/sky.js',encoding='utf-8').read())
t=t.replace('/*__TRACK_CORE__*/',open('core/track.js',encoding='utf-8').read())
t=t.replace('/*__FOLLOW_CORE__*/',open('core/follow.js',encoding='utf-8').read())
# Park data pack: metadata + attractions, merged into one object for the app (minus the _about notes).
PARKDIR='../parks/epic-universe/'
PACK=json.load(open(PARKDIR+'park.json',encoding='utf-8'))
PACK['attractions']=json.load(open(PARKDIR+'attractions.json',encoding='utf-8'))['attractions']
PACK.pop('_about',None)
# doors and entrances from OpenStreetMap (tools/osm-check/entrances.py), when the park has them
if os.path.exists(PARKDIR+'doors.json'):PACK['doors']=json.load(open(PARKDIR+'doors.json',encoding='utf-8'))['doors']
# simple illustrative entrance looks (generic shapes; spots estimated unless at an OSM door)
if os.path.exists(PARKDIR+'looks.json'):PACK['looks']=json.load(open(PARKDIR+'looks.json',encoding='utf-8'))['looks']
# parking detail from OpenStreetMap (tools/osm-check/make_parking.py), when the park has it
if os.path.exists(PARKDIR+'parking.json'):PACK['parking']={k:v for k,v in json.load(open(PARKDIR+'parking.json',encoding='utf-8')).items() if k!='_about'}
# Park catalog for the home calendar: every park pack in parks/, with just what the calendar shows.
# Only the pack loaded above has its map in this page; the others are listed as coming later.
PARKS=[]
for d in sorted(os.listdir('../parks')):
    f=os.path.join('../parks',d,'park.json')
    if not os.path.isfile(f): continue
    pk=json.load(open(f,encoding='utf-8'))
    ic={k:v for k,v in (pk.get('icon') or {}).items() if not k.startswith('_')}
    PARKS.append(dict(id=pk['id'],name=pk['name'],short=pk.get('shortName',pk['name']),place=pk.get('place',''),icon=ic,timeZone=pk['timeZone'],map=pk['id']==PACK['id']))
# 3D model settings the app needs (estimated building heights, for labels on top of the model)
if os.path.exists(PARKDIR+'model.json'):
    MD=json.load(open(PARKDIR+'model.json',encoding='utf-8'));PACK['model']={k:MD[k] for k in ('heights','defaultHeights') if k in MD};PACK['model']['trees']={k:v['trees'] for k,v in (MD.get('lands') or {}).items() if v.get('trees')};PACK['model']['lowWalls']={k:v['lowWall'] for k,v in (MD.get('lands') or {}).items() if v.get('lowWall')};PR=json.load(open(PARKDIR+'props.json',encoding='utf-8')) if os.path.exists(PARKDIR+'props.json') else {};PACK['model']['statues']=[q['at'] for q in (MD.get('statues') or {}).get('list',[])]+[q['at'] for q in PR.get('props',[]) if q.get('artwork')];PACK['model']['ghostFirst']=(MD.get('ghost') or {}).get('firstPoints',[])
# Dining: each place is located by its name in the OpenStreetMap-derived map data (a building's
# centre or a point), never by hand. The build stops if a name is missing from the map data.
def map_xy(name):
    for line in open('data.txt',encoding='utf-8'):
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
    raise SystemExit('dining.json: "%s" is not in the map data (src/data.txt)'%name)
DIN=json.load(open(PARKDIR+'dining.json',encoding='utf-8'));DIN.pop('_about',None)
for pl in DIN['places']: pl['xy']=map_xy(pl.pop('osm'))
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
data=open('data.txt',encoding='utf-8').read()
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
stops=json.load(open('stops.json')); legs=json.load(open('legs.json'))
for l in legs: l['path']=[[round(p[0],1),round(p[1],1)] for p in l['path']]
W=lambda m: max(1,math.ceil(m/65))
S=[
("start","9:00 AM","go","Arrive",ARR0['title'],ARR0['short'],ARR0['desc']),
("drr","10:00 AM","no","No Express","Dragon Racer's Rally","Dragon Racer's Rally","At opening: through the Chronos gate, past the Luna statue, keep RIGHT through Celestial Park, take the first portal on the right into Isle of Berk, then go LEFT. Regular line. 48 in minimum. Free cubbies for bags."),
("wing","10:45 AM","ex","Express","Hiccup's Wing Gliders","Wing Gliders","Right next door, deeper along Berk's left side. The queue area is by Hiccup's workshop. Lockers at the ride."),
("fyre","11:05 AM","ex","Express","Fyre Drill","Fyre Drill","Down Berk's lagoon path. Water-cannon boats: expect to get wet."),
("show1","11:25 AM","show","Show","The Untrainable Dragon","Untrainable Dragon","Theater on Berk's right side, near the portal path. Check today's show times in the Universal app."),
("ministry","12:15 PM","ex","Express","Harry Potter and the Battle at the Ministry","Battle at the Ministry","Back out through the Berk portal, right along Celestial Park past Meteor Astropub, then the Paris street portal into Ministry of Magic."),
("cirque","1:00 PM","show","Show","Le Cirque Arcanus","Le Cirque Arcanus","A few steps away in the same Paris street. Check show times in the app."),
("lunch","1:45 PM","food","Lunch","Lunch (Pizza Moon is closest to your next ride)","Lunch","Back through the Ministry portal and around the west side of the Cosmos Fountain. Pizza Moon sits right by the Super Nintendo World warp pipe. Any spot works; the map's Food button shows them all."),
("mario","2:30 PM","ex","Express","Mario Kart: Bowser's Challenge","Mario Kart","Through the green warp pipe into Super Nintendo World. Bowser's castle is the big building. Path inside is approximate."),
("mine","3:00 PM","ex","Express","Mine-Cart Madness","Mine-Cart Madness","In Donkey Kong Country, at the back of Super Nintendo World."),
("yoshi","3:30 PM","ex","Express","Yoshi's Adventure","Yoshi's Adventure","Back toward the land's center."),
("monsters","4:15 PM","ex","Express","Monsters Unchained: The Frankenstein Experiment","Monsters Unchained","Out the warp pipe, left around Celestial Park to the Dark Universe gate, then through Darkmoor village. Lockers at the ride."),
("werewolf","5:00 PM","ex","Express","Curse of the Werewolf","Curse of the Werewolf","A short walk within Dark Universe."),
("stardust","5:45 PM","ex","Express","Stardust Racers","Stardust Racers","Back through the Dark Universe gate, around the north side of the Cosmos Fountain. The entrance is by Meteor Astropub. Lockers are required: loose items go in them."),
("carousel","6:15 PM","ex","Express","Constellation Carousel","Carousel","Down to the domed carousel on the lake island. After this: re-rides, character meets, shopping and the nighttime show. Check the app for its time.")]
CUES={'start': ARR0['cue'], 'drr': "Two tall dragon-riding trainer arms that lift riders up to about 67 feet, on Berk's left side after the rock portal.", 'wing': "The family coaster's queue area by Hiccup's workshop, just past Dragon Racer's Rally.", 'fyre': "Boats on Berk's lagoon with water cannons.", 'show1': "The large theater building on Berk's right side, along the lagoon path.", 'ministry': 'Go through the Paris street portal, then follow the signs for the Ministry ride.', 'cirque': 'The circus theater in the same Paris street area.', 'lunch': 'Pizza Moon, right beside the green warp pipe into Super Nintendo World.', 'mario': "Bowser's castle, the biggest building in Super Nintendo World.", 'mine': 'Donkey Kong Country, at the back of Super Nintendo World.', 'yoshi': "Yoshi's ride, toward the middle of Super Nintendo World.", 'monsters': 'Darkmoor village past the Dark Universe gate. Lockers are at the entrance.', 'werewolf': "The coaster inside Dark Universe's village.", 'stardust': 'Meteor Astropub, which sits just outside the entrance, with the giant coaster tracks overhead.', 'carousel': 'The domed carousel on the island in the lake.'}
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
park=open('parking.txt',encoding='utf-8').read().strip()
extra=open('extra.txt',encoding='utf-8').read().strip()
out=t.replace('__EXTRA__',extra).replace('__PARK__',park).replace('__DATA__',data).replace('__STOPS__',json.dumps(stops,separators=(',',':'))).replace('__LEGS__',json.dumps(legs,separators=(',',':'))).replace('__STEPS__',json.dumps(steps,ensure_ascii=False)).replace('__BUILD__',BUILD).replace('__PARKS__',json.dumps(PARKS,ensure_ascii=False,separators=(',',':'))).replace('__PACK__',json.dumps(PACK,ensure_ascii=False,separators=(',',':')))
# the interface typeface (Bricolage Grotesque, SIL OFL 1.1, src/fonts/), inlined so the app works offline
import base64
FONTS=''.join("@font-face{font-family:Bricolage;font-style:normal;font-display:swap;font-weight:%s;src:url(data:font/woff2;base64,%s) format('woff2')}"%(w,base64.b64encode(open('fonts/bricolage-grotesque-latin-%s-normal.woff2'%w,'rb').read()).decode()) for w in (400,600))
out=out.replace('/*__FONTS__*/',FONTS)
open(OUT,'w',encoding='utf-8').write(out)
print('built',len(out))
