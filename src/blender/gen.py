import bpy,bmesh,math,sys,os,random
sys.path.insert(0,'..')
from load import load
F,PTS=load('../data.txt')
CX,CY=520,500
R=random.Random(3)
def B(x,y): return (x-CX,-(y-CY))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
# ---------- materials
MATS={}
def mat(name,tex=None,color=(1,1,1,1),rough=0.85,metal=0.0,alpha=None):
    if name in MATS: return MATS[name]
    m=bpy.data.materials.new(name);m.use_nodes=True
    nt=m.node_tree;bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
    bs.inputs['Base Color'].default_value=color
    if tex:
        im=bpy.data.images.load(os.path.abspath(f'tex/{tex}.jpg'));im.pack()
        tn=nt.nodes.new('ShaderNodeTexImage');tn.image=im
        nt.links.new(tn.outputs['Color'],bs.inputs['Base Color'])
    MATS[name]=m;return m
WALL={'Park':'wall_celestial','Berk':'wall_berk','Universe':'wall_dark','World':'wall_snw','Magic':'wall_ministry','':'wall_generic'}
ROOF={'Park':'roof_teal','Berk':'roof_wood','Universe':'roof_slate','World':'roof_blue','Magic':'roof_zinc','':'roof_flat'}
for k,v in WALL.items(): mat('wall_'+(k or 'none'),v)
for k,v in ROOF.items(): mat('roof_'+(k or 'none'),v,rough=0.7 if k!='Magic' else 0.5,metal=0.0)
mat('roof_flatgrey','roof_flat');mat('gold','gold',rough=0.35,metal=0.6)
for g in ['pave','grass','rock','ground']: mat(g,g,rough=0.95)
mat('water',None,(0.25,0.55,0.78,1),rough=0.1);mat('canopy',None,(0.96,0.93,0.86,1),rough=0.8)
mat('dome','roof_teal',rough=0.4,metal=0.3);mat('post',None,(0.35,0.33,0.30,1),rough=0.6,metal=0.4)
mat('bridge','pave',rough=0.9);mat('play',None,(0.95,0.62,0.78,1))
mat('trunk',None,(0.36,0.25,0.16,1));mat('leaf',None,(1,1,1,1),rough=0.9);mat('lamp',None,(0.15,0.15,0.16,1),rough=0.4,metal=0.7);mat('bulb',None,(1,0.92,0.65,1))
# ---------- helpers
def inside(x,y,p):
    c=False
    for i in range(len(p)):
        a,b=p[i],p[i-1]
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]: c=not c
    return c
LANDS=[f for f in F if f['k']=='LAND']
def landkey(x,y):
    for l in LANDS:
        if inside(x,y,l['p']): return l['n'].split(' ')[-1]
    return ''
def area(p): return abs(sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(len(p))))/2
def clean(p):
    q=[]
    for v in p:
        if not q or math.dist(q[-1],v)>0.3: q.append(tuple(v))
    if len(q)>2 and math.dist(q[0],q[-1])<0.3: q.pop()
    return q
def ccw(p):
    s=sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(len(p)))
    return p if s>0 else p[::-1]
def newobj(name,bm,mats,props=None,col=None):
    if not bm.loops.layers.color:
        cl=bm.loops.layers.color.new('Col')
        for fc in bm.faces:
            for lp in fc.loops: lp[cl]=(1,1,1,1)
    if not bm.loops.layers.uv:
        ul=bm.loops.layers.uv.new('UVMap')
        for fc in bm.faces:
            for lp in fc.loops: lp[ul].uv=(lp.vert.co.x/8,lp.vert.co.y/8)
    me=bpy.data.meshes.new(name);bm.to_mesh(me);bm.free()
    if me.color_attributes:
        me.color_attributes.active_color=me.color_attributes[0]
        me.color_attributes.render_color_index=0
    for m in mats: me.materials.append(m)
    ob=bpy.data.objects.new(name,me);(col or scene.collection).objects.link(ob)
    if props:
        for k,v in props.items(): ob[k]=v
    return ob
