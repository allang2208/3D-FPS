"""Author in the established UE world-metre frame, convert Y once at export. One draw section per assembled surface."""
from pathlib import Path
import bpy,math,bmesh,sys,random
from mathutils import Vector
from math import sin,cos,pi,atan2,hypot
from stage import *
sys.path.insert(1,str(old))
from finishes import library
sys.path.append(str(r.parent/'CyberpunkNearBank20261028'))
sys.path.append(str(r.parent/'ApartmentR26_20261227'))
from design import shore_y,frame,tangent,GROUND,walk_width
from frames import export_frame
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
bpy.context.scene.unit_settings.system='METRIC'
idmap=list(library);records={};origins={}
def begin(key,center=(0.,0.,0.),slot='Street'):
    global name,origin,vs,fs,ids,uv,meta,kind
    name=key;origin=Vector(center);kind=slot;vs=[];fs=[];ids=[];uv=[];meta=[]
def face(points,mat,tex=None,attributes=None):
    p=[Vector(x)-origin for x in points]
    n=len(vs);vs.extend([(x,-y,z)for x,y,z in p]);fs.append(tuple(reversed(range(n,n+len(p)))))
    ids.append(mat)
    if tex is None:
        v=(p[1]-p[0]).cross(p[2]-p[0]);i,j=sorted(range(3),key=lambda k:abs(v[k]))[:2]
        if abs(v.z)>max(abs(v.y),abs(v.x)):i,j=0,1
        tex=[(q[i]*.39,q[j]*.39)for q in p]
    uv.append(list(reversed(tex)))
    meta.append(list(reversed(attributes)) if attributes else [(0.,0.)]*len(p))
def roof(x,y,z,w,d,mat,yaw=0.):
    face([turn((x,y,z),a*w,b*d,0,yaw) for a,b in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))],mat)
def turn(o,x,y,z,a):
    return (o[0]+x*cos(a)-y*sin(a),o[1]+x*sin(a)+y*cos(a),o[2]+z)
def box(o,w,d,h,mat,a=0.,side=None,bottom=False):
    p=[turn(o,w*i*.5,d*j*.5,0,a) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    t=[(x,y,z+h)for x,y,z in p]
    for j in range(4):face([p[j-1],p[j],t[j],t[j-1]],side or mat)
    face(t,mat)
    if bottom:face(p[::-1],side or mat)
def beam(p,q,w,h,m):
    x,y,z=p;X,Y,Z=q
    d=Vector(q)-Vector(p);f=d.normalized()
    base=Vector((0.,0.,1.)) if abs(f.z)<.9 else Vector((0.,1.,0.))
    u=base.cross(f).normalized()*(w/2);v=f.cross(u).normalized()*(h/2)
    l=[Vector(p)+i*u+j*v for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    t=[p+d for p in l]
    for j in range(4):face([l[j-1],l[j],t[j],t[j-1]],m)
    face(l[::-1],m);face(t,m)
def cylinder(o,rad,h,m,n=10,cap=None,rt=None):
    x,y,z=o;rt=rt if rt is not None else rad
    v=[(cos(j*2*pi/n),sin(j*2*pi/n)) for j in range(n)]
    l=[(x+rad*a,y+rad*b,z)for a,b in v];t=[(x+rt*a,y+rt*b,z+h)for a,b in v]
    for i in range(n):face([l[i-1],l[i],t[i],t[i-1]],m)
    face(t,cap or m)
def export(folder,distance,lods=True):
    outdir=base/folder;outdir.mkdir(exist_ok=True,parents=True)
    objname='SM_A29_'+name
    me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update()
    o=bpy.data.objects.new(objname,me);bpy.context.scene.collection.objects.link(o)
    me.materials.append(bpy.data.materials.get(kind) or bpy.data.materials.new(kind))
    for n in ['Metres','Finish']+(['Motion','Stride'] if kind in ('Walk','Drive') else []):me.uv_layers.new(name=n,do_init=False)
    for i,f in enumerate(me.polygons):
        mat=ids[i];value=idmap.index(mat);cat=library[mat][1]
        for j,li in enumerate(f.loop_indices):
            me.uv_layers[0].data[li].uv=uv[i][j]
            me.uv_layers[1].data[li].uv=(value+.31+.07*(j==1),cat+.31+.07*(j==2))
            if kind in ('Walk','Drive'):
                me.uv_layers[2].data[li].uv=meta[i][j][:2]
                me.uv_layers[3].data[li].uv=meta[i][j][2:]
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001)
    bmesh.ops.triangulate(bm,faces=list(bm.faces),ngon_method='BEAUTY')
    uv0=bm.loops.layers.uv[0];bm.normal_update()
    for f in bm.faces:
        a,b,c=[l[uv0].uv for l in f.loops]
        if abs((b-a).cross(c-a))<1.e-9:
            x,y=sorted(range(3),key=lambda i:abs(f.normal[i]))[:2]
            for l in f.loops:l[uv0].uv=(l.vert.co[x],l.vert.co[y])
    bm.to_mesh(me);bm.free();me.update()
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
    fixed=export_frame(o,objname,outdir)
    records[name]=dict(file=objname+'.fbx',name=objname,location=[v*100 for v in origin],triangles=len(me.polygons),role=kind,limit=distance,lods=lods,tangents=fixed)
    origins[o.name]=list(origin)
def save_assembly(folder,filename):
    outdir=base/folder
    for o in bpy.context.scene.objects:
        if o.name in origins:
            x,y,z=origins[o.name];o.location=(x,-y,z)
    bpy.ops.wm.save_as_mainfile(filepath=str(outdir/filename),compress=True)
    write(outdir/'meshes.json',records)
    print('AP29 ASSEMBLY',folder,{k:d['triangles']for k,d in records.items()})
