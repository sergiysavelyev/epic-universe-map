import math, sys
import numpy as np

def mix(c1,c2,t):
    t=max(0,min(1,t)); a=[int(c1[i:i+2],16) for i in (1,3,5)]; b=[int(c2[i:i+2],16) for i in (1,3,5)]
    return '#%02x%02x%02x'%tuple(round(a[i]+(b[i]-a[i])*t) for i in range(3))

def track(R=1.0, W=0.55, Lin=1.6, Lout=1.6, n=360, tear=0.18):
    """Centerline samples (pos, T, N, B) for lead-in, vertical loop with lateral drift, lead-out."""
    S=[]
    nin=int(32*Lin)
    for i in range(nin):
        x=-Lin+Lin*i/nin; S.append(((x,0,0),(0,1,0)))
    for i in range(n):
        th=2*math.pi*i/n
        r=R*(1-tear*math.sin(th/2)**2)   # slightly tighter at the top (teardrop)
        # centre of curvature approx (0,R,z)
        p=(r*math.sin(th), R-(r*math.cos(th)) if False else R - r*math.cos(th) - (R-r)*0, W*(th/(2*math.pi)))
        p=(r*math.sin(th), R - r*math.cos(th) - (R-r), W*th/(2*math.pi))
        N=(-math.sin(th), math.cos(th), 0)
        S.append((p,N))
    nout=int(32*Lout)
    for i in range(nout+1):
        x=Lout*i/nout; S.append(((x,0,W),(0,1,0)))
    P=np.array([s[0] for s in S],float); N=np.array([s[1] for s in S],float)
    T=np.gradient(P,axis=0); T/=np.linalg.norm(T,axis=1)[:,None]
    B=np.cross(T,N); B/=np.linalg.norm(B,axis=1)[:,None]
    N=np.cross(B,T)
    return P,T,N,B