def colls(n):
    c=bpy.data.collections.new(n);scene.collection.children.link(c);return c
CB=colls('Buildings');CG=colls('Ground');CP=colls('Props')
HT={'Harry Potter and the Battle at the Ministry':30,'Le Cirque Arcanus':20,'Le Cirque Arcanus Tent':14,'Mario Kart: Bowser’s Challenge':26,'Mine-Cart Madness':12,'Monsters Unchained: The Frankenstein Experiment':24,'The Untrainable Dragon':18,'Universal Helios Grand Hotel':45,'Mead Hall':14,'Chronos Portal':36,'How To Train Your Dragon: Isle of Berk Portal':14,'Dark Universe Portal':14,'Super Nintendo World Portal':12,'The Wizarding World of Harry Potter: Ministry of Magic Portal':14,'Stardust Racers':10,"Hiccup's Wing Gliders":8,'Fyre Drill':6,'Curse of the Werewolf':8}
def set_ao(bm,lay,top_z):
    for f in bm.faces:
        for l in f.loops:
            z=l.vert.co.z
            k=0.52+0.48*min(1.0,max(0.0,z)/4.5)
            l[lay]=(k,k,k,1.0)
# ---------- building with walls, roof, UVs and contact shading
def building(idx,f,ghost=False,force_flat=False):
    p=clean(f['p'])
    if len(p)<3: return
    a=area(p);cx=sum(v[0] for v in p)/len(p);cy=sum(v[1] for v in p)/len(p)
    L=landkey(cx,cy);name=f['n']
    h=HT.get(name) or (4 if a<40 else 7 if a<300 else 10 if a<1500 else 14)
    pts=ccw([B(*v) for v in p])
    bm=bmesh.new();uv=bm.loops.layers.uv.new('UVMap');col=bm.loops.layers.color.new('Col')
    levels=[0.0,1.2,3.0,h] if h>3.5 else [0.0,1.2,h]
    if name=='Chronos Portal': levels=[0.0,1.2,3.0,12,24,h]
    vg=[[bm.verts.new((x,y,z)) for (x,y) in pts] for z in levels]
    n=len(pts);perim=[0.0]
    for i in range(n): perim.append(perim[-1]+math.dist(pts[i],pts[(i+1)%n]))
    for li in range(len(levels)-1):
        for i in range(n):
            j=(i+1)%n
            try: fc=bm.faces.new((vg[li][i],vg[li][j],vg[li+1][j],vg[li+1][i]))
            except ValueError: continue
            fc.material_index=0;fc.smooth=False
            u0,u1=perim[i]/8.0,perim[i+1]/8.0
            for lp in fc.loops:
                vv=lp.vert;uu=u0 if (vv is vg[li][i] or vv is vg[li+1][i]) else u1
                lp[uv].uv=(uu,vv.co.z/8.0)
    try: top=bm.faces.new(vg[-1])
    except ValueError: top=None
    if top:
        top.material_index=1
        style='flat'
        if L in('Berk','Universe') and a<2500: style='hip'
        elif L=='Magic' and a<4000: style='mansard'
        elif L=='Park' and a<1800: style='lowhip'
        sq=math.sqrt(a)
        def hull(ps):
            ps=sorted(set(ps))
            if len(ps)<3: return ps
            def cr(o,a2,b2): return (a2[0]-o[0])*(b2[1]-o[1])-(a2[1]-o[1])*(b2[0]-o[0])
            lo=[];up=[]
            for q in ps:
                while len(lo)>=2 and cr(lo[-2],lo[-1],q)<=0: lo.pop()
                lo.append(q)
            for q in reversed(ps):
                while len(up)>=2 and cr(up[-2],up[-1],q)<=0: up.pop()
                up.append(q)
            return lo[:-1]+up[:-1]
        conv=a/max(1e-6,area(hull([tuple(v) for v in p])))
        if force_flat: style='flat'
        if conv<0.78 and style!='flat': style='flat'
        elif conv<0.93 and style in('hip','lowhip'): sq*=0.55
        bm.normal_update()
        try:
            if style=='hip':
                r=bmesh.ops.inset_region(bm,faces=[top],thickness=min(5.0,0.28*sq),depth=min(5.0,0.32*sq),use_even_offset=True)
            elif style=='mansard':
                r=bmesh.ops.inset_region(bm,faces=[top],thickness=min(1.6,0.12*sq),depth=3.0,use_even_offset=True)
            elif style=='lowhip':
                r=bmesh.ops.inset_region(bm,faces=[top],thickness=min(2.5,0.18*sq),depth=1.6,use_even_offset=True)
            else:
                r=bmesh.ops.inset_region(bm,faces=[top],thickness=min(0.6,0.08*sq),depth=0.0,use_even_offset=True)
                bmesh.ops.translate(bm,verts=list({v for f2 in [top] for v in f2.verts}),vec=(0,0,-0.6))
            for f2 in r['faces']: f2.material_index=1
            if style!='flat':
                bm.normal_update()
                ok=top.normal.z>0.3 and all(inside(v.co.x,v.co.y,pts) for v in top.verts) and all(f2.normal.z>-0.05 for f2 in r['faces'])
                if ok:
                    # inner ring must not self-intersect: its area must be positive and smaller than the footprint
                    inner=[(v.co.x,v.co.y) for v in top.verts]
                    sa=sum(inner[i-1][0]*inner[i][1]-inner[i][0]*inner[i-1][1] for i in range(len(inner)))/2
                    ok=0<sa<a
                if not ok:
                    bm.free();return building(idx,f,ghost,True)
        except Exception as e:
            if not force_flat:
                bm.free();return building(idx,f,ghost,True)
        for f2 in bm.faces:
            if f2.material_index==1:
                for lp in f2.loops: lp[uv].uv=(lp.vert.co.x/8.0,lp.vert.co.y/8.0)
    set_ao(bm,col,h)
    wm=MATS['gold'] if name=='Chronos Portal' else MATS['wall_'+(L or 'none')]
    rm=MATS['gold'] if name=='Chronos Portal' else (MATS['roof_flatgrey'] if (L in('','World') and a>2500) else MATS['roof_'+(L or 'none')])
    ob=newobj(f'B{idx:03d}',bm,[wm,rm],{'bid':idx,'nm':name,'land':L,'h':h,'ghost':1 if ghost else 0},CB)
    if name=='Chronos Portal':
        # spire
        bm2=bmesh.new();bmesh.ops.create_cone(bm2,cap_ends=True,segments=8,radius1=3.2,radius2=0.2,depth=10)
        for v in bm2.verts: v.co.z+=h+5;v.co.x+=sum(q[0] for q in pts)/n;v.co.y+=sum(q[1] for q in pts)/n
        newobj('B_spire',bm2,[MATS['gold']],{'nm':'Chronos spire'},CB)
    return ob
