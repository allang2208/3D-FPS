"""Read only the saved BriarHood packages, in a fresh headless process."""
import os,json
from pathlib import Path
import unreal as u
report=Path(os.environ['BRIAR_BATCH'])
source=Path(os.environ['BRIAR_SRC'])
assets=json.loads((report/'import.json').read_text(encoding='utf8'))
auth=json.loads((report.parent/'20261222-R6/authoring.json').read_text(encoding='utf8'))
root=assets['root']
def prop(a,key,default=None):
    try:return a.get_editor_property(key)
    except Exception:return default
def name(a):return a.get_path_name() if a else None
def optional(a,k,*args):
    try:return getattr(a,k)(*args)
    except Exception:return None
def record(key,test):
    checks[key]=bool(test)
checks={}
read={p:u.load_asset(p) for p in assets['saved']}
record('all_40',len(read)==40 and all(read.values()))
mesh=u.load_asset(root+'/SK_BriarHood')
ske=mesh.get_editor_property('skeleton')
sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
cmp=u.new_object(u.SkeletalMeshComponent)
cmp.set_skeletal_mesh_asset(mesh)
bones=[str(cmp.get_bone_name(i)) for i in range(cmp.get_num_bones())]
record('rig',len(bones)==79 and {'root','pelvis','head','shears','lever_r','lever_l','socket_r','socket_l','elbow_fold_l','elbow_fold_r','cuff_roll_l','cuff_roll_r'}.issubset(bones))
slots={str(s.material_slot_name):name(prop(s,'material_interface')) for s in mesh.materials}
record('slots',slots==dict(assets['slots']))
pa=prop(mesh,'physics_asset')
bodies=[str(prop(b,'bone_name')) for b in prop(pa,'skeletal_body_setups',[])]
record('physics',pa and name(pa) in read)
if bodies:record('physics_names',len(bodies)==20 and 'pelvis' in bodies and 'shears' in bodies)
lods=sub.get_lod_count(mesh)
info=dict(slots=slots,bones=bones,physics=name(pa),bodies=bodies,collision_per_poly=prop(mesh,'enable_per_poly_collision'),
    nanite=prop(prop(mesh,'nanite_settings'),'enabled'),lod_count=lods,
    vertices=[optional(sub,'get_num_verts',mesh,i) for i in range(lods)],
    triangles=[optional(sub,'get_num_triangles',mesh,i) for i in range(lods)])
b=mesh.get_bounds()
info['extents']=[b.box_extent.x,b.box_extent.y,b.box_extent.z]
times={};waves={}
for n,v in auth['actions'].items():
    a=u.load_asset(root+'/Animations/A_BriarHood_'+n)
    dur=a.get_play_length()
    times[n]=dict(duration=dur,lock=prop(a,'force_root_lock'),root=prop(a,'enable_root_motion'),skeleton=name(prop(a,'skeleton')))
    record(n,abs(dur-v['duration'])<.005 and prop(a,'force_root_lock') and not prop(a,'enable_root_motion') and prop(a,'skeleton')==ske)
for p,a in read.items():
    if '/Audio/' in p:
        waves[a.get_name()]=dict(loop=prop(a,'looping'),duration=prop(a,'duration'),channels=prop(a,'num_channels'))
        record(a.get_name(),isinstance(a,u.SoundWave) and not prop(a,'looping'))
    if '/Textures/' in p:
        record(a.get_name(),prop(a,'srgb')==a.get_name().endswith('_BC') and (not a.get_name().endswith('_N') or prop(a,'flip_green_channel')))
info.update(clips=times,waves=waves,checks=checks,packages=len(read),failures=[k for k,v in checks.items() if not v])
(report/'readback.json').write_text(json.dumps(info,indent=2),encoding='utf8')
print('BRIAR_READBACK',info['failures'],flush=True)
