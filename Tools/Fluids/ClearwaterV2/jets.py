"""Model real gravity streams with tapered side filaments, crown tongues and ballistic droplets.
UV1.x encodes a per-particle clock. UV2 selects the motion family. All lengths in metres."""
import bpy, bmesh, sys, math, random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from paths import src
from mathutils import Vector
from math import sin,cos,pi,sqrt
bpy.ops.wm.read_factory_settings(use_empty=True)
rng=random.Random(5317)
vs=[];faces=[];uv=[]
def vec(a,r,z=0):return Vector((cos(a)*r,-sin(a)*r,z))
def tube(pts,radii,n,family,phase):
    start=len(vs)
    for i,p in enumerate(pts):
        u=i/(len(pts)-1)
        d=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        ref=Vector((0,1,0)) if abs(d.y)<.95 else Vector((1,0,0))
        b=d.cross(ref).normalized()
        a=b.cross(d)
        for j in range(n):
            ang=j*2*pi/n
            vs.append(p+radii[i]*(cos(ang)*a+sin(ang)*b))
            uv.append(((j/n,u),(phase,0.),(u,family)))
            if i:
                k=start+n*(i-1)+j;l=start+n*(i-1)+(j+1)%n
                faces.append((k,l,l+n,k+n))
for j in range(4):
    angle=j*pi*.5
    for lane in [0,-1,1]:
        pts=[];radii=[]
        for i in range(49):
            t=.407*i/48
            rr=.032*sqrt(.922/math.hypot(.74,.55+9.81*t))
            pts.append(vec(angle,1.418+.74*t,.666-.55*t-4.905*t*t)+vec(angle+pi/2,lane*rr*(.84+1.02*t+.14*sin(61*t))))
            radii.append(rr*(1. if lane==0 else .24)*(1.+.037*sin(98*t+j)))
        tube(pts,radii,13 if not lane else 5,1 if not lane else 2,j*.23+lane*.045)
    o=vec(angle,1.7124,-.321)
    # A broken, scalloped sheet at the base with a field of free beads above it.
    start=len(vs)
    for k in range(49):
        a=k*pi/24
        r=rng.uniform(.024,.049);h=.008+.035*rng.random()**2
        for u in [0.,.57,1.]:
            vs.append(o+vec(a,r*(.48+u*.86),-.008+u*h))
            uv.append(((k/48,u),(k/48,0.),(u,3.)))
        if k and k%11!=4:
            for row in range(2):
                i=start+3*k+row
                faces.append((i-3,i-2,i+1,i))
    for k in range(131):
        a=rng.random()*2*pi
        outer=k<39
        v=o+vec(a,rng.uniform(.09,.219) if outer else rng.uniform(.027,.137),rng.uniform(.047,.136) if outer else rng.uniform(.018,.061))
        r=rng.uniform(.0018,.0048) if outer else rng.uniform(.0031,.0089)
        tube([v+Vector((0,0,r*d)) for d in [-1.32,0,1.32]],[.10*r,r,.10*r],4,4,rng.random())
for k in range(22):
    h=rng.uniform(.031,.106);a=k*2.399
    run=rng.uniform(.041,.127)
    tube([vec(a,.008+run*i/9,1.007+h*4*(i/9)*(1.-i/9)) for i in range(10)],[.013-.0008*i for i in range(10)],5,5,rng.random())
name='SM_CW2_Outflow'
me=bpy.data.meshes.new(name);me.from_pydata(vs,[],faces);me.update()
for poly in me.polygons:poly.use_smooth=True
for index,key in enumerate(('UVMap','Phase','Profile')):
    layer=me.uv_layers.new(name=key)
    for loop in me.loops:
        x,y=uv[loop.vertex_index][index];layer.data[loop.index].uv=(x,1.-y)
me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
me.materials.append(bpy.data.materials.new('Spill'))
ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob)
bpy.context.view_layer.objects.active=ob;ob.select_set(True)
(src/'Meshes').mkdir(exist_ok=True,parents=True)
bpy.ops.export_scene.fbx(filepath=str(src/'Meshes'/(name+'.fbx')),use_selection=True,apply_unit_scale=True,
    apply_scale_options='FBX_SCALE_ALL',axis_forward='-Z',axis_up='Y',mesh_smooth_type='FACE',bake_anim=False,path_mode='STRIP')
bpy.ops.wm.save_as_mainfile(filepath=str(src/'CW2_Spring.blend'),compress=True)
print('CW2 jets',2*len(faces))
