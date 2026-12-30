# Walking lines between the park's stops (legs), on the mapped walkways.
#   python3 route.py [--park=<id>]     reads the pack's map data and stops.json, writes legs.json next to stops.json
import math,heapq,json,os,sys
from load import load,source
PARK=next((a.split('=',1)[1] for a in sys.argv[1:] if a.startswith('--park=')),'epic-universe')
PARKDIR='../parks/%s/'%PARK
DATA=source(PARKDIR,'data.txt');OUT=os.path.join(os.path.dirname(source(PARKDIR,'stops.json')),'legs.json')
RULES=json.load(open(PARKDIR+'route.json',encoding='utf-8')) if os.path.exists(PARKDIR+'route.json') else {}
F,P=load(DATA)
nodes={};adj={}
def nid(p):
    if p not in nodes: nodes[p]=len(nodes); adj[nodes[p]]=[]
    return nodes[p]
def edge(a,b,f=1.0):
    d=math.dist(a,b)*f; i,j=nid(a),nid(b)
    adj[i].append((j,d)); adj[j].append((i,d))
# pack solidGaps: the edge of a plaza and the short steps between walkways never go through a building's wall
SOLID=[]
if json.load(open(PARKDIR+'park.json',encoding='utf-8')).get('solidGaps'):
    SOLID=[(min(x for x,y in f['p']),min(y for x,y in f['p']),max(x for x,y in f['p']),max(y for x,y in f['p']),f['p']) for f in F if f['k']=='B' and len(f['p'])>2]
