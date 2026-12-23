"""Measure chain lengths, swing and signed axial wrist residuals on UE's compressed bone tracks."""
from pathlib import Path
from scipy.spatial.transform import Rotation
import numpy as np,json,sys
root=Path(sys.argv[1]);base=root/'Master'
poses=json.loads((root/'Receipts/armcheck.json').read_text())
ref=poses.pop('reference')
names=list(json.loads((base/'bind.json').read_text()))
locals0=json.loads((base/'bind.json').read_text())
flip=np.diag([1.,-1.,1.])
reports={}
def unit(v):return v/np.maximum(1e-12,np.linalg.norm(v,axis=-1)[:,None])
def rot(q):return Rotation.from_quat(q).as_matrix()
for name,frames in poses.items():
    src=np.load(base/(name+'.npy'))
    r={k:np.array([frame[k]for frame in frames]) for k in ref}
    pos={k:data[:,:3] for k,data in r.items()}
    R={k:rot(data[:,3:])@rot(ref[k][3:]).T for k,data in r.items()}
    row={'frames':len(frames)}
    for side in ['r','l']:
        upper,lower,hand,mid=[k+'_'+side for k in ['upperarm','lowerarm','hand','middle_01']]
        fore=unit(pos[hand]-pos[lower]);palm=unit(pos[mid]-pos[hand])
        bend=np.degrees(np.arccos(np.sum(fore*palm,axis=1).clip(-1,1)))
        wrist=R[hand]@R[lower].transpose(0,2,1)
        q=Rotation.from_matrix(wrist).as_quat()
        twist=(2*np.arctan2(np.sum(q[:,:3]*fore,axis=1),q[:,3])+np.pi)%(2*np.pi)-np.pi
        length_err=max(np.max(abs(np.linalg.norm(pos[h]-pos[l],axis=1)-np.linalg.norm(np.subtract(ref[h][:3],ref[l][:3]))))
                       for h,l in [(hand,lower),(lower,upper)])
        delta=np.degrees(Rotation.from_matrix(wrist[1:]@wrist[:-1].transpose(0,2,1)).magnitude())
        row[side]=dict(bend_max_deg=float(max(bend)),twist_max_deg=float(np.abs(np.degrees(twist)).max()),
                       local_jump_max_deg=float(delta.max()),max_length_error_cm=float(length_err))
    peaks={}
    for k in ref:
        expected=(src[:,names.index(k)]@np.r_[locals0[k][1],1])[:,:3]@flip
        peaks[k]=float(np.linalg.norm(expected-pos[k],axis=1).max())
    row['source_delta_cm']=peaks
    if name=='Slash':
        previous=np.load(Path(sys.argv[2])/'Master/Slash.npy')
        grip=names.index('grip_r')
        pts=np.load(base/'axe.npz')['v']@np.load(base/'rest.npy').T
        worst=0.
        for f in range(45,73):
            axis=flip@R['grip_r'][f]@flip
            p=flip@pos['grip_r'][f]
            old=previous[f,grip]
            diff=(pts@(axis-old[:3,:3]).T+p-(old@np.r_[locals0['grip_r'][1],1])[:3])
            worst=max(worst,np.linalg.norm(diff,axis=1).max())
        row['max_axe_vs_original_hit_window_cm']=float(worst)
    reports[name]=row
    print(name,len(frames), 'r', [round(v,3) for v in row['r'].values()],'l',[round(v,3) for v in row['l'].values()], 'joint error',round(max(peaks.values()),3),'axe',row.get('max_axe_vs_original_hit_window_cm',''))
(root/'Receipts/arms-measured.json').write_text(json.dumps(reports,indent=2))
