"""Blender 5.1 background authoring. Original rig, skin, materials and motion library."""
from pathlib import Path
import math, json
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Quaternion, Vector

PROJECT = Path(__file__).resolve().parents[3]
BASE = PROJECT / 'SourceAssets/HandBrain20260910'
OUT = BASE / 'CombatR2'
OUT.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(PROJECT/'SourceAssets/MonsterStyleV1/handbrain/handbrain_StyleV1_Authoring.blend'))
sc = bpy.context.scene
rig = bpy.data.objects['SK_HandBrain']
rig.data.pose_position = 'POSE'
bones = rig.pose.bones
parts = [bpy.data.objects['HandBrain_'+name] for name in ('Body','AttackArm','CrownHands','OralTeeth')]
body, arm, fan, teeth = parts
sc.render.fps = 60
sc.frame_start = 1
sc.frame_end = 181
def play(action):
    rig.animation_data.action = action
    if action and len(action.slots):
        rig.animation_data.action_slot = action.slots[0]

def coords(obj, evaluated=False):
    if evaluated:
        obj = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    v = np.empty(len(obj.data.vertices)*3, np.float32)
    obj.data.vertices.foreach_get('co', v)
    return v.reshape(-1,3).astype(float)

def ramp(x):
    x = max(0., min(1., x))
    return x*x*(3-2*x)

def keys(t,*pairs):
    for (a,x),(b,y) in zip(pairs,pairs[1:]):
        if t <= b:
            return x+(y-x)*ramp((t-a)/(b-a))
    return pairs[-1][1]

def spin(axis, deg):
    return Quaternion(axis, math.radians(deg))

def turn(name,q):
    b=bones[name]
    ref=b.bone.matrix_local.to_quaternion()
    b.rotation_quaternion=ref.inverted() @ q @ ref @ b.rotation_quaternion

def put_mount(mat):
    # Convert an armature-space transform into the local channels of arm_mount.
    b=bones['arm_mount']
    b.matrix_basis=b.bone.convert_local_to_pose(mat,b.bone.matrix_local,
        parent_matrix=b.parent.matrix,parent_matrix_local=b.parent.bone.matrix_local,invert=True)

# Retain the 30 Hz originals. Read their subframes before creating new 60 Hz actions.
play(bpy.data.actions['Attack_Howl'])
mouth=[]
oral=list({i for p in body.data.polygons if p.material_index==1 for i in p.vertices})
for f in range(1,92,3):
    sc.frame_set(f)
    points=coords(body,True)[oral]*100
    lip=points[points[:,0]>53]
    low,high=lip[:,2].min(),lip[:,2].max()
    mouth.append((60.,(low+high)*.5,(high-low)*.48))
