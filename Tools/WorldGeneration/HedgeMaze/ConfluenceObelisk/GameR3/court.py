"""Carved boss threshold and flush, jointed bronze lines. Local X points into boss corridor.
UV layout for the carved surfaces is the T7 masonry contract. Metal uses T4 bronze trim.
"""
import math,sys,random
from math import sin,cos,pi,ceil,tau
from mathutils import Vector as V
from pathlib import Path
import bpy,bmesh
out=Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene;sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=.01
rng=random.Random(48307)
X,Y,Z=[V(x) for x in ((1,0,0),(0,1,0),(0,0,1))]
trim='M_TB_AgedBronze';stone='M_BW2_CourtStone';iron='M_HC_Iron';flag='M_HC_Banner'
def reset():
    global v,f,attrs
    v=[];f=[];attrs=[]
def row(points):
    i=len(v);v.extend(points);return list(range(i,len(v)))
def face(indices,mat,uv=None,wear=.54):
    f.append(indices);attrs.append((mat,uv,wear))
def save(key,force=True):
    name='SM_HC_'+key
    me=bpy.data.meshes.new(name);me.from_pydata(v,[],f);me.update()
    mats=list(dict.fromkeys(q[0] for q in attrs))
    for k in mats:me.materials.append(bpy.data.materials.get(k) or bpy.data.materials.new(k))
    for field in ('Surface','Tag','Local','Variation'):me.uv_layers.new(name=field)
    uv,tag,loc,seed=me.uv_layers[:]
    for poly,(k,tex,wear) in zip(me.polygons,attrs):
        poly.material_index=mats.index(k)
        axis=max(range(3),key=lambda i:abs(poly.normal[i]))
        for idx,l in enumerate(poly.loop_indices):
            p=v[me.loops[l].vertex_index]
            x,y=[(p.y,p.z),(-p.x,p.z),(p.x,p.y)][axis]
            uv.data[l].uv=tex[idx] if tex else (x/82.,1.-y/82.)
            tag.data[l].uv=(2.,1.-wear)
            loc.data[l].uv=(p.z*.01,.05+.29*(1.-wear))
            seed.data[l].uv=(.54,1.-max(0.,poly.normal.z))
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.0002)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bmesh.ops.delete(bm,geom=[p for p in bm.faces if p.calc_area()<.00001],context='FACES')
    if force:bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    layer=bm.loops.layers.uv['Surface']
    for poly in bm.faces:
        a,b,c=poly.loops;q=a[layer].uv.copy()
        if abs((b[layer].uv-q).cross(c[layer].uv-q))<.00000001:
            b[layer].uv=q+V((.001,0));c[layer].uv=q+V((0,.001))
    bm.to_mesh(me);bm.free();me.update()
    ob=bpy.data.objects.new(name,me);sc.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
    bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',
                             mesh_smooth_type='FACE',use_tspace=True,bake_anim=False)
    print(name,len(me.polygons),mats,flush=True)
    return ob
def run(path,w,z):
    profile=[(-.50,-.49,.02),(-.50,.29,.092),(-.41,.90,.18),(0,1.,.5),(.41,.90,.82),(.50,.29,.90),(.50,-.49,.98)]
    prev=None;u=0.
    for i,pt in enumerate(path):
        tangent=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        ortho=tangent.cross(Z)
        line=row([pt+ortho*(s*w)+Z*(h*z) for s,h,t in profile])
        if prev is not None:
            last=u;u+=(path[i]-path[i-1]).length/91.
            for j in range(6):
                a=profile[j][2];b=profile[j+1][2]
                face((prev[j],prev[j+1],line[j+1],line[j]),trim,((last,a),(last,b),(u,b),(u,a)))
        prev=line
def curve(a,b,c,d):
    return [a*(1-t)**3+b*3*t*(1-t)**2+c*3*t*t*(1-t)+d*t**3 for t in [i/80 for i in range(81)]]
