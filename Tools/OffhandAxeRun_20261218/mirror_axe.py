"""Bake the in-project single main-hand axe run in camera coordinates for the left pistol rig."""
from pathlib import Path
import json, sys
import numpy as np
root=Path(__file__).resolve().parents[2]
p=root/'SourceAssets'
sys.path[:0]=[str(p/'Kukri20261020'),str(p/'DualKukriIdle20261025')]
from dual_rig import DualRig
from kmath import T,qmat,qfrommat,mesh_to_cam

clip=json.loads((p/'Kukri20261020/Clips/Run.json').read_text(encoding='utf-8'))
# LocomotionClip resolves the single tactical hatchet to "Run".
# The shared animation locates WPN_root. Retain the left-hand attachment,
# proportions and blade edge by reflecting through DualRig's blade plane.
rig=DualRig()
cam=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
lines=['// Generated from single A_Kukri_Run with Tools/OffhandAxeRun_20261218/mirror_axe.py.',
       '// 120 Hz in camera cm. Reflect the blade plane as well as the arm, keeping edge +X.',
       'inline constexpr float SampleHz='+str(int(clip['fps']))+'.f;',
       'inline const FAxeKey Cycle[]={']
def values(v):
    return ','.join(f'{x:.7f}' for x in v)
previous=None
for f in clip['frames'][:-1]:
    w=rig.R.rig.world({n:T(*f[n]) for n in rig.R.rig.names})
    head=rig.left_kukri(w['WPN_root'])
    position=mesh_to_cam(head.p)
    rotation=qfrommat(cam@qmat(head.q))
    if previous is not None and np.dot(rotation,previous)<0.:rotation=-rotation
    previous=rotation
    upper,elbow=(mesh_to_cam(rig.to_left(w[n].p)) for n in ('upperarm_r','lowerarm_r'))
    lines.append('    {FVector('+values(position)+'),FQuat('+values(np.roll(rotation,-1))+'),FVector('+values(upper)+'),FVector('+values(elbow)+')},')
out=root/'Source/FPSGAME/Weapons/Kukri/PistolAxeRun.inl'
out.write_text('\n'.join(lines+['};','']),encoding='utf-8')
print(out,len(clip['frames'])-1)