def walled(a,b):
    o=lambda p,q,r:(q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    for x0,y0,x1,y1,p in SOLID:
        if x1<min(a[0],b[0]) or x0>max(a[0],b[0]) or y1<min(a[1],b[1]) or y0>max(a[1],b[1]): continue
        for c,d in zip(p,p[1:]+p[:1]):
            if o(c,d,a)*o(c,d,b)<0 and o(a,b,c)*o(a,b,d)<0: return True
        for t in(.3,.7):   # also when it only touches a corner on its way in
            x,y=a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t
            if sum((c[1]>y)!=(d[1]>y) and x<(d[0]-c[0])*(y-c[1])/(d[1]-c[1])+c[0] for c,d in zip(p,p[1:]+p[:1]))%2: return True
    return False
for f in F:
    if f['k'] in('F','ST','FA'):
        p=f['p']
        for a,b in zip(p,p[1:]):
            # subdivide long segments so snapping works
            n=max(1,int(math.dist(a,b)//6))
            pts=[(round(a[0]+(b[0]-a[0])*t/n,1),round(a[1]+(b[1]-a[1])*t/n,1)) for t in range(n+1)]
            for u,v in zip(pts,pts[1:]):
                if f['k']!='FA' or not walled(u,v): edge(u,v)
# pack passages: the way through a building between two mapped walks that end at its walls (a gate hall, an open shop)
PASS=json.load(open(PARKDIR+'park.json',encoding='utf-8')).get('passages',[])
for p in PASS:
    for a,b in zip(p,p[1:]):
        n=max(1,math.ceil(math.dist(a,b)/6));q=[(round(a[0]+(b[0]-a[0])*t/n,1),round(a[1]+(b[1]-a[1])*t/n,1)) for t in range(n+1)]
        for u,v in zip(q,q[1:]): edge(u,v)
coords=list(nodes.keys())
# bridge small gaps between separate ways
import itertools
grid={}
for i,a in enumerate(coords): grid.setdefault((a[0]//9,a[1]//9),[]).append(i)
for i,a in enumerate(coords):
    gx,gy=a[0]//9,a[1]//9
    for j in sorted(j for dx in(-1,0,1) for dy in(-1,0,1) for j in grid.get((gx+dx,gy+dy),()) if j>i):
        d=math.dist(a,coords[j])
        if 0<d<9 and not walled(a,coords[j]): edge(a,coords[j],1.3)
# the walkways that join up; a square that only its own edge maps (no walkway into it) is a loose piece
seen=set();MAIN=[]
for s0 in adj:
    if s0 in seen: continue
    st=[s0];seen.add(s0);g=[s0]
    while st:
        for v,w in adj[st.pop()]:
            if v not in seen: seen.add(v);st.append(v);g.append(v)
    if len(g)>len(MAIN): MAIN=g
MAIN=[coords[i] for i in MAIN]
def near(pt):
    a=min(nodes,key=lambda q:math.dist(q,pt)); b=min(MAIN,key=lambda q:math.dist(q,pt))
    return b if math.dist(b,pt)<60 else a
def dij(s,t):
    s,t=nodes[s],nodes[t]; D={s:0};prev={};pq=[(0,s)]
    while pq:
        d,u=heapq.heappop(pq)
        if u==t: break
        if d>D[u]:continue
        for v,w in adj[u]:
            if d+w<D.get(v,1e18): D[v]=d+w;prev[v]=u;heapq.heappush(pq,(d+w,v))
    if t not in D: return None,None
    rev={v:k for k,v in nodes.items()};path=[];c=t
    while c!=s: path.append(rev[c]);c=prev[c]
    path.append(rev[s]);return path[::-1],D[t]
STOPS=json.load(open(source(PARKDIR,'stops.json')))
def seg(a,b):
    na,nb=near(a),near(b)
    path,d=dij(na,nb)
    if path is None or d>3*math.dist(a,b)+60: return [a,b],True
    return [a]+path+[b],False
legs=[]
for a,b in zip(STOPS,STOPS[1:]):
    pts=[tuple(a['xy'])]+[tuple(v) for v in b.get('via',[])]+[tuple(b['xy'])]
    full=[];flag=False
    for u,v in zip(pts,pts[1:]):
        p,f=seg(u,v);flag|=f
        full+=p if not full else p[1:]
    L=sum(math.dist(u,v) for u,v in zip(full,full[1:]))
    legs.append(dict(frm=a['id'],to=b['id'],path=full,m=round(L)))
    print(f"{a['id']:>10} -> {b['id']:<10} {L:6.0f} m {'(has unmapped straight part)' if flag else ''}")
json.dump(legs,open(OUT,'w'))
print('total',sum(l['m'] for l in legs))

# ---- post-processing: keep the line in front of storefronts and stop at ride doors
_F=F
BLDS=[f for f in _F if f['k']=='B' and len(f['p'])>2 and 'Portal' not in f['n'] and f['ly']!='2']
def _in(x,y,p):
    c=False
    for i in range(len(p)):
        a,b=p[i],p[i-1]
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]: c=not c
    return c
def onpass(x,y):
    for p in PASS:
        for a,b in zip(p,p[1:]):
            L2=(b[0]-a[0])**2+(b[1]-a[1])**2 or 1;t=max(0,min(1,((x-a[0])*(b[0]-a[0])+(y-a[1])*(b[1]-a[1]))/L2))
            if math.dist((x,y),(a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])))<2.5: return True
    return False
def inany(x,y): return any(_in(x,y,f['p']) for f in BLDS) and not onpass(x,y)
# 1) storefront stretches (the pack's route.json): nudge points out of a shop block
for r in RULES.get('nudge',[]):
    l=legs[r['leg']]['path'];x0,y0,x1,y1=r['box'];dx,dy=r['step']
    for i,(x,y) in enumerate(l):
        if x0<=x<=x1 and y0<=y<=y1:
            k=0
            while inany(x,y) and k<12: x+=dx; y+=dy; k+=1
            l[i]=(x+(r.get('more',0) if k else 0),y)
# 2) end each leg at the first building edge within the last 30 m (the ride or restaurant door)
for L in legs:
    p=L['path'];end=p[-1]
    if not inany(*end): continue
    # walk backwards to find where the line enters a building
    acc=0;cut=None
    for j in range(len(p)-1,0,-1):
        a,b=p[j-1],p[j];d=math.dist(a,b);n=max(1,int(d//0.5))
        for k in range(n,-1,-1):
            x=a[0]+(b[0]-a[0])*k/n;y=a[1]+(b[1]-a[1])*k/n
            if not inany(x,y): cut=(j,(x,y));break
        if cut: break
        acc+=d
        if acc>40: break
    if cut:
        j,pt=cut;L['path']=p[:j]+[pt];L['door']=[round(pt[0],1),round(pt[1],1)]
for L in legs: L['m']=round(sum(math.dist(u,v) for u,v in zip(L['path'],L['path'][1:])))
json.dump(legs,open(OUT,'w'))
print('post-processed', [ (L['to'],L['m'],L.get('door')) for L in legs])
# 3) final pass: push any remaining point that sits inside a building to the nearest open spot (within 7 m)
import itertools as _it
OFF=sorted([(dx/2,dy/2) for dx in range(-14,15) for dy in range(-14,15)],key=lambda o:o[0]**2+o[1]**2)
for L in legs:
    p=L['path'];q=[]
    for (a,b) in zip(p,p[1:]):
        n=max(1,int(math.dist(a,b)//0.7));q+= [(a[0]+(b[0]-a[0])*k/n,a[1]+(b[1]-a[1])*k/n) for k in range(n)]
    q.append(p[-1])
    out=[]
    for (x,y) in q:
        if inany(x,y):
            for ox,oy in OFF:
                if not inany(x+ox,y+oy): x,y=x+ox,y+oy;break
        out.append((round(x,1),round(y,1)))
    def dp(p,t):
        if len(p)<3: return p
        a,b=p[0],p[-1];L2=math.dist(a,b) or 1;m=0;ix=0
        for i in range(1,len(p)-1):
            d=abs((b[0]-a[0])*(a[1]-p[i][1])-(a[0]-p[i][0])*(b[1]-a[1]))/L2
            if d>m:m=d;ix=i
        return dp(p[:ix+1],t)[:-1]+dp(p[ix:],t) if m>t else [a,b]
    out=dp(out,0.35)
    L['path']=out;L['m']=round(sum(math.dist(u,v) for u,v in zip(out,out[1:])))
json.dump(legs,open(OUT,'w'))
print('final',[(L['to'],L['m']) for L in legs])
# 4) repair any corner-cut segments left after simplifying
for _ in range(3):
    for L in legs:
        p=L['path'];out=[p[0]]
        for a,b in zip(p,p[1:]):
            n=max(1,int(math.dist(a,b)//0.5))
            for k in range(1,n):
                x=a[0]+(b[0]-a[0])*k/n;y=a[1]+(b[1]-a[1])*k/n
                if inany(x,y):
                    for ox,oy in OFF:
                        if not inany(x+ox,y+oy): out.append((round(x+ox,1),round(y+oy,1)));break
                    break
            out.append(b)
        L['path']=out;L['m']=round(sum(math.dist(u,v) for u,v in zip(out,out[1:])))
json.dump(legs,open(OUT,'w'))
print('repaired')