play(bpy.data.actions['Attack_Slam'])
slam=[]
for i in range(121):
    sc.frame_set(1+i//2, subframe=(i%2)*.5)
    slam.append(({b.name:b.matrix_basis.copy() for b in bones},bones['arm_mount'].matrix.copy()))
    if i==60:
        skin=coords(arm,True)
# Carry the clenched fist forward with the shoulder. Rotate the original arm
# around the contact band, then solve its displacement from the lowest 8 cm.
pitch=spin((0,1,0),-7.5).to_matrix().to_4x4()
rotated=skin @ np.array(pitch)[:3,:3].T
band=rotated[rotated[:,2]<rotated[:,2].min()+.08]
shift=Vector((1.6-band[:,0].mean(),-band[:,1].mean(),.008-rotated[:,2].min()))
target=Matrix.Translation(shift) @ pitch @ slam[60][1]
move=target.translation-slam[60][1].translation
play(None)
def slam_pose(i,t):
    original,mount=slam[i]
    for name,m in original.items():
        bones[name].matrix_basis=m
    drive=keys(t,(0,0),(.62,0),(.9,.67),(1.,1),(1.07,1),(1.24,.68),(1.68,0))
    turn('neck',spin((0,1,0),6*drive))
    turn('cranium',spin((0,1,0),3.5*drive))
    bpy.context.view_layer.update()
    m=spin((0,1,0),-7.5*drive).to_matrix().to_4x4() @ mount
    m.translation=mount.translation+move*drive
    put_mount(m)

def bake(name,seconds,fn):
    # Solve every pose before inserting any keys. Updating the armature to
    # resolve its parent space must not sample the partially authored action.
    play(None)
    poses=[]
    for i in range(round(seconds*60)+1):
        for b in bones:
            b.matrix_basis=Matrix.Identity(4)
        bones['arm_mount'].scale=(.055,)*3
        bones['fan_mount'].scale=(.06,)*3
        fn(i,i/60.)
        poses.append({b.name:b.matrix_basis.copy() for b in bones})
    a=bpy.data.actions.new(name)
    a.use_fake_user=True
    play(a)
    last={}
    for i,pose in enumerate(poses):
        for b in bones:
            b.matrix_basis=pose[b.name]
            q=b.rotation_quaternion.copy()
            if b.name in last and last[b.name].dot(q)<0:
                q.negate()
                b.rotation_quaternion=q
            last[b.name]=q
            for ch in ('location','rotation_quaternion','scale'):
                b.keyframe_insert(ch,frame=i+1,group=b.name)
    play(None)
    return a
clips={'Slam':bake('Slam_R2',2,slam_pose)}

# Shape the existing skin in its landmark frames, preserving the author UVs,
# lip seam and original weights. Move wet inner lip and gingiva separately.
def deform(obj,d,limit):
    length=np.linalg.norm(d,axis=1)
    d *= np.minimum(1.,limit/np.maximum(length,1e-8))[:,None]
    obj.data.vertices.foreach_set('co',(coords(obj)+d).astype(np.float32).ravel())
    obj.data.update()

co=coords(body)
n=np.array([v.normal[:] for v in body.data.vertices])
allow=np.ones(len(co),bool)
for p in body.data.polygons:
    if p.material_index:allow[list(p.vertices)]=False
delta=np.zeros_like(co)
for f in json.loads((BASE/'sculpt_v06/projected_features.json').read_text(encoding='utf-8'))['features']:
    c,axis,side,normal=[np.array(f[k]) for k in ('center','axis','side','normal')]
    l,w=max(.004,f['length']),max(.003,f['width'])
    ids=np.where(allow & np.all(np.abs(co-c)<max(l,w)*3+.02,axis=1))[0]
    r=co[ids]-c
    x,y,z=r@axis/l,r@side/w,r@normal
    front=np.clip((n[ids]@normal-.12)/.68,0,1)*np.exp(-.5*(z/.021)**2)
    fall=np.exp(-.5*(x*x+y*y))*front
    kind=f['kind']
    if kind=='shaft':
        # Narrow the spaces between shafts; keep the pads fuller than the tips.
        delta[ids] -= ((.0019+.0004*np.tanh(x))*fall*np.tanh(y*1.6))[:,None]*side
    elif kind=='nail':
        d=np.hypot(x*.77,y)
        edge=.0016*np.exp(-d*d*.65)-.0013*np.exp(-((d-1.27)/.32)**2)
        delta[ids]+=(edge*front)[:,None]*normal
    else:
        amp={'tendon':.0012,'crease':-.00135,'wrist':-.0011,'bone':.0024}.get(kind,0.)
        delta[ids]+=(fall*amp)[:,None]*normal
# Keep the bonded seam fixed. Round the outer vermilion and inner gum ridge.
slots=[set(i for p in body.data.polygons if p.material_index==k for i in p.vertices) for k in range(3)]
for k in (1,2):
    ids=np.array(list(slots[k]-slots[0]-slots[3-k]),int)
    x,y,z=co[ids].T
    edge=np.exp(-((x-(.59 if k==1 else .64))/.059)**2)
    offset=edge*(.0026 if k==1 else .0035)*(1-.22*np.cos(y*151))
    delta[ids]+=n[ids]*offset[:,None]
deform(body,delta,.0036)
# Local enamel profile and mild natural tooth-to-tooth variation about each root.
bm=bmesh.new()
bm.from_mesh(teeth.data)
bm.verts.ensure_lookup_table()
remaining=set(bm.verts)
while remaining:
    start=remaining.pop()
    cluster=[start]
    for v in cluster:
        for e in v.link_edges:
            other=e.other_vert(v)
            if other in remaining:
                remaining.remove(other)
                cluster.append(other)
    center=sum((v.co for v in cluster),Vector())/len(cluster)
    height=max(abs(v.co.z-center.z) for v in cluster)
    factor=1.+.045*math.sin(center.y*161+center.z*24)
    for v in cluster:
        h=(v.co.z-center.z)/max(height,.0001)
        v.co.y=center.y+(v.co.y-center.y)*(1.04-.075*h*h)
        v.co.z=center.z+(v.co.z-center.z)*factor
        v.co.x+=.0013*(1-h*h)
bm.to_mesh(teeth.data)
bm.free()
bm=bmesh.new()
bm.from_mesh(fan.data)
rim=[e for e in bm.edges if e.is_boundary]
if len(rim)==3:
    bmesh.ops.holes_fill(bm,edges=rim,sides=3)
    bm.to_mesh(fan.data)
bm.free()
# Give collapsed UV triangles a small local tangent footprint. Limit corner
# changes to those triangles so neighboring atlas islands and bakes survive.
m=body.data
layer=m.uv_layers.active.data
for tri in m.loop_triangles:
    ids=list(tri.loops)
    u=[layer[i].uv.copy() for i in ids]
    if abs((u[1]-u[0]).cross(u[2]-u[0]))>1e-12:continue
    j,k,h=max(((0,1,2),(1,2,0),(2,0,1)),key=lambda a:(u[a[0]]-u[a[1]]).length)
    d=u[k]-u[j]
    if d.length<1e-6:
        d=Vector((.00028,0))
        layer[ids[k]].uv=u[j]+d
    perp=Vector((-d.y,d.x)).normalized()
    if perp.y>0:perp=-perp
    layer[ids[h]].uv=u[h]+perp*(.00024 if tri.material_index==0 else .00048)
m.update()
print('HANDBRAIN_R2_SLAM_AND_SKIN',flush=True)
def crown(t,spread,side,press,echo=False):
    bones['fan_mount'].scale=(.06+.94*spread,)*3
    for j in range(8):
        a=j*math.tau/8
        radial=(-math.sin(a),math.cos(a),0)
        group=.5+.5*math.sin(a)*side
        flex=press*(.18+.82*group)
        wave=math.sin(a*2+t*5)
        turn(f'crown_{j:02}',spin(radial,(3+wave)*spread+flex*(14 if not echo else -11)))
        turn(f'fan_{j:02}',spin(radial,(9+3*wave)*spread+flex*(27 if not echo else -45)))

def sweep(i,t,side):
    spread=keys(t,(0,0),(.32,.91),(.68,1),(1.24,1),(1.91,0))
    reach=keys(t,(0,.055),(.22,.055),(.57,.67),(.75,1),(1.15,1),(1.37,.99),(1.85,.055))
    wind=keys(t,(0,0),(.52,-21),(.75,-13),(1.07,39),(1.29,44),(1.95,0))*side
    lean=keys(t,(0,0),(.54,6),(.9,3),(1.28,11),(2.,0))
    turn('neck',spin((0,0,1),wind*.34)@spin((0,1,0),lean*.55))
    turn('cranium',spin((0,0,1),wind*.66)@spin((1,0,0),-side*lean))
    crown(t,spread,side,keys(t,(0,0),(.33,1),(.72,1),(1.15,.1),(1.55,0)))
    # XY positions follow the same azimuth as the server's capsule sweep.
    angle=side*keys(t,(0,-26),(.48,-19),(.75,20),(1.07,160),(1.22,172),(1.7,181),(2.,181))
    elevation=keys(t,(0,0),(.53,-18),(.75,-12),(1.07,-12),(1.27,9),(1.4,8),(1.82,-15),(2.,0))
    az=spin((0,0,1),angle)
    q=az@spin((0,1,0),elevation)
    # Offset the original oblique wrist so the fist centre follows the arc.
    socket=az@Vector((.08,-.23,keys(t,(0,1.62),(.6,1.56),(.75,1.48),(1.07,1.48),(1.27,1.54),(2.,1.62))))
    rest=bones['arm_mount'].bone.matrix_local
    root=rest.translation.lerp(socket,ramp((reach-.055)/.73))
    bpy.context.view_layer.update()
    put_mount(Matrix.LocRotScale(root,q@rest.to_quaternion(),Vector((reach,)*3)))
    turn('attack_forearm',spin((0,1,0),keys(t,(0,0),(.5,16),(.75,0),(1.07,0),(1.22,-4),(1.84,0))))
    turn('attack_fist',spin((1,0,0),side*keys(t,(0,0),(.56,17),(.75,0),(1.07,0),(1.35,-13),(1.9,0))))

def grasp(i,t):
    spread=keys(t,(0,0),(.28,.91),(.65,1),(1.95,1),(2.29,.76),(2.77,0))
    phase=keys(t,(0,1),(.42,1),(.78,-1),(1.,-1),(1.27,1),(1.46,1),(1.82,-1),(2.32,-1))
    pressure=keys(t,(0,0),(.3,.75),(.54,.16),(.90,.75),(1.19,.13),(1.35,1),(1.66,.1),(1.95,1),(2.29,.23),(2.71,0))
    turn('neck',spin((0,1,0),-5*spread+6*pressure))
    turn('cranium',spin((0,0,1),phase*11*spread)@spin((0,1,0),10*pressure-3*spread))
    crown(t,spread,phase,pressure,True)

for sign,name in ((1,'Positive'),(-1,'Negative')):
    clips[name]=bake('Sweep_'+name,2.02,lambda i,t:sweep(i,t,sign))
clips['Grasp']=bake('Grasp',2.85,grasp)
play(bpy.data.actions['Idle'])
sc.frame_set(1)
rig.data.pose_position='REST'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'HandBrain_CombatR2.blend'))
for obj in parts:
    for attr in list(obj.data.attributes):
        if attr.name.startswith('Style') or attr.name in ('SurfaceRegion','SculptNail','SculptArea'):
            obj.data.attributes.remove(attr)
