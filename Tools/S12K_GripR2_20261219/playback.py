from pathlib import Path
import os,unreal as u,json
from array import array
O=Path(os.environ['S12K_WORK'])
P=u.AnimPoseExtensions
mesh=u.load_asset('/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny')
opt=u.AnimPoseEvaluationOptions()
opt.optional_skeletal_mesh=mesh
opt.evaluation_type=u.AnimDataEvalType.COMPRESSED
opt.should_retarget=True
opt.incorporate_root_motion_into_pose=False
def pack(t):
    return [getattr(t.translation,c) for c in 'xyz']+[getattr(t.rotation,c) for c in 'xyzw']+[getattr(t.scale3d,c) for c in 'xyz']

def dump(asset,key,dst):
 clip=u.load_asset(asset)
 n=max(1,round(clip.get_play_length()*120)) if 'idle' not in key and not key.startswith('grip_') else 0
 buf=array('f')
 for i in range(n+1):
  pose=P.get_anim_pose_at_time(clip,min(i/120.,clip.get_play_length()),opt)
  for bn in names:
   tf=P.get_bone_pose(pose,bn,u.AnimPoseSpaces.LOCAL)
   p,q,t=tf.translation,tf.rotation,tf.scale3d
   buf.extend((p.x,p.y,p.z,q.x,q.y,q.z,q.w,t.x,t.y,t.z))
 dst.mkdir(exist_ok=True,parents=True)
 (dst/(key+'.bin')).write_bytes(buf.tobytes())
 print('R2_INPUT',key,n+1)

names=json.loads((O/'skin.json').read_text('utf8'))['names']

for f,bank in json.loads((O/'catalog.json').read_text('utf8')).items():
 for clip in bank['clips']:
  if clip['key'] in ('idle','aim_idle','sprint_loop','super_sprint_in','super_sprint_loop','super_sprint_out','reload_drum','reload_empty_drum'):
   dump(clip['path'],clip['key'],O/'R2'/f)
