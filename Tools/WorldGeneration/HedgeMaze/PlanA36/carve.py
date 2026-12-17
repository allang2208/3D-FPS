import bpy,os,sys,math,random,json,time,shutil
from pathlib import Path
from math import sin,cos,tau,pi,sqrt,radians,atan2
import mathutils, bmesh
from mathutils import Vector as V,Matrix as M
from mathutils.geometry import tessellate_polygon
import numpy as np
here=Path(__file__).resolve().parent
project=here.parents[3]
lib=Path(os.environ.get("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
src=lib/'PlanA36'
batch=Path('F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA36')
rev=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA36')
for folder in (src,batch,rev):folder.mkdir(parents=True,exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1.
Z=V((0,0,1));X=V((1,0,0));Y=V((0,1,0))
def collection(name,parent=None):
    c=bpy.data.collections.new(name)
    (parent or scene.collection).children.link(c)
    return c
hero=collection('01   |   OBSIDIAN SUNDIAL   •   T6')
bed=collection('02   |   FLUSH HOUR MARKS')
staging=collection('03   |   COURT   •   reference kit')
lighting=collection('04   |   SKY AND LIGHT')
views=collection('05   |   CAMERAS')
mats={}
def pt(r,a,z=0):return V((r*cos(a),r*sin(a),z))
def bez(a,b,c,d,n=16):
    a,b,c,d=map(V,(a,b,c,d))
    return [a*(1-t)**3+3*b*t*(1-t)**2+3*c*t*t*(1-t)+d*t**3 for t in (i/n for i in range(n+1))]
def circle(r,n=32,dx=0,dy=0):return [(dx+r*cos(i*tau/n),dy+r*sin(i*tau/n)) for i in range(n)]
def clover(r,n=56,x=0,y=0,petals=4):
    # Four intersecting lobes with a pronounced cusp at each join.
    path=[]
    for i in range(n):
        a=tau*i/n;b=(a+pi/petals)%(tau/petals)-pi/petals
        f=.537*cos(b)+sqrt(.463**2-(.537*sin(b))**2) if petals>=4 else .505*cos(b)+sqrt(.495**2-(.505*sin(b))**2)
        path.append((x+r*f*cos(a),y+r*f*sin(a)))
    return path
def start():
    global vs,fs,mi,smooth
    vs=[];fs=[];mi=[];smooth=[]
def row(coords):
    j=len(vs);vs.extend([tuple(p) for p in coords])
    return list(range(j,len(vs)))
def face(ids,k,s=False):
    fs.append(tuple(ids));mi.append(k);smooth.append(s)
def stitch(a,b,k,s=False,closed=True):
    for i in range(len(a) if closed else len(a)-1):
        j=(i+1)%len(a)
        face([a[i],a[j],b[j],b[i]],k,s)
def emit(name,bevel=0,coll=hero,uvscale=1.,segments=2):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(vs,[],fs);mesh.update()
    keys=list(dict.fromkeys(mi))
    for k in keys:mesh.materials.append(mats[k])
    mesh.polygons.foreach_set('material_index',np.asarray([keys.index(x) for x in mi],dtype='int32'))
    mesh.polygons.foreach_set('use_smooth',np.asarray(smooth,dtype=np.bool_))
    bm=bmesh.new();bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh);bm.free();mesh.update()
    obj=bpy.data.objects.new(name,mesh);coll.objects.link(obj)
    # Physical scale box coordinates for the later material bindings. Procedural
    # stone and metal use local XYZ as well so the surface stays fixed to the prop.
    layer=mesh.uv_layers.new(name='Surface')
    uv=np.zeros((len(mesh.loops),2),dtype=np.float32)
    ids=np.empty(len(mesh.loops),dtype=np.int32);mesh.loops.foreach_get('vertex_index',ids)
    coords=np.empty(len(mesh.vertices)*3,dtype=np.float32);mesh.vertices.foreach_get('co',coords)
    xyz=coords.reshape(-1,3)[ids]
    normals=np.empty(len(mesh.polygons)*3,dtype=np.float32);mesh.polygons.foreach_get('normal',normals)
    sizes=np.empty(len(mesh.polygons),dtype=np.int32);mesh.polygons.foreach_get('loop_total',sizes)
    dirs=np.repeat(normals.reshape(-1,3),sizes,axis=0)
    aa=np.argmax(abs(dirs),axis=1)
    for i,(u,v) in enumerate([(1,2),(2,0),(0,1)]):
        mask=(aa==i)
        uv[mask,0]=xyz[mask,u]*np.where(dirs[mask,i]>=0,1,-1)/uvscale
        uv[mask,1]=xyz[mask,v]/uvscale
    layer.data.foreach_set('uv',uv.ravel())
    if bevel:
        mod=obj.modifiers.new('Hand softened edges','BEVEL');mod.width=bevel;mod.segments=segments
        mod.limit_method='ANGLE';mod.angle_limit=.42;mod.harden_normals=True
        mod.use_clamp_overlap=True
        wn=obj.modifiers.new('Face weighted highlights','WEIGHTED_NORMAL')
        wn.keep_sharp=True
    return obj
def solid(poly,h0,h1,k,mapper=None,top=None):
    if mapper is None:mapper=lambda u,v,z:(u,v,z)
    a=row(mapper(*p,h0) for p in poly);b=row(mapper(*p,h1) for p in poly)
    face(a[::-1],k);face(b,top or k);stitch(a,b,k)
def plate(loops,mapper,t0,t1,k,side=None):
    # Parametric face with through piercings, including the cut walls.
    rings=[]
    for i,loop in enumerate(loops):
        area=sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(loop,loop[1:]+loop[:1]))
        rings.append(loop[::-1] if (area<0)==(i==0) else loop)
    v=[p for a in rings for p in a]
    tris=tessellate_polygon([[V((u,w,0)) for u,w in r] for r in rings])
    a=row(mapper(*p,t0) for p in v);b=row(mapper(*p,t1) for p in v)
    for tri in tris:
        face([a[i] for i in tri][::-1],k);face([b[i] for i in tri],k)
    off=0
    for j,r in enumerate(rings):
        stitch(a[off:off+len(r)],b[off:off+len(r)],(side or k) if j else k,j>0)
        off+=len(r)
def lathe(profile,k,n=64,at=(0,0,0),axis=Z,rot=0,soft=True):
    mat=Z.rotation_difference(V(axis).normalized()).to_matrix()
    prev=None
    for r,z in profile:
        ring=row(V(at)+mat@pt(r,tau*i/n+rot,z) for i in range(n))
        if prev is None:face(ring[::-1],k)
        else:stitch(prev,ring,k,soft)
        prev=ring
    face(prev,k)
def tube(points,r,k,sides=9,closed=False,ref=None,stretch=1.):
    ps=list(map(V,points))
    prev=None;up=V(ref) if ref is not None else None
    for i,p in enumerate(ps):
        t=(ps[(i+1)%len(ps) if closed else min(i+1,len(ps)-1)]-ps[i-1 if closed else max(i-1,0)]).normalized()
        if up is None or abs(up.dot(t))>.998:up=Z.copy() if abs(t.z)<.92 else X.copy()
        up=(up-t*up.dot(t)).normalized()
        side=t.cross(up)
        w=r if isinstance(r,(int,float)) else r[i]
        ring=row(p+w*(up*cos(tau*j/sides)+side*stretch*sin(tau*j/sides)) for j in range(sides))
        if prev is None:
            first=ring
            if not closed:face(ring[::-1],k)
        else:stitch(prev,ring,k,True)
        prev=ring
    if closed:stitch(prev,first,k,True)
    else:face(prev,k)
def torus(center,major,minor,k,axis=Z,n=80,ns=8):
    m=Z.rotation_difference(V(axis).normalized()).to_matrix()
    tube([V(center)+m@pt(major,tau*i/n) for i in range(n)],minor,k,ns,True,axis)
def pin(p,axis,r,k):
    lathe([(r*.91,-r*.17),(r,.04*r),(.83*r,.4*r),(.52*r,.57*r),(.25*r,.636*r)],k,12,p,axis)
def arch(w,h,shoulder=0.5,n=9):
    s=h*shoulder
    side=bez((-w,s),(-w,h*.78),(-.54*w,h*.85),(0,h),n)
    return [(-w,0)]+[tuple(x) for x in side]+[(-p[0],p[1]) for p in side[-2::-1]]+[(w,0)]
def slab(points,z0,z1,k,mapper=None,cut=.018):
    poly=[]
    for i,p in enumerate(points):
        v=V(p)
        for target in (V(points[i-1]),V(points[(i+1)%len(points)])):
            poly.append(tuple(v+(target-v).normalized()*min(cut,(target-v).length*.2)))
    solid(poly,z0,z1,k,mapper)
