"""Rounded stepped saddle for the Desert Eagle HA-10 family asset. Blender units in millimetres until publish."""
import sys,bpy,bmesh,math,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from env import *
from math import sin,cos,pi
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
mats=[bpy.data.materials.new(x) for x in ('graphite','charcoal','steel','shadow','aluminium','oxide','ivory','red')]
parts=[]
def active(o):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=o;o.select_set(True)
def add(label,vs,fs,material,bevel=0,steps=3):
    me=bpy.data.meshes.new(label);me.from_pydata(vs,[],fs);me.update()
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:]);bm.to_mesh(me);bm.free()
    o=bpy.data.objects.new(label,me);bpy.context.collection.objects.link(o)
    for m in mats:me.materials.append(m)
    for f in me.polygons:f.material_index=material;f.use_smooth=True
    active(o)
    if bevel:
        mod=o.modifiers.new('Rolled edge','BEVEL');mod.width=bevel;mod.segments=steps;mod.limit_method='ANGLE';mod.angle_limit=.49;mod.harden_normals=True
        bpy.ops.object.modifier_apply(modifier=mod.name)
    mod=o.modifiers.new('Face weights','WEIGHTED_NORMAL')
    mod.keep_sharp=True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    parts.append(o)
    return o
def arc(poly,r=.6,n=6):
    pts=[Vector(p) for p in poly];s=[]
    for i,p in enumerate(pts):
        u,v=pts[i-1]-p,pts[(i+1)%len(pts)]-p
        a=p+u.normalized()*min(u.length*.43,r)
        b=p+v.normalized()*min(v.length*.43,r)
        for j in range(n+1):
            k=j/n;s.append(tuple(a*((1-k)**2)+p*(2*k*(1-k))+b*k*k))
    return s
def poly(name,pts,lo,hi,k,bev,axis=1,r=.7,n=5):
    p=arc(pts,r,n);N=len(p)
    def put(x,z,y):return (x,y,z) if axis==1 else (x,z,y) if axis==2 else (y,x,z)
    vs=[put(x,z,y) for y in [lo,hi] for x,z in p]
    fs=[list(range(N)),list(range(N,2*N))]+[(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)]
    return add(name,vs,fs,k,bev)