def gate(idx,f):
    # walk-through portal: two pillars + lintel over the footprint
    p=ccw([B(*v) for v in clean(f['p'])]);h=HT.get(f['n'],12)
    bm=bmesh.new();uv=bm.loops.layers.uv.new('UVMap');col=bm.loops.layers.color.new('Col')
    lo=6.0
    vb=[bm.verts.new((x,y,lo)) for x,y in p];vt=[bm.verts.new((x,y,h)) for x,y in p]
    n=len(p)
    for i in range(n):
        j=(i+1)%n
        try: fc=bm.faces.new((vb[i],vb[j],vt[j],vt[i]));fc.material_index=0
        except ValueError: pass
    try: bm.faces.new(vt).material_index=1
    except ValueError: pass
    try: bm.faces.new(vb[::-1]).material_index=0
    except ValueError: pass
    # pillars at the two farthest-apart footprint points
    best=(0,0,1)
    for i in range(n):
        for j in range(i+1,n):
            d=math.dist(p[i],p[j])
            if d>best[0]: best=(d,i,j)
    for k in (best[1],best[2]):
        cx,cy=p[k];cx2=sum(q[0] for q in p)/n;cy2=sum(q[1] for q in p)/n
        cx=cx+(cx2-cx)*0.18;cy=cy+(cy2-cy)*0.18
        r=bmesh.ops.create_cube(bm,size=1.0)
        for v in r['verts']: v.co.x=cx+v.co.x*2.2;v.co.y=cy+v.co.y*2.2;v.co.z=(v.co.z+0.5)*lo
    for fc in bm.faces:
        for lp in fc.loops: lp[uv].uv=((lp.vert.co.x+lp.vert.co.y)/8.0,lp.vert.co.z/8.0)
    set_ao(bm,col,h)
    L=landkey(*f['p'][0])
    newobj(f'B{idx:03d}',bm,[MATS['wall_'+(L or 'none')],MATS['roof_'+(L or 'none')]],{'bid':idx,'nm':f['n'],'land':L,'h':h,'ghost':1},CB)

