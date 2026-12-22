import os
def source(park, name):
    """A park's map file. New parks keep theirs in the pack (map.txt, extra.txt, parking.txt, stops.json, legs.json);
    the first park's still sit in src/ (data.txt and the same names)."""
    p = os.path.join(park, 'map.txt' if name == 'data.txt' else name)
    if os.path.exists(p): return p
    if os.path.basename(os.path.normpath(park)) != 'epic-universe': raise SystemExit('%s has no %s' % (park, os.path.basename(p)))
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), name)
def load(path='data.txt'):
    feats=[];pts=[]
    for line in open(path,encoding='utf-8').read().split('\n'):
        k,n,h,ly,c=line.split('|')
        if k.endswith('*'):
            for s in c.split():
                x,y=map(int,s.split(',')); pts.append((k[1:-1],'',x,y))
            continue
        if k.startswith('.'):
            x,y=map(int,c.split(',')); pts.append((k[1:],n,x,y)); continue
        P=[];x=y=0
        for i,s in enumerate(c.split()):
            a,b=map(int,s.split(','))
            if i==0: x,y=a,b
            else: x+=a;y+=b
            P.append((x,y))
        feats.append(dict(k=k,n=n,h=h,ly=ly,p=P))
    return feats,pts