def rect(x0,x1,y0,y1):return [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
def lathe(name,x,z,s,profile,k,n=40,ang=0):
    vs=[(x+max(.001,r)*cos(2*pi*i/n+ang),s*y,z+max(.001,r)*sin(2*pi*i/n+ang)) for r,y in profile for i in range(n)]
    fs=[]
    for j in range(len(profile)):
        a=j*n;b=(j+1)%len(profile)*n
        for i in range(n):fs.append((a+i,a+(i+1)%n,b+(i+1)%n,b+i))
    return add(name,vs,fs,k)
# The original interface is kept at its original span; remove the old buried cross-bars.
poly('01 • datum pad',rect(-30.24,12.96,-9.68,9.68),.005,1.24,3,.13,2,1.08)
for s in [-1,1]:
    poly('02 • lower return', [(-29.88,-2.736),(12.6,-2.736),(12.6,1.54),(-29.88,1.54)],s*9.67,s*14.08,0,.19,1,1.27)
    poly('03 • lower cut line',rect(-26.6,9.4,-1.81,-1.26),s*14,s*14.16,3,.043,1,.28)
# Broad continuous shoulder and end radii, keeping the stock control barrel and eye line.
poly('04 • swept lower shoulder',[(-32.4,1.03),(-30.85,.16),(12.9,.16),(16.1,1.4),(25.2,6.1),(26.0,9.2),(-32.7,9.2)],-15.44,15.44,0,.53,1,1.68,7)
poly('05 • housing bead',[(-33.05,8.17),(24.6,8.17),(26.14,9.72),(-33.05,9.72)],-15.48,15.48,3,.23,1,1.12,7)
poly('06 • silver chamfer',[(-31.65,7.63),(24.8,7.63),(25.55,8.2),(-31.65,8.2)],-15.47,15.47,2,.11,1,.47)
for s in [-1,1]:
    poly('07 • bolster',[(-31.05,1.14),(-27.82,-.12),(11.1,-.12),(20.2,4.41),(21.4,6.96),(13.3,7.78),(-29.95,7.78)],s*14.5,s*16.82,1,.29,1,1.53,7)
    poly('08 • pocket reveal',[(-25.7,.85),(8.58,.85),(14.72,4.62),(12.6,6.76),(-25.7,6.76)],s*16.73,s*16.94,3,.072,1,1.5)
    poly('09 • brushed inlay',[(-24.99,1.2),(8.36,1.2),(13.67,4.55),(12.1,6.42),(-24.99,6.42)],s*16.85,s*17.18,2,.112,1,1.28)
    poly('10 • latch spine',[(-19.,1.6),(3.3,1.6),(5.08,3.14),(2.4,5.92),(-18.1,5.92),(-20.43,3.75)],s*17.09,s*17.66,0,.18,1,1.2)
    poly('11 • underside flute',[(-17.64,2.19),(2.02,2.19),(3.81,3.46),(1.6,5.26),(-16.44,5.26),(-18.51,3.82)],s*17.61,s*17.76,3,.04,1,1.15)
    for i in range(6):
        x=-16.6+i*1.71
        poly('12 • thumb ridge',[(x,2.52),(x+.78,2.52),(x+2.06,4.96),(x+1.25,4.96)],s*17.67,s*18.01,1,.09,1,.24,3)
    poly('13 • witness',rect(-3.89,1.16,3.36,4.16),s*17.7,s*17.94,6,.06,1,.4)
    poly('14 • witness',rect(-5.28,-4.52,3.36,4.16),s*17.7,s*17.94,7,.064,1,.32)
    for x in [-23.53,7.32]:
        z=3.71
        lathe('15 • bed',x,z,s,[(.28,16.36),(3.02,16.36),(3.22,16.66),(3.22,17.21),(3.07,17.39),(.28,17.39)],3)
        lathe('16 • machined rim',x,z,s,[(2.46,17.24),(2.99,17.24),(3.02,17.4),(2.86,17.66),(2.59,17.7),(2.46,17.54)],4)
        lathe('17 • graphite ring',x,z,s,[(.89,17.15),(2.38,17.15),(2.38,17.71),(2.28,17.94),(2.02,18.05),(.89,18.05)],0)
        lathe('18 • drive lip',x,z,s,[(.94,17.62),(1.7,17.64),(1.7,18.05),(1.49,18.2),(1.12,18.2),(.94,18.02)],2,6,.19)
        poly('19 • recess',[(x+1.14*cos(i*pi/3+.19),z+1.14*sin(i*pi/3+.19)) for i in range(6)],s*17.23,s*18.044,3,.03,1,.09,2)
    for i in range(3):
        x=14.13+i*1.61
        poly('20 • forward notch',[(x,4.74+.44*i),(x+.65,4.74+.44*i),(x+1.38,6.54),(x+.73,6.54)],s*16.74,s*16.91,3,.032,1,.1,3)
    poly('21 • undercut chamfer', [(9.68,-2.48),(12.7,-2.48),(15.31,.5),(15.31,1.14),(9.68,1.14)],-26.77,10.48,1,.14,0,.42).scale.y=s
# Back face of the saddle, visible in the iron-to-optic transition.
poly('22 • relief frame',[(-12.9,2),(-11.4,1.27),(11.4,1.27),(12.9,2),(12.9,6.41),(11.86,7.29),(-11.86,7.29),(-12.9,6.41)],-32.98,-31.6,3,.155,0,1.12,6)
poly('23 • recessed panel',[(-12.25,2.58),(-11.16,1.9),(11.16,1.9),(12.25,2.58),(12.25,6.0),(11.49,6.71),(-11.49,6.71),(-12.25,6)],-33.17,-32.81,1,.1,0,.68,5)
for z in [3.16,4.28,5.4]:
    poly('24 • groove',rect(-8.55,8.55,z-.24,z+.24),-33.235,-33.11,3,.04,0,.255,4)
for s in [-1,1]:
    # A swept fillet with a planar land just below the hood. Match the taper at every station.
    contour=arc([(-14.06,0),(2.62,0),(2.62,1),(-14.06,1)],.56,6)
    verts=[];faces=[];count=len(contour)
    rows=[(21.14,.012),(21.17,.045),(21.23,.086),(21.42,.14),(21.68,.19),(21.9,.27),(22.12,.39),(22.30,.55),(22.45,.76),(22.56,.93),(22.63,1.),(22.72,1.),(22.81,.973),(22.87,.93),(22.893,.9)]
    for j,(z,t) in enumerate(rows):
        for i,(x,h) in enumerate(contour):
            x-=.16*(1-t)*(x+6)/8
            y=15.697-min(.074,max(0,z-22.5)*.191)
            end=18.43+.107*x
            verts.append((x,s*(y+h*(end-y)*t),z))
            if j:
                l=(j-1)*count
                faces.append((l+i,l+(i+1)%count,l+(i+1)%count+count,l+i+count))
    faces+=[list(range(count)),list(range(len(verts)-count,len(verts)))]
    add('25 • continuous hood fillet',verts,faces,0)
# Join in one UV set, preserving the face-group palette for the baker.
for o in parts:
    if o.scale.y<0:
        active(o);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:]);bm.to_mesh(o.data);bm.free()
active(parts[0])
for o in parts:o.select_set(True)
bpy.ops.object.join();o=bpy.context.object;o.name='HX10 • arched saddle'
bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.quads_convert_to_tris(quad_method='BEAUTY',ngon_method='BEAUTY')
bpy.ops.uv.smart_project(angle_limit=math.radians(62),island_margin=.0014,scale_to_bounds=True)
bpy.ops.object.mode_set(mode='OBJECT')
me=o.data;uv=me.uv_layers.active;uv.name='UV0_PBR'
data=[]
for f in me.polygons:
    data.append([(uv.data[i].uv.x,1-uv.data[i].uv.y,*me.vertices[me.loops[i].vertex_index].co,f.material_index) for i in f.loop_indices])
np.save(out/'saddle.npy',np.asarray(data,dtype=np.float32))
print('SADDLE',len(me.vertices),len(me.polygons))
me.transform(__import__('mathutils').Matrix.Scale(.001,4));me.materials.clear()
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Saddle.blend'),compress=True)