def render(cfg):
    P,T,N,B=cfg['path']() if 'path' in cfg else track(**cfg.get('track',{}))
    yaw=math.radians(cfg['yaw']); pitch=math.radians(cfg['pitch'])
    Ry=np.array([[math.cos(yaw),0,math.sin(yaw)],[0,1,0],[-math.sin(yaw),0,math.cos(yaw)]])
    Rx=np.array([[1,0,0],[0,math.cos(pitch),-math.sin(pitch)],[0,math.sin(pitch),math.cos(pitch)]])
    M=Rx@Ry
    V=np.array([0,0,1.0])                      # toward camera in view space
    L=np.array(cfg['light']); L=L/np.linalg.norm(L)
    w=cfg['w']; h=cfg['h']; rw=cfg['rw']
    faces=[]
    def proj(p): q=M@p; return q
    n=len(P)
    # cross-section corners in (b, nrm) coords: running surface at nrm=0 facing +N
    def corner(i,b,nn): return P[i]+B[i]*b+N[i]*nn
    strips=[('railL',-w/2,-w/2+rw),('bed',-w/2+rw,w/2-rw),('railR',w/2-rw,w/2)]
    tie_every=cfg.get('tie',10)
    for i in range(n-1):
        j=i+1
        quads=[]
        for name,b0,b1 in strips:
            col='top' if name!='bed' else ('tie' if (i//(tie_every//2))%2==0 else 'bed')
            quads.append((col,[corner(i,b0,0),corner(i,b1,0),corner(j,b1,0),corner(j,b0,0)],(N[i]+N[j])/2))
        quads.append(('under',[corner(i,-w/2,-h),corner(i,w/2,-h),corner(j,w/2,-h),corner(j,-w/2,-h)],-(N[i]+N[j])/2))
        quads.append(('side',[corner(i,-w/2,0),corner(i,-w/2,-h),corner(j,-w/2,-h),corner(j,-w/2,0)],-(B[i]+B[j])/2))
        quads.append(('side',[corner(i,w/2,0),corner(i,w/2,-h),corner(j,w/2,-h),corner(j,w/2,0)],(B[i]+B[j])/2))
        for col,pts,nrm in quads:
            nv=M@nrm
            if nv[2]<=0.0: continue
            q=[M@p for p in pts]
            depth=sum(p[2] for p in q)/4
            shade=max(0,float((M@nrm)@ (M@L)))
            faces.append((depth,col,q,shade))
    # car: a box riding on the running surface at parameter index ci
    cars=cfg.get('car'); cars=[] if cars is None else (cars if isinstance(cars,(list,tuple)) else [cars])
    for car in cars:
        ci=int(car*(n-1)); cl=cfg.get('carlen',0.28); cw=w*0.95; chh=cfg.get('carh',0.16)
        c=P[ci]; t=T[ci]; nn=N[ci]; b=B[ci]
        def C(a,bb,hh): return c+t*a+b*bb+nn*hh
        lo,hi=0.02,0.02+chh
        box=[('cartop',[C(-cl/2,-cw/2,hi),C(cl/2,-cw/2,hi),C(cl/2,cw/2,hi),C(-cl/2,cw/2,hi)],nn),
             ('carside',[C(-cl/2,-cw/2,lo),C(cl/2,-cw/2,lo),C(cl/2,-cw/2,hi),C(-cl/2,-cw/2,hi)],-b),
             ('carside',[C(-cl/2,cw/2,lo),C(cl/2,cw/2,lo),C(cl/2,cw/2,hi),C(-cl/2,cw/2,hi)],b),
             ('carfront',[C(cl/2,-cw/2,lo),C(cl/2,cw/2,lo),C(cl/2,cw/2,hi),C(cl/2,-cw/2,hi)],t),
             ('carfront',[C(-cl/2,-cw/2,lo),C(-cl/2,cw/2,lo),C(-cl/2,cw/2,hi),C(-cl/2,-cw/2,hi)],-t)]
        m=cfg.get('seatm',0.06)
        box.append(('seat',[C(-cl/2+m,-cw/2+m,hi+0.002),C(cl/2-m*2.2,-cw/2+m,hi+0.002),C(cl/2-m*2.2,cw/2-m,hi+0.002),C(-cl/2+m,cw/2-m,hi+0.002)],nn))
        for col,pts,nrm in box:
            nv=M@nrm
            if nv[2]<=0: continue
            q=[M@p for p in pts]; depth=sum(p[2] for p in q)/4+(0.08 if col=='seat' else 0.05)
            faces.append((depth,col,q,max(0,float(nv@(M@L)))))
    tr=cfg.get('train')
    if tr:
        i0=int(tr[0]*(n-1)); i1=int(tr[1]*(n-1)); cw=w*0.86; lo,hi=0.03,cfg.get('carh',0.16); rim=cw*0.16
        rows=cfg.get('rows',6)
        def Cq(i,b,hh): return P[i]+B[i]*b+N[i]*hh
        for i in range(i0,i1):
            j=i+1
            k=(i-i0)*rows//max(1,(i1-i0)); seatcol='seat' if ((i-i0)*rows*2//max(1,(i1-i0)))%2==0 else 'cartop'
            fq=[('cartop',[Cq(i,-cw/2,hi),Cq(i,-cw/2+rim,hi),Cq(j,-cw/2+rim,hi),Cq(j,-cw/2,hi)],N[i]),
                (seatcol,[Cq(i,-cw/2+rim,hi),Cq(i,cw/2-rim,hi),Cq(j,cw/2-rim,hi),Cq(j,-cw/2+rim,hi)],N[i]),
                ('cartop',[Cq(i,cw/2-rim,hi),Cq(i,cw/2,hi),Cq(j,cw/2,hi),Cq(j,cw/2-rim,hi)],N[i]),
                ('carside',[Cq(i,-cw/2,lo),Cq(i,-cw/2,hi),Cq(j,-cw/2,hi),Cq(j,-cw/2,lo)],-B[i]),
                ('carside',[Cq(i,cw/2,lo),Cq(i,cw/2,hi),Cq(j,cw/2,hi),Cq(j,cw/2,lo)],B[i])]
            for col,pts,nrm in fq:
                nv=M@nrm
                if nv[2]<=0: continue
                q=[M@p for p in pts]; faces.append((sum(p[2] for p in q)/4+0.04,col,q,max(0,float(nv@(M@L)))))
        for idx,sg in ((i0,-1),(i1,1)):
            pts=[Cq(idx,-cw/2,lo),Cq(idx,cw/2,lo),Cq(idx,cw/2,hi),Cq(idx,-cw/2,hi)]; nrm=T[idx]*sg; nv=M@nrm
            if nv[2]>0:
                q=[M@p for p in pts]; faces.append((sum(p[2] for p in q)/4+0.045,'carfront',q,max(0,float(nv@(M@L)))))
    faces.sort(key=lambda f:f[0])
    # fit to box
    allp=np.array([p for f in faces for p in f[2]])
    xmin,ymin=allp[:,0].min(),allp[:,1].min(); xmax,ymax=allp[:,0].max(),allp[:,1].max()
    size=cfg['size']; cx,cy=cfg.get('center',(512,512))
    s=size/max(xmax-xmin,ymax-ymin)
    ox=cx-(xmin+xmax)/2*s; oy=cy+(ymin+ymax)/2*s
    if 'k' in cfg:
        s=cfg['k']; o=M@np.array(cfg.get('anchor',(0,1.0,0.45)),float)
        ox=cx-o[0]*s; oy=cy+o[1]*s
    pal=cfg['pal']
    out=[]
    for depth,col,q,shade in faces:
        lo,hi=pal[col]
        c=mix(lo,hi,shade)
        d='M'+' L'.join('%.1f %.1f'%(p[0]*s+ox, -p[1]*s+oy) for p in q)+'Z'
        out.append(f'<path d="{d}" fill="{c}" stroke="{c}" stroke-width="1.6" stroke-linejoin="round"/>')
    return '\n'.join(out), (xmin*s+ox, xmax*s+ox, -ymax*s+oy, -ymin*s+oy)


def frame(P,N):
    P=np.array(P,float); N=np.array(N,float)
    T=np.gradient(P,axis=0); T/=np.linalg.norm(T,axis=1)[:,None]
    B=np.cross(T,N); B/=np.linalg.norm(B,axis=1)[:,None]
    N=np.cross(B,T)
    return P,T,N,B

def hill(Hh=1.6, x0=-0.2, up=0.75, down=0.55, x1=-2.2, x2=2.2, n=420, bump=0.0):
    """Side profile: flat, lift hill up to a crest, steeper drop, flat."""
    xs=np.linspace(x1,x2,n)
    def y(x):
        s=up if x<x0 else down
        return Hh*math.exp(-((x-x0)/s)**2)
    P=[(x,y(x),0) for x in xs]
    N=[]
    for i,x in enumerate(xs):
        e=1e-3; dy=(y(x+e)-y(x-e))/(2*e)
        v=np.array([-dy,1,0]); N.append(v/np.linalg.norm(v))
    return frame(P,N)