blds=[f for f in F if f['k']=='B' and len(f['p'])>2]
for idx,f in enumerate(blds):
    ghost=('Portal' in f['n'] and f['n']!='Chronos Portal') or (f['p'][0]==(467,309)) or (f['ly']=='2' and not f['n'])
    if ghost and 'Portal' in f['n']: gate(idx,f)
    else: building(idx,f,ghost)
# ---------- ground layers (merged per material)
def flat_polys(name,polys,z,m,uvscale=8.0,c=CG,extrude=0.0,tint=None):
    bm=bmesh.new();uv=bm.loops.layers.uv.new('UVMap');col=bm.loops.layers.color.new('Col')
    for p in polys:
        p=clean(p)
        if len(p)<3: continue
        q=ccw([B(*v) for v in p])
        vs=[bm.verts.new((x,y,z+extrude)) for x,y in q]
        try: fc=bm.faces.new(vs)
        except ValueError: continue
        if extrude>0:
            vb=[bm.verts.new((x,y,z)) for x,y in q]
            for i in range(len(q)):
                j=(i+1)%len(q)
                try: bm.faces.new((vb[i],vb[j],vs[j],vs[i]))
                except ValueError: pass
    for fc in bm.faces:
        for lp in fc.loops:
            lp[uv].uv=(lp.vert.co.x/uvscale,lp.vert.co.y/uvscale)
            k=tint or (1,1,1);lp[col]=(k[0],k[1],k[2],1)
    return newobj(name,bm,[m],{'layer':name},c)
xs=[v[0] for l in LANDS for v in l['p']];ys=[v[1] for l in LANDS for v in l['p']]
pad=120
flat_polys('G_base',[[(min(xs)-pad,min(ys)-pad),(max(xs)+pad,min(ys)-pad),(max(xs)+pad,max(ys)+pad),(min(xs)-pad,max(ys)+pad)]],-0.05,MATS['ground'],16)
TINT={'Park':(1,1,1),'Berk':(0.93,0.86,0.74),'Universe':(0.74,0.72,0.72),'World':(1,0.95,0.78),'Magic':(0.93,0.9,0.86)}
for l in LANDS:
    k=l['n'].split(' ')[-1]
    flat_polys('G_land_'+k,[l['p']],0.0,MATS['pave'],8,tint=TINT.get(k))
