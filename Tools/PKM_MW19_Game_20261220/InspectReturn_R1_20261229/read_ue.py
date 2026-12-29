"""Capture the active PKM inspect, idle and foregrip reference poses. Read-only."""
from pathlib import Path
from array import array
import os,json,hashlib,sys
base=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(base/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=base.resolve():raise RuntimeError('Expected FPSGAME')
job=base/'Work/PKM_InspectReturn_R1_20261229'
lib='/Game/Weapons/PKM_MW19_R2'
inputs=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/'PKM_MW19_GMod_20261220/ReloadStudy_R1_20261228/Inputs'
names=json.loads((inputs/'rig.json').read_text())['names']
mesh=u.load_asset('/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular')
report={}
for role in ('inspect','idle','angled','vertical','canted','prism'):
 pkg=lib+('/Animations/A_PKM_MW19_' if role in ('inspect','idle') else '/Grips/A_PKM_MW19_grip_')+role
 anim=u.load_asset(pkg)
 if not anim:raise ValueError(pkg)
 model=anim.get_editor_property('data_model_interface')
 hz=model.get_frame_rate()
 count=int(model.get_number_of_keys()) if role in ('inspect','idle') else 1
 frames=array('f')
 for j in range(count):
  for xf in u.AnimationLibrary.get_bone_poses_for_time(anim,names,min(j*hz.denominator/hz.numerator,anim.get_play_length()),False,mesh):
   t,q,s=xf.translation,xf.rotation,xf.scale3d
   frames.extend((t.x,t.y,t.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z))
 (job/(role+'.bin')).write_bytes(frames.tobytes())
 report[role]=dict(path=pkg,count=count,fps=hz.numerator/hz.denominator,duration=anim.get_play_length(),sha=hashlib.sha256((base/'Content'/(pkg[6:]+'.uasset')).read_bytes()).hexdigest())
(job/'capture.json').write_text(json.dumps(report,indent=2))
