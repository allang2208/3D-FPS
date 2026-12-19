"""Viper V2. Separate hard-surface pieces, local millimetres, original rig ownership."""
import bpy,bmesh,math,numpy as np,json,os,sys
from pathlib import Path
from mathutils import Vector,Matrix
from math import sin,cos,pi
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
src=json.loads((job/'parts.json').read_text(encoding='utf8'))
sc=bpy.context.scene
names=['Upper','Lower','Controls'];cols=[]
for name in names:
    c=bpy.data.collections.new('PV2 | '+name);sc.collection.children.link(c);cols.append(c)
def select(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in obs:ob.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]
def make(label,vertices,polys,group=0,finish=1,bone='WPN_Slide',width=0,angle=35,segments=2):
    me=bpy.data.meshes.new(label);me.from_pydata(vertices,[],polys);me.update()
    o=bpy.data.objects.new(label,me);cols[group].objects.link(o)
    o['bind']=bone;o['atlas']=group;o['finish']=finish
    bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.0004)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(me);bm.free()
    if width:bevel(o,width,angle,segments)
    return o
def apply(o,m):
    select([o]);bpy.ops.object.modifier_apply(modifier=m.name)
def bevel(o,size,angle=35,count=2):
    mod=o.modifiers.new('Milled edges','BEVEL')
    mod.width=size;mod.segments=count;mod.limit_method='ANGLE';mod.angle_limit=math.radians(angle)
    mod.use_clamp_overlap=True;mod.harden_normals=False
    apply(o,mod)
def extrude(key,loop,a,b,axis=0,**kwargs):
    def pt(t,u,v):
        if axis==0:return (t,u,v)
        if axis==1:return (u,t,v)
        return (u,v,t)
    n=len(loop)
    return make(key,[pt(t,u,v) for t in (a,b) for u,v in loop],[list(range(n))[::-1],list(range(n,n*2))]+[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)],**kwargs)
def capsule(y,z,r,half,slant=0):
    out=[]
    for j in range(2):
        for i in range(9):
            theta=pi*(j+i/8)
            dz=half*(1-2*j)+sin(theta)*r
            out.append((y+cos(theta)*r+dz*slant,z+dz))
    return out
def arc(key,c,A,B,profile,count=48,**kwargs):
    c=np.array(c);u=np.array(A);v=np.array(B);normal=np.cross(u,v)
    verts=[];faces=[];rings=[]
    for r,h in profile:
        rings.append(list(range(len(verts),len(verts)+(1 if r==0 else count))))
        if r==0:verts.append(c+h*normal)
        else:verts.extend([c+h*normal+r*(cos(i*2*pi/count)*u+sin(i*2*pi/count)*v) for i in range(count)])
    for i,ring in enumerate(rings):
        b=rings[(i+1)%len(rings)]
        if len(b)==len(ring)==1:continue
        for j in range(count):
            k=(j+1)%count
            face=(ring[j%len(ring)],ring[k%len(ring)],b[k%len(b)],b[j%len(b)])
            faces.append(list(dict.fromkeys(face)))
    return make(key,verts,faces,**kwargs)
def side(key,sign,pt,pr,n=48,**kwargs):
    return arc(key,pt,[0,sign,0],[0,0,1],pr,n,**kwargs)

from mathutils.bvhtree import BVHTree
from collections import defaultdict
# Group, physical finish, bevel radius (mm), steps, break angle.
spec={4:(2,7,.095,2,35),6:(0,1,.155,3,32),7:(0,11,.038,2,28),9:(0,3,.08,2,34),10:(0,2,.16,3,32),
      11:(2,6,.08,2,33),13:(2,4,.112,3,36),15:(1,5,.135,3,36),17:(2,6,.095,2,32),
      19:(1,5,.105,2,32),21:(1,5,.11,2,30),23:(2,8,.09,2,32),24:(2,9,.14,3,35),
      36:(1,5,.17,3,33),37:(1,10,.19,3,34),41:(2,12,0,1,35),42:(2,4,0,1,35)}
labels={4:'Magazine catch',6:'Slide and sights',7:'Sight bead',9:'Copper barrel',10:'Factory compensator',
        11:'Barrel insert',13:'Skeleton hammer',15:'Grip safety',17:'Trigger',19:'Release lever',21:'Safety',
        23:'Magazine body',24:'Magazine shoe',36:'Chassis',37:'Grip frame',41:'Top round base',42:'Top round cap'}