flat_polys('G_grass',[f['p'] for f in F if f['k']=='G'],0.03,MATS['grass'],10)
flat_polys('G_water',[f['p'] for f in F if f['k']=='W'],0.015,MATS['water'],20)
flat_polys('G_plaza',[f['p'] for f in F if f['k']=='FA'],0.05,MATS['pave'],6)
flat_polys('G_play',[f['p'] for f in F if f['k']=='P'],0.05,MATS['play'],6)
# rocks: extruded with jittered tops
bm=bmesh.new();uv=bm.loops.layers.uv.new('UVMap');col=bm.loops.layers.color.new('Col')
for f in F:
    if f['k']!='K': continue
    p=clean(f['p'])
    if len(p)<3: continue
    q=ccw([B(*v) for v in p]);h=2+R.random()*2.5
    vt=[bm.verts.new((x,y,h*(0.75+0.25*R.random()))) for x,y in q];vb=[bm.verts.new((x,y,0)) for x,y in q]
    try: bm.faces.new(vt)
    except ValueError: pass
    for i in range(len(q)):
        j=(i+1)%len(q)
        try: bm.faces.new((vb[i],vb[j],vt[j],vt[i]))
        except ValueError: pass
for fc in bm.faces:
    for lp in fc.loops:
        lp[uv].uv=((lp.vert.co.x+lp.vert.co.z)/6,(lp.vert.co.y+lp.vert.co.z)/6);k=0.6+0.4*min(1,lp.vert.co.z/3);lp[col]=(k,k,k,1)
newobj('G_rock',bm,[MATS['rock']],{'layer':'rock'},CG)
# bridges
flat_polys('G_bridge',[f['p'] for f in F if f['k']=='BR'],0.6,MATS['bridge'],6,extrude=0.4)
# path ribbons
def ribbon(lines,w,z,name,m):
    bm=bmesh.new();uv=bm.loops.layers.uv.new('UVMap');col=bm.loops.layers.color.new('Col')
    for p in lines:
        p=clean(p)
        if len(p)<2: continue
        q=[B(*v) for v in p];L=[];R2=[]
        for i,v in enumerate(q):
            a=q[max(0,i-1)];b=q[min(len(q)-1,i+1)]
            dx,dy=b[0]-a[0],b[1]-a[1];d=math.hypot(dx,dy) or 1;nx,ny=-dy/d,dx/d
            L.append(bm.verts.new((v[0]+nx*w/2,v[1]+ny*w/2,z)));R2.append(bm.verts.new((v[0]-nx*w/2,v[1]-ny*w/2,z)))
        for i in range(len(q)-1):
            try: bm.faces.new((R2[i],R2[i+1],L[i+1],L[i]))
            except ValueError: pass
    for fc in bm.faces:
        for lp in fc.loops: lp[uv].uv=(lp.vert.co.x/6,lp.vert.co.y/6);lp[col]=(1.04,1.02,1.0,1)
    return newobj(name,bm,[m],{'layer':name},CG)
