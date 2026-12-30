from pathlib import Path
import sys,json,re,numpy as np
att,dst,src=map(Path,sys.argv[1:4])
sys.path.insert(0,str(att))
from fit_claws import *
b=load_bear(dst)
a=np.load(src/'Rig/BearMotion.npz')
s=Support(b,src/'Exports/GrizzlyBear_R6Claws.glb')
x,y,z=s.v.T
head=(z>.63)&(y>.59)
def points(w,select):
    return np.stack([s.map[select] @ np.c_[ (w@b.ib)[:,:,axis,:].reshape(len(w),-1),np.tile(np.eye(4)[axis],(len(w),1)) ].T for axis in range(3)],-1).transpose(1,0,2)*200

out=Path(sys.argv[4])
params=(att.parents[3]/'Source/FPSGAME/Monsters/GrizzlyTuning.h').read_text(encoding='utf8')
stand=sum(float(re.search(r'\b'+name+r'=([0-9.]+)f',params).group(1)) for name in ('ForeOffset','ForeRadius','PlayerRadius','BrakePad'))
report={}
for r in ('idle','run','walk','AttackPounce','AttackSingleSweep','AttackTripleClaw'):
    w=b.global_pose(a[r]);nose=points(w,head)
    hz=nose[:,:,2].max(1)
    span=np.linalg.norm(nose[:,:,[0,2]],axis=2).max(1)
    report[r]=dict(max_forward_cm=float(hz.max()),max_horizontal_cm=float(span.max()),brake_cm=stand,min_clearance_at_brake_cm=float(stand-span.max()))
# Count possible old logic stalls before launch using pure source curve and
# variable frame phase. Assume free lane, no collision and perfect movement.
p=np.round(a['travel_m']*100,4)
def old(hz,offset):
    k=-1.
    for nexttime in np.arange(offset,112+60/hz,60/hz):
        while k<nexttime:
            u=min(nexttime,int(np.floor(k))+1.)
            distance=np.interp(u,np.arange(len(p)),p)-np.interp(k,np.arange(len(p)),p)
            if .001<distance<.01:return float(k)
            k=u
    return 112.
report['old_subframe_samples']={}
for hz in (15,30,60,90,120,144,165,240):
    frames=np.array([old(hz,phase) for phase in np.arange(100)/100*60/hz])
    report['old_subframe_samples'][str(hz)]=int(np.count_nonzero(frames<112.))
report['note']='Old subframe counts are synthetic 100 start phases per sample frequency with a flat unobstructed floor. Not observed player incident rates.'
(out/'capture_geometry.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report))
