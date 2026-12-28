"""Obtain the approved Manny grip references from the game's current Super90 assets."""
import sys,gc
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from apg import *
sys.path.insert(0,str(PROJECT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
import unreal as u
def tr(t):
    p=t.translation;q=t.rotation;s=t.scale3d
    return [[p.x,p.y,p.z],[q.x,q.y,q.z,q.w],[s.x,s.y,s.z]]
def extract():
    A=u.AnimPoseExtensions
    output={}
    for key in FAMILIES+['base']:
        path=ROOT+'/Animations/A_725_idle' if key=='base' else '/Game/Weapons/Super90_MW22_20261222/Grips/A_Super90_MW22_grip_'+key
        clip=u.load_asset(path)
        pose=A.get_anim_pose_at_time(clip,0.,u.AnimPoseEvaluationOptions())
        output[key]=dict(source=clip.get_path_name(),local={str(n):tr(A.get_bone_pose(pose,n,u.AnimPoseSpaces.LOCAL)) for n in A.get_bone_names(pose)},world={str(n):tr(A.get_bone_pose(pose,n,u.AnimPoseSpaces.WORLD)) for n in A.get_bone_names(pose)})
        print('AP725_APPROVED',key,flush=True)
    write(OUT/'source_poses.json',output)
extract()
gc.collect()
