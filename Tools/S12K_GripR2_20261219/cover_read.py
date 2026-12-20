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


catalog=json.loads((O.parent/'catalog.json').read_text('utf8'))
rate=240
modes=['idle','draw_first','fire','fire_ads','reload_empty','reload_empty_ext','reload_empty_drum']
result={}
for family,bank in catalog.items():
 result[family]={}
 for clip in bank['clips']:
  key=clip['key']
  if key not in modes:continue
  seq=u.load_asset(clip['path'])
  if not mesh or not seq:raise RuntimeError(clip['path'])
  n=round(seq.get_play_length()*rate) if key!='idle' else 0
  rows=[]
  for i in range(n+1):
   pose=P.get_anim_pose_at_time(seq,min(i/rate,seq.get_play_length()),opt)
   rows.append(pack(P.get_bone_pose(pose,'WPN_bolt',u.AnimPoseSpaces.LOCAL)))
  result[family][key]=dict(path=clip['path'],values=rows)
 print('P05_TRACKS',family,len(result[family]),flush=True)
(O/'compressed_tracks.json').write_text(json.dumps(dict(fps=rate,data=result),separators=(',',':')),'utf8')