bpy.ops.object.select_all(action='DESELECT')
for obj in parts:obj.select_set(True)
bpy.context.view_layer.objects.active=body
bpy.ops.object.join()
bpy.ops.object.select_all(action='DESELECT')
body.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active=rig
kw=dict(use_selection=True,object_types={'ARMATURE','MESH'},path_mode='STRIP',embed_textures=False,mesh_smooth_type='FACE',
        add_leaf_bones=False,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,
        bake_anim_simplify_factor=0,axis_forward='-Y',axis_up='Z')
bpy.ops.export_scene.fbx(filepath=str(OUT/'SK_HandBrain_R2.fbx'),bake_anim=False,**kw)
rig.data.pose_position='POSE'
# The sweep and grasp base actions stay in the blend for the R3 author.
# Only the slam is imported from this pass.
for name,clip in [('Slam',clips['Slam'])]:
    play(clip)
    sc.frame_end=int(clip.frame_range[1])
    sc.frame_set(1)
    bpy.ops.export_scene.fbx(filepath=str(OUT/('A_HB_'+name+'.fbx')),bake_anim=True,**kw)
header=PROJECT/'Source/FPSGAME/Monsters/HandBrainContact.h'
contents=('#pragma once\n// Baked from the original Howl lip band by Tools/HandBrain/R2/author.py.\n'
    'namespace HandBrainContact\n{\n    inline const FVector Mouth[] = { // Plane X, centre Z, open half-height (cm), 10 Hz.\n'+
    ''.join('        FVector(%.3f, %.3f, %.3f),\n'%row for row in mouth)+'    };\n}\n')
if not header.exists() or header.read_text(encoding='utf-8')!=contents:
    header.write_text(contents,encoding='utf-8')
(OUT/'production.json').write_text(json.dumps(dict(mouth=mouth,slam_shoulder_offset_m=list(move),
    clips={key:list(a.frame_range) for key,a in clips.items()},fps=60),indent=2))
print('HANDBRAIN_R2_EXPORTED',flush=True)
