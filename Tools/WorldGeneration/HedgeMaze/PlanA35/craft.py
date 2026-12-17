"""Blender 5.1. Work in cm. Surface IDs are carried by UV1, independent of the scan mapping."""
import bpy, os, math, random, json
import numpy as np
from pathlib import Path
from math import pi,tau,sin,cos,sqrt,atan2
from mathutils import Vector as V
base=Path(os.environ.get("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=base/'PlanA35'
dest=out/'Meshes'
dest.mkdir(parents=True,exist_ok=True)
manifest={}
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system='METRIC'
# 0 limestone, 1 worn moulding, 2 recess mortar, 3..7 V34 wax, 8 stem, 9 foliage,
# 10 iron, 11 bronze, 12 coal, 13 ember, 14 lamp glazing, 15 charred split timber, 16 canopy
def slot(tag):
    g=int(tag)
    if g==16:return 'Vault'
    if 2.60<=tag<8.:return 'Wax'
    return 'Forge' if g>=10 else 'Stone'
up=V((0,0,1))
def xy(t,r,z=0):return V((r*cos(t),r*sin(t),z))
def xyz(v):return V(v)
def start(lod):
    global verts,tags,faces,mids,smooth,overrides,scan,level,rng
    verts=[];tags=[];faces=[];mids=[];smooth=[];overrides={};scan={}
    level=lod;rng=random.Random(351)
def point(v,tag,finish=.5):
    i=len(verts);verts.append(tuple(v));tags.append((tag,1.-finish));return i
def face(a,b,c,soft=True):
    faces.append((a,b,c));smooth.append(soft);mids.append(slot(tags[a][0]))
def cap(row,reverse=False,soft=False):
    if reverse:row=row[::-1]
    for i in range(1,len(row)-1):face(row[0],row[i],row[i+1],soft)
def bridge(a,b,soft=True):
    for i in range(len(a)):
        j=(i+1)%len(a)
        face(a[i],a[j],b[j],soft);face(a[i],b[j],b[i],soft)
def emit(name,display):
    mesh=bpy.data.meshes.new(name)
    vv=np.array(verts,dtype=np.float32)
    tt=np.array(faces,dtype=np.int32)
    mesh.from_pydata((vv*.01).tolist(),[],faces)
    mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(ob)
    # Make identical material order at all distances even if the first face changes.
    slots=[w for w in ['Vault','Stone','Forge','Wax'] if w in set(mids)]
    for k in slots:
        mat='HM35_'+k
        mesh.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat))
    mesh.polygons.foreach_set('material_index',np.array([slots.index(k) for k in mids],dtype='int32'))
    mesh.polygons.foreach_set('use_smooth',np.array(smooth,dtype=np.bool_))
    # Real cm-scale box projection. Tangent frame rotates with the dominant surface.
    tr=vv[tt]
    nn=np.cross(tr[:,1]-tr[:,0],tr[:,2]-tr[:,0])
    axis=np.argmax(abs(nn),axis=1)
    uv=np.zeros((len(tt),3,2),np.float32)
    for i in range(3):
        mask=axis==i
        u,v=[(1,2),(2,0),(0,1)][i]
        uv[mask,:,0]=tr[mask,:,u]*np.where(nn[mask,i:i+1]<0,-1,1)
        uv[mask,:,1]=tr[mask,:,v]
    attr=np.asarray(tags,dtype=np.float32)
    groups=np.floor(attr[tt[:,0],0])
    scale=np.where(groups<3.,114.,np.where(groups<8.,20.,58.))
    uv/=scale[:,None,None]
    uv+=(attr[tt[:,0],0]%1)[:,None,None]*np.array([.93,.74])
    uv[:,:,1]=1.-uv[:,:,1]
    if scan:
        source=np.zeros((len(vv),2),np.float32)
        normals=np.zeros((len(vv),3),np.float32)
        ids=list(scan)
        source[ids]=list(scan.values())
        normals[ids]=[overrides[q] for q in ids]
        roof=(groups==16)
        uv[roof]=source[tt[roof]]
        attr[ids]=(0.,1.)
        mesh.normals_split_custom_set(normals[tt].reshape(-1,3).tolist())
    for key,coords in [('UVMap',uv),('Surface',attr[tt])]:
        layer=mesh.uv_layers.new(name=key,do_init=False)
        layer.data.foreach_set('uv',np.ascontiguousarray(coords,np.float32).ravel())
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True
    mesh.update()
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True);bpy.context.view_layer.objects.active=ob
    bpy.ops.export_scene.fbx(filepath=str(dest/(name+'.fbx')),use_selection=True,apply_unit_scale=True,
        axis_forward='-Y',axis_up='Z',apply_scale_options='FBX_SCALE_ALL',use_mesh_modifiers=False,
        use_tspace=True,mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False)
    manifest[name]=dict(triangles=len(faces),slots=['HM35_'+k for k in slots])
    print('HM35',name,len(faces),slots,flush=True)
    ob.location=display
    if level:ob.hide_set(True)

