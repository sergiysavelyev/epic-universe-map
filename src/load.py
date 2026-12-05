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
