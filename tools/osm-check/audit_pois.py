"""Compare the map's places (src/data.txt points and named outlines) with OpenStreetMap's places from
tools/osm-check/pois.py (pois.json from the osm-check pre-release). Prints each OSM food, shop, toilet,
ride or service place with the distance to our point of the same name, MISSING ones, and ours not in OSM.
Run from the repo root: python3 tools/osm-check/audit_pois.py path/to/pois.json"""
import json,math,sys,collections
sys.path.insert(0,'src')
from load import load
feats,_=load('src/data.txt')
d=json.load(open(sys.argv[1] if len(sys.argv)>1 else 'out/pois.json'))['elements']
def cen(p): return (sum(a for a,b in p)/len(p), sum(b for a,b in p)/len(p))
def pts(x):
    if x['kind']=='node': return [x['xy']]
    if x['kind']=='way': return x['p']
    return [q for r in x['rings'] if r['role']!='inner' for q in r['p']]
ours=[(f['k'],f['n'],cen(f['p'])) for f in feats if f.get('n')]
P=[]
for ln in open('src/data.txt',encoding='utf-8'):
    if not ln.startswith('.'): continue
    f=ln.rstrip('\n').split('|'); k=f[0][1:]
    for q in f[-1].split():
        a,b=map(float,q.split(',')); P.append((k.rstrip('*'),f[1],(a,b)))
ours+= [('.'+k,n,c) for k,n,c in P if n]
K=('amenity','shop','tourism','attraction','leisure')
skip={'fountain','garden','parking','bicycle_parking','slipway','bus_station','taxi'}
rows=[]
for x in d:
    t=x['tags']
    if not any(k in t for k in K): continue
    if any(t.get(k) in skip for k in K): continue
    p=pts(x); 
    if not p: continue
    c=cen(p)
    if not(100<c[0]<900 and 150<c[1]<800): continue
    n=t.get('name','')
    tag=','.join(f'{k}={t[k]}' for k in K if k in t)
    m=[(k,math.hypot(oc[0]-c[0],oc[1]-c[1])) for k,on,oc in ours if n and on.lower()==n.lower()]
    if not n:
        if t.get('amenity')=='toilets':
            dd=min(math.hypot(a-c[0],b-c[1]) for k,_,(a,b) in P if k=='w'); s=f'nearest our WC {dd:.1f}m'
        else: s='unnamed'
    elif m: s='; '.join(f'{k} {dm:.1f}m' for k,dm in sorted(m,key=lambda z:z[1]))
    else: s='MISSING'
    rows.append(f"{x['id']:18} {n[:40]:40} {tag[:34]:34} ({c[0]:.0f},{c[1]:.0f}) {s}")
print('\n'.join(sorted(rows,key=lambda r:r[19:])))
print('\n== ours not in OSM')
on={x['tags'].get('name','').lower() for x in d}
for k,n,c in ours:
    if n.lower() not in on and k!='LAND': print(k,n,[round(v) for v in c])
print('\n== our WC points', [ (round(a),round(b)) for k,_,(a,b) in P if k=='w'])
print('our point kinds', collections.Counter(k for k,_,_ in P))
