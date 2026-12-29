"""Save the PKM inspect in an independent package. No reload or shared skeleton writes."""
from pathlib import Path
import hashlib,json,sys
from array import array
base=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(base/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=base.resolve():raise RuntimeError('Expected FPSGAME')
job=base/'Work/PKM_InspectReturn_R1_20261229'
before=json.loads((job/'capture.json').read_text())
plan=json.loads((job/'channels.json').read_text())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def file(k):return base/'Content'/(k[6:]+'.uasset')
for role,entry in before.items():
 if digest(file(entry['path']))!=entry['sha']:raise RuntimeError('Reference changed '+role)
original=before['inspect']['path']
target=original.replace('/Animations/','/InspectReturnR1/Animations/')
src=job/'return.bin'
if digest(src)!=plan['sha256']:raise RuntimeError('Revised take')
names=plan['bones']
if len(names)!=250 or any(not n.endswith('_l') for n in plan['tracks']):raise ValueError('Left arm keys expected')
E=u.EditorAssetLibrary
if file(target).exists() or E.does_asset_exist(target):raise FileExistsError(target)
api=u.WeaponAnimationAuthoring
clip=E.duplicate_asset(original,target)
if not clip or not api.finalize_authored_animation(clip):raise RuntimeError('Cannot copy '+original)
ctl=clip.get_editor_property('controller')
model=clip.get_editor_property('data_model_interface')
n=int(model.get_number_of_keys())
if n!=343 or abs(clip.get_play_length()-5.70)>.001:raise RuntimeError('Wrong inspection clock')
tracked={str(k) for k in model.get_bone_track_names()}
values=array('f');values.frombytes(src.read_bytes())
ctl.open_bracket('PKM inspection: return to support grip',False)
try:
 for name in plan['tracks']:
  if name not in tracked:ctl.add_bone_curve(name,False)
  ids=range(names.index(name)*10,len(values),len(names)*10)
  if not ctl.set_bone_track_keys(name,[u.Vector(*values[j:j+3]) for j in ids],
                                      [u.Quat(*values[j+3:j+7]) for j in ids],
                                      [u.Vector(*values[j+7:j+10]) for j in ids],False):raise RuntimeError(name)
finally:ctl.close_bracket(False)
if not api.finalize_authored_animation(clip):raise RuntimeError(target)
E.set_metadata_tag(clip,'PKM_InspectReturn_R1',plan['sha256'])
if not u.EditorLoadingAndSavingUtils.save_packages([clip.get_outermost()],False):raise RuntimeError('Save failed '+target)
record=dict(path=target,package=digest(file(target)),source=before['inspect'],sample_count=n,length=clip.get_play_length(),tracks=plan['tracks'])
(job/'import.json').write_text(json.dumps(record,indent=2))
# The requested inspection includes the final authored return after storing the clip.
mesh=u.load_asset('/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular')
poses=array('f')
for j in range(n):
 for x in u.AnimationLibrary.get_bone_poses_for_time(clip,names,min(j/60.,clip.get_play_length()),False,mesh):
  p,q,s=x.translation,x.rotation,x.scale3d
  poses.extend((p.x,p.y,p.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z))
(job/'returned.bin').write_bytes(poses.tobytes())
u.log('PKM_INSPECT_RETURN_SAVED '+target)