ribbon([f['p'] for f in F if f['k'] in('F','ST') and f['ly']!='1'],3.6,0.06,'G_paths',MATS['pave'])
# canopies and the carousel dome
for f in F:
    if f['k']!='R' or len(f['p'])<3: continue
    p=ccw([B(*v) for v in clean(f['p'])]);n=len(p)
    if n<3: continue
    cx=sum(v[0] for v in p)/n;cy=sum(v[1] for v in p)/n
    if f['n']=='Constellation Carousel':
        rad=max(math.dist((cx,cy),v) for v in p)*0.62
        bm=bmesh.new();bmesh.ops.create_uvsphere(bm,u_segments=24,v_segments=12,radius=rad)
        for v in list(bm.verts):
            if v.co.z<0: v.co.z=0
        for v in bm.verts: v.co.z=v.co.z*0.7+7;v.co.x+=cx;v.co.y+=cy
        uvl=bm.loops.layers.uv.new('UVMap')
        for fc in bm.faces:
            for lp in fc.loops: lp[uvl].uv=(lp.vert.co.x/6,lp.vert.co.z/6)
        r=bmesh.ops.create_cylinder if hasattr(bmesh.ops,'create_cylinder') else None
        newobj('R_carousel',bm,[MATS['dome']],{'nm':'Constellation Carousel'},CB)
        bm=bmesh.new();bmesh.ops.create_cone(bm,cap_ends=True,segments=24,radius1=rad*0.95,radius2=rad*0.95,depth=7)
        for v in bm.verts: v.co.z+=3.5;v.co.x+=cx;v.co.y+=cy
        newobj('R_carousel_base',bm,[MATS['canopy']],{},CB)
        continue
    bm=bmesh.new();top=[bm.verts.new((x,y,6.0)) for x,y in p];bot=[bm.verts.new((x,y,5.6)) for x,y in p]
    try: bm.faces.new(top)
    except ValueError: pass
    try: bm.faces.new(bot[::-1])
    except ValueError: pass
    for i in range(n):
        j=(i+1)%n
        try: bm.faces.new((bot[i],bot[j],top[j],top[i]))
        except ValueError: pass
    for k in range(0,n,max(1,n//4)):
        x,y=p[k];x+= (cx-x)*0.1;y+=(cy-y)*0.1
        r=bmesh.ops.create_cone(bm,cap_ends=True,segments=8,radius1=0.18,radius2=0.18,depth=5.6)
        for v in r['verts']: v.co.x+=x;v.co.y+=y;v.co.z+=2.8
    newobj(f"R_{f['n'] or 'canopy'}",bm,[MATS['canopy']],{'nm':f['n']},CB)
# ---------- prototypes the app instances: tree, palm-free round tree, lamp
bm=bmesh.new();col=bm.loops.layers.color.new('Col')
r=bmesh.ops.create_cone(bm,cap_ends=True,segments=6,radius1=0.28,radius2=0.18,depth=3.2)
for v in r['verts']: v.co.z+=1.6
nt=len(bm.faces)
for (dx,dy,dz,rr) in [(0,0,4.4,1.9),(0.9,0.5,3.8,1.4),(-0.8,-0.6,3.9,1.5),(0.2,-0.9,5.2,1.3),(-0.4,0.8,5.0,1.2)]:
    r=bmesh.ops.create_icosphere(bm,subdivisions=2,radius=rr)
    for v in r['verts']: v.co.x+=dx;v.co.y+=dy;v.co.z+=dz;v.co.x+=R.uniform(-.08,.08);v.co.z+=R.uniform(-.08,.08)
for i,fc in enumerate(bm.faces):
    fc.material_index=0 if i<nt else 1;fc.smooth=i>=nt
    for lp in fc.loops:
        if i<nt: lp[col]=(1,1,1,1)
        else:
            z=lp.vert.co.z;k=0.55+0.45*min(1,max(0,(z-2.6)/3.6));g=R.uniform(-0.04,0.04)
            lp[col]=(0.33*k+g,0.58*k+g,0.25*k,1)
ob=newobj('P_tree',bm,[MATS['trunk'],MATS['leaf']],{'proto':1},CP)
bm=bmesh.new()
r=bmesh.ops.create_cone(bm,cap_ends=True,segments=8,radius1=0.09,radius2=0.07,depth=4.2)
for v in r['verts']: v.co.z+=2.1
nl=len(bm.faces)
r=bmesh.ops.create_icosphere(bm,subdivisions=1,radius=0.28)
for v in r['verts']: v.co.z+=4.35
for i,fc in enumerate(bm.faces): fc.material_index=0 if i<nl else 1
newobj('P_lamp',bm,[MATS['lamp'],MATS['bulb']],{'proto':1},CP)
for ob in CP.objects: ob.location.x=-2000
# ---------- export
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('EpicUniverseMap.blend'))
kw=dict(filepath=os.path.abspath('park.glb'),export_format='GLB',export_extras=True,export_apply=True,export_image_format='JPEG',export_jpeg_quality=82)
try: bpy.ops.export_scene.gltf(**kw,export_vertex_color='ACTIVE')
except TypeError: bpy.ops.export_scene.gltf(**kw,export_colors=True)
print('objects',len(bpy.data.objects))