parts={};trees={}
def prep(o,k):
    bm=bmesh.new();bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.004)
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.001)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.normal_update()
    # Merge only planar diagonals so bevels can run uninterrupted across serrations.
    bmesh.ops.dissolve_limit(bm,angle_limit=math.radians(.085),edges=list(bm.edges),verts=list(bm.verts),use_dissolve_boundaries=False)
    bm.normal_update()
    # The octagonal inner rims are reprojected onto their original radius; slide and attachment datums stay put.
    if k in (9,10):
        rings=[]
        rad=lambda v:math.hypot(v.co.x,v.co.z-26.0918)
        for e in bm.edges:
            a,b=e.verts
            if abs(a.co.y-b.co.y)>.075 or e.calc_length()<1.8 or abs(rad(a)-rad(b))>.02:continue
            if abs(rad(a)-5.74)<.05 and a.co.y<-29: rings.append(e)
            elif k==9 and a.co.y<-32 and 7.58<rad(a)<9.03 and e.calc_length()<7.3:rings.append(e)
        if rings:
            old=[(a.verts[0].co.copy(),a.verts[1].co.copy(),(rad(a.verts[0])+rad(a.verts[1]))*.5) for a in rings]
            result=bmesh.ops.subdivide_edges(bm,edges=rings,cuts=5,use_grid_fill=True)
            for v in result['geom_inner']:
                if not isinstance(v,bmesh.types.BMVert):continue
                for a,b,r in old:
                    if abs(v.co.y-a.y)>.08:continue
                    if (v.co-a).cross(b-a).length/max((b-a).length,1e-8)>.01:continue
                    s=r/max(.1,rad(v));v.co.x*=s;v.co.z=(v.co.z-26.0918)*s+26.0918;break
    bm.normal_update()
    g,t,width,steps,angle=spec[k]
    if width:
        # Local bevel weights avoid allowing the smallest detail to set the radius on the whole housing.
        allowed={v:min([e.calc_length()*.29 for e in v.link_edges]+[width]) for v in bm.verts}
        edges=[]
        w=bm.edges.layers.float.new('bevel_weight_edge')
        for e in bm.edges:
            if not e.is_manifold or e.calc_length()<.042:continue
            if e.calc_face_angle(0.)<math.radians(angle):continue
            # Bound the local cut by incident in-face edge lengths and altitude to adjacent features.
            value=min(allowed[v] for v in e.verts)/width
            p0=e.verts[0].co;direction=(e.verts[1].co-p0).normalized()
            for face in e.link_faces:
                for v in face.verts:
                    if v in e.verts:continue
                    d=v.co-p0;dist=(d-direction*d.dot(direction)).length
                    if dist>.0009 and -.05<d.dot(direction)<e.calc_length()+.05:
                        value=min(value,dist*.215/width)
            if value<.085:continue
            e[w]=value;edges.append(e)
    bm.to_mesh(o.data);bm.free();o.data.update()
    if width:
        mod=o.modifiers.new('Controlled radii','BEVEL')
        mod.limit_method='WEIGHT';mod.width=width;mod.segments=(2 if k in (6,36,37) else steps);mod.use_clamp_overlap=False
        mod.miter_outer='MITER_SHARP';mod.loop_slide=False;mod.profile=.5
        apply(o,mod)
def tag(o,key,slot):
    o['component']=key;o['slot']=slot
for name,part in src.items():
    k=(41 if 'brass' in name else 42) if name.startswith('TopRound') else int(name.split('_')[-1])
    g,t,*_=spec[k]
    o=make('PV2 / '+labels[k],part['v'],part['f'],g,t,part['bone'])
    prep(o,k)
    tag(o,k,'M_PitViper2011_SlideV2' if k==6 else part['slot'])
    parts[k]=o
    print('FORM',k,sum(len(p.vertices)-2 for p in o.data.polygons),flush=True)
    trees[k]=BVHTree.FromPolygons([v.co for v in o.data.vertices],[list(f.vertices) for f in o.data.polygons])
def mount(k,center,axis):
    a=Vector(axis).normalized();v=Vector(center)
    hit,normal,_,distance=trees[k].ray_cast(v+a*42,-a,120)
    if hit is None or normal.dot(a)<.72:return None
    return hit,normal