def lathe(at,prof,n,tag,rot=0.,flat=False,flutes=0,depth=0.,squash=1.):
    at=V(at);old=None
    for seg in prof:
        r,z=seg[:2];value=seg[2] if len(seg)>2 else .5
        row=[]
        for j in range(n):
            t=tau*j/n+rot
            rad=r*(1+depth*cos(flutes*t))
            row.append(point(at+V((rad*cos(t),rad*squash*sin(t),z)),tag,value))
        if old is None:cap(row,True)
        else:bridge(old,row,not flat)
        old=row
    cap(old)
def tube(path,r,tag,n=8,closed=False,oval=1.,soft=True,ref=None):
    path=[V(p) for p in path]
    u=V(ref) if ref is not None else None
    old=None
    for i,p in enumerate(path):
        tang=(path[(i+1)%len(path) if closed else min(len(path)-1,i+1)]-path[i-1 if closed else max(0,i-1)]).normalized()
        if u is None or abs(u.dot(tang))>.998:
            u=up.copy() if abs(tang.z)<.93 else V((1,0,0))
        u=(u-tang*u.dot(tang)).normalized()
        v=tang.cross(u)
        rad=r if isinstance(r,(int,float)) else r[i]
        row=[point(p+rad*(u*cos(j*tau/n)+v*sin(j*tau/n)*oval),tag,.5+.36*cos(j*tau/n)) for j in range(n)]
        if old is None:
            first=row
            if not closed:cap(row,True)
        else:bridge(old,row,soft)
        old=row
    if closed:bridge(old,first,soft)
    else:cap(old)
def curve(points,count=12):
    a,b,c,d=map(V,points)
    return [a*(1-t)**3+b*3*t*(1-t)**2+c*3*t*t*(1-t)+d*t**3 for t in np.linspace(0,1,count+1).tolist()]
def bead(pos,r,tag,stretch=1.,n=8):
    lathe(pos,[(r*.36,-r*.88*stretch,.22),(r*.9,-r*.44*stretch,.48),(r,.0,.76),
             (r*.86,r*.48*stretch,.96),(r*.36,r*.89*stretch,1.)],n,tag)
def torus(at,r,wire,tag,n=28,sides=6):
    tube([V(at)+xy(j*tau/n,r) for j in range(n)],wire,tag,sides,True)
def ferrule(p,r,h,tag=11.4,n=24):
    lathe(p,[(.91*r,-h*.5,.25),(r,-h*.31,.89),(r,h*.28,.78),(.93*r,h*.5,1.)],n,tag)
def radial(at,a,r,z,w=0.):
    return V(at)+xy(a,r,z)+xy(a+pi*.5,w)

def block(poly,z0,z1,tag,bevel=1.,gap=.25,chip=0.):
    # Closed convex courses, with a shallow bevel on the vertical and horizontal arrises.
    pts=[V((p[0],p[1],0)) for p in poly]
    if sum(a.x*b.y-b.x*a.y for a,b in zip(pts,pts[1:]+pts[:1]))<0:pts.reverse()
    middle=sum(pts,V((0,0,0)))/len(pts)
    verts2=[]
    for i,p in enumerate(pts):
        a=pts[i-1]-p;b=pts[(i+1)%len(pts)]-p
        c=min(bevel*.91*(1.+chip*rng.uniform(.03,1.4)),a.length*.18,b.length*.18)
        verts2.extend([p+c*a.normalized(),p+c*b.normalized()])
    old=None
    # Clamp the top bevel to the thinnest section so the cap is always above its footing.
    b=min(bevel,(z1-z0)*.32)
    worn=[rng.random()**3*chip for _ in verts2]
    for k,(z,inset,f) in enumerate([(z0,b*.64,.16),(z0+.55*b,0,.32),(z1-b,0,.61),(z1-.26*b,.34*b,.94),(z1,b,.74)]):
        row=[]
        for j,p in enumerate(verts2):
            u=middle-p
            d=gap+inset+(.74*b*worn[j] if k>=3 else 0.)
            q=p+u.normalized()*min(d,.16*u.length)
            row.append(point((q.x,q.y,z-(.38*b*worn[j] if k>=3 else 0.)),tag,f))
        if old is None:cap(row,True)
        else:bridge(old,row,False)
        old=row
    # A centre fan avoids diagonal smearing on wavy block tops.
    core=point((middle.x,middle.y,z1),tag,.54)
    for i,a in enumerate(old):face(a,old[(i+1)%len(old)],core,False)
