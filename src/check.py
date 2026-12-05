import json,math
from load import load
F,_=load()
B=[f for f in F if f['k']=='B' and len(f['p'])>2 and 'Portal' not in f['n'] and f['ly']!='2']
def inside(x,y,p):
    c=False
    for i in range(len(p)):
        a,b=p[i],p[i-1]
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]: c=not c
    return c
legs=json.load(open('legs.json'))
for li,l in enumerate(legs):
    p=l['path'];hits={}
    for (a,b) in zip(p,p[1:]):
        n=max(1,int(math.dist(a,b)//1.5))
        for k in range(n+1):
            x=a[0]+(b[0]-a[0])*k/n;y=a[1]+(b[1]-a[1])*k/n
            for bi,f in enumerate(B):
                if inside(x,y,f['p']): hits.setdefault((bi,f['n'] or f['k']),[]).append((round(x),round(y)))
    for (bi,n),pts in hits.items():
        print(f"leg {li+1} {l['frm']}->{l['to']}: {len(pts)*1.5:.0f} m inside '{n}' (#{bi}) e.g. {pts[0]}..{pts[-1]}")