def twin(path):
    for sign in (-1,1):
        points=[p+sign*3.68*(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized().cross(Z) for i,p in enumerate(path)]
        run(points,3.32,.67)
reset()
for rad,width,high in [(396.,2.7,.58),(402.,4.3,.74)]:
    for i in range(24):
        aa=tau*i/24+.00068;bb=tau*(i+1)/24-.00068
        run([V((cos(t)*rad,sin(t)*rad,0.)) for t in [aa+(bb-aa)*j/14 for j in range(15)]],width,high)
# Doors on side walls are 640 cm west of the origin in every seed.
for s in (-1,1):
    twin(curve(V((-640.,s*1271,0)),V((-640.,s*797.,0)),V((-338.,s*564.,0)),V((-202.,s*349.874,0))))
twin([X*404.,X*1271.])
save('Inlay',False)
for i in range(5):
    reset();y=-(i-2)*320.
    twin(curve(V((-1271.,y,0)),V((-946.,y,0)),V((-848.,0.,0.)),V((-404.,0.,0.))))
    west=save('West'+str(i),False)
    if i!=2:west.hide_render=True;west.hide_set(True)
reset()
def tube(path,rad,mat,steps=8):
    prev=None
    for i,p in enumerate(path):
        t=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        x=(t.orthogonal() if prev is None else a)
        a=(x-t*x.dot(t)).normalized();b=t.cross(a)
        radius=rad[i] if isinstance(rad,list) else rad
        ring=row([p+radius*(cos(tau*j/steps)*a+sin(tau*j/steps)*b) for j in range(steps)])
        if prev:
            for j in range(steps):face((prev[j-1],prev[j],ring[j],ring[j-1]),mat)
        else:face(ring[::-1],mat)
        prev=ring
    face(ring,mat)
def arch(s,t,r,x):
    return V((x,s*(166.+r)*(1.-t**1.96),372.+248.*t-24.*t*t+1.18*r*t))
# Individually bedded voussoirs above the A22 shoulders. No new geometry under the existing cornice.
cross=[(0.,-42.,.43),(1.,-45.,.86),(6.,-45.,.8),(8.,-41.,.27),(13.,-41.,.76),(15.,-49.,.83),
 (20.,-52.,.92),(24.,-52.,.56),(27.,-47.,.36),(33.,-46.,.48),(36.,-50.,.79),(39.,-54.,.91),
 (45.,-54.,.72),(47.,-50.,.48),(51.,-48.,.33),(57.,-53.,.81),(60.,-55.,.94),(66.,-55.,.78),
 (69.,-51.,.63),(69.,27.,.5),(64.,33.,.77),(6.,33.,.51),(0.,28.,.68)]
for s in (-1,1):
    for k in range(13):
        prev=None;pitch=rng.uniform(-.43,.43)
        for j in range(8):
            t=(k+.008+j*.984/7)/13.
            line=row([arch(s,t,r,x+pitch+rng.uniform(-.097,.097)+(.68 if j in (0,7) else 0.)) for r,x,w in cross])
            if prev:
                for m in range(len(line)):face((prev[m-1],prev[m],line[m],line[m-1]),stone,None,cross[m][2])
            else:face(line[::-1],stone,None,.25)
            prev=line
        face(line,stone,None,.25)
    for radius in [10.4,30.1,49.7]:
        tube([arch(s,i/46.,radius,-47.5 if radius<30. else -50.) for i in range(47)],1.43,trim)
    center=Y*(222*s)
    tube([center+Z*z for z in (367,373,380,389,419,426,430,457,475,515,529,532,562,589)],
         [52,53,48,43,39,42,42,31,25,25,31,29,14,1.],stone,8)
    for h,r in [(428,41),(519,28)]:
        tube([center+Z*(h+j) for j in (-1.6,0.,1.6)],[r,r+1.6,r],trim,8)
    tube([V((-41.,s*y,484.)) for y in (202,254,382,394)],[4.,3.45,3.45,1.],iron)
    tube([V((-41.,s*y,484.)) for y in (372,379,386)],[3.81,6.44,3.81],trim)
    # Banner is forked and slightly folded. Woven gold rose stem in material UV, matching the spire.
    prev=None
    for j in range(37):
        t=j/36
        line=[]
        for i in range(21):
            u=i/20
            p=V((-47.-(4.7+2.3*t)*sin(14*u+t*2.8)-3.6*t*t,s*(272.+98.*u),481.-t*217.+t**11*(1-abs(2*u-1))*36.))
            line.append(p)
        now=row(line)
        if prev:
            for i in range(20):
                u=i/20
                face((prev[i],prev[i+1],now[i+1],now[i]),flag,((u,1-(j-1)/36.),(u+.05,1-(j-1)/36.),(u+.05,1-t),(u,1-t)))
        prev=now
    for k in range(5):
        y=s*(277.+22*k)
        tube([V((-41.,y,488.)),V((-52.,y,485.)),V((-52.,y,476.))],2.04,trim)
# A lifted ornamental comb of iron teeth. Nothing extends into the player opening or changes lock state.
for i in range(-5,6):
    y=25.*i;top=601.-.76*abs(y)-.0019*y*y
    z=416.+abs(i)*3.
    tube([V((4.,y,h)) for h in (z,z+19.,z+23.,z+27.,max(top,482.))],[.28,4.23,4.31,2.46,2.46],iron)
    for h in (457.,480.):
        tube([V((q,y,h)) for q in (-4.,-1.,3.)],[2.52,3.4,3.4],trim)
for z in (457.,480.):
    tube([V((0.,y,z)) for y in (-151.,151.)],3.65,iron)
archMesh=save('Threshold')
archMesh.location.x=1280.
bpy.ops.wm.save_as_mainfile(filepath=str(out/'ThresholdAndInlay.blend'))