def fitting(k,pt,axis,r,style='socket',depth=.28):
    hit=mount(k,pt,axis)
    if not hit:return
    p,z=hit
    if (p-Vector(pt)).length>1.2:return
    x=z.orthogonal().normalized();y=z.cross(x).normalized()
    def ring(suffix,profile,n=32):
        q=arc('PV2 / '+labels[k]+' / '+suffix,p,x,y,profile,n,group=parts[k]['atlas'],finish=parts[k]['finish'],bone=parts[k]['bind'])
        tag(q,k,parts[k]['slot'])
    ring('Seat',[(r*.79,-.17),(r*1.00,-.17),(r*1.00,.018),(r*.957,.079),(r*.889,.104),(r*.817,.076),(r*.79,.031)])
    ring('Head',[(0,-.18),(.765*r,-.18),(.765*r,depth-.099),(.725*r,depth-.037),(.64*r,depth),(.48*r,depth+.01),(.432*r,depth-.023),(.385*r,depth-.066),(.35*r,depth-.085),(0,depth-.085)])
    if style=='socket':
        ring('Hex drive',[(.285*r,depth-.09),(.39*r,depth-.09),(.39*r,depth-.026),(.332*r,depth-.028),(.29*r,depth-.049)],6)
    if style=='button':
        ring('Spun button',[(0,depth-.11),(.43*r,depth-.11),(.43*r,depth+.04),(.404*r,depth+.085),(0,depth+.085)],32)
    print('DETAIL',k,[round(v,3) for v in p],round(r,2))
# Recessed fasteners and machined pin collars placed against the original surfaces.
for s in (-1,1):
    fitting(21,[11.74*s,55.1,6.35],[s,0,0],2.34)
    fitting(36,[13.7*s,22.8,-2.2],[s,0,0],1.53,'pin',.17)
    fitting(4,[(17.71 if s==1 else -14.3)*s,10.34,-21.2],[s,0,0],2.55,'button',.38)
    fitting(6,[5.55*s,40.,39.6],[0,0,1],1.28,'socket',.14)
    fitting(6,[6.36*s,56.42,37.91],[0,1,.035],.91,'pin',.16)
fitting(19,[10.67,-21.93,6.38],[1,0,0],2.24,'socket')
fitting(19,[-11.5,-22.07,6.32],[-1,0,0],1.48,'pin',.21)
# Three concentric lips around the existing aperture. All additions belong to the factory section,
# so the optional SI shroud replaces the entire original outline.
o=arc('PV2 / Turned exit liner',[0,-133.49,26.0918],[1,0,0],[0,0,1],
      [(5.43,-1.85),(5.88,-1.85),(5.88,-.19),(5.87,.014),(5.83,.058),(5.77,.078),(5.67,.08),
       (5.62,.071),(5.55,.028),(5.46,-.084),(5.43,-.17)],56,group=0,finish=2,bone='WPN_Barrel')
tag(o,10,parts[10]['slot'])
# Narrow low-profile grip ridges on controls. Never extend onto the side overlay or the magazine.
def ribset(k,pts,axis,span,rise):
    for pt in pts:
        m=mount(k,pt,axis)
        if not m or (m[0]-Vector(pt)).length>.55:continue
        c,n=m;u=Vector(span);v=n.cross(u).normalized()
        test=[mount(k,c+u*t,axis) for t in (-1.,1.)]
        if any(a is None or (a[0]-c).dot(n)<-.11 or abs((a[0]-c).dot(n))>.4 for a in test):continue
        verts=[c+u*x+v*y+n*z for x in [-1,1] for y,z in [(-.19,-.17),(.19,-.17),(.19,.01),(.09,rise),(-.1,rise),(-.19,.01)]]
        faces=[list(range(6)),list(range(6,12))]+[[a,(a+1)%6,6+(a+1)%6,6+a] for a in range(6)]
        ob=make('PV2 / '+labels[k]+' / Flute',verts,faces,parts[k]['atlas'],parts[k]['finish'],parts[k]['bind'],.031,38,2)
        tag(ob,k,parts[k]['slot'])
for s in [-1,1]:
    ribset(21,[(s*13.83,y,15.4) for y in np.arange(35.1,47.,1.13)],(s,0,0),(0,.33,1.57),.13)
ribset(13,[(0,69.19,z) for z in (27.1,27.82,28.54,29.06)],(0,1,.1),(2.93,0,0),.111)
def finish(o):
    me=o.data;bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.001)
    bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY',ngon_method='BEAUTY')
    tiny=[f for f in bm.faces if f.calc_area()<1.e-5]
    if tiny:bmesh.ops.delete(bm,geom=tiny,context='FACES_ONLY')
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(me);bm.free();me.update()
    me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool));me.set_sharp_from_angle(angle=math.radians(46))
    me.uv_layers.new(name='Surface')
    m=o.modifiers.new('Planar facets','WEIGHTED_NORMAL');m.keep_sharp=True;m.weight=50;apply(o,m)
for c in cols:
    for o in c.objects:finish(o)
print('LOD0',[(c.name,len(c.objects),sum(len(o.data.polygons) for o in c.objects)) for c in cols])
bpy.ops.wm.save_as_mainfile(filepath=str(job/'Body.blend'),compress=True)
