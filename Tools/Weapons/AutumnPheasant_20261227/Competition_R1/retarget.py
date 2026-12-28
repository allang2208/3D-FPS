"""Transfer approved contact coordinates, rolls and finger curls into 725's own idle pose."""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parent.parent/'Foregrips_R1'))
from coordinates import *
from comp import OUT,FG
from station import *
poses=read(FG/'source_poses.json')
super90=read(ART/'Super90_MW22_20261222/MannyRig/ue_super90_manny_probe.json')
grip=poses['base']
fore=mat(grip['world']['tag_guard_attach'])@np.linalg.inv(bind(ref['tag_guard_attach']))
shift=np.eye(4)
shift[:3,3]=np.subtract(ORIGIN,DONOR)
arm=('clavicle_l','upperarm_l','upperarm_twist_01_l','upperarm_twist_02_l','lowerarm_l','lowerarm_twist_01_l','lowerarm_twist_02_l','hand_l')
digits=[k for k in names if k.endswith('_l') and k.split('_')[0] in ('index','middle','ring','pinky','thumb')]
def trs(m):
    scl=np.linalg.norm(m[:3,:3],axis=0)
    q=Rotation.from_matrix(m[:3,:3]/scl).as_quat(canonical=True)
    return [m[:3,3].tolist(),q.tolist(),scl.tolist()]
result={}
for family in FAMILIES:
    donor=poses[family]
    # Full donor contact in its seated space, moved by the same delta as the mesh.
    mapping=fore@shift@bind(super90['bones']['WPN_root'])@np.linalg.inv(mat(donor['world']['WPN_root']))
    world={key:mat(grip['world'][key]) for key in names}
    target={k:mapping@mat(donor['world'][k]) for k in arm}
    # Runtime carries upperarm_l by the clavicle delta. Place that pivot so its
    # unchanged bind offset reaches the original Manny shoulder solution exactly.
    shoulder=target['upperarm_l'][:3,3]
    offset=mat(grip['local']['upperarm_l'])[:3,3]
    target['clavicle_l'][:3,3]=shoulder-target['clavicle_l'][:3,:3]@offset
    world.update(target)
    local={key:grip['local'][key] for key in names}
    for key in arm:
        par=ref[key]['parent']
        local[key]=trs(np.linalg.inv(world[par])@world[key])
    for key in digits:
        p,_,s=grip['local'][key]
        local[key]=[p,donor['local'][key][1],s]
    result[family]=dict(source=donor['source'],pose=local)
write(OUT/'poses_725.json',result)
print('AP725 grip references',len(result),'arm chain',len(arm),'digits',len(digits))
