"""Inspect the requested AK hand returns in the gun frame. No gameplay or editor startup."""
import numpy as np, json,re
from pathlib import Path
from scipy.spatial.transform import Rotation as R
base=Path(__file__).resolve().parents[3]
work=base/'Work'/Path(__file__).resolve().parent.name
weapons=base/'Source/FPSGAME/Weapons'
art=(base/'Content').resolve().parent/'ArtProduction/SourceAssets/Weapons'
src=art/'AKM_MW19_20261218'
metadata=json.loads((art/'DesertEagleArt20261216/V9_Retarget_Base_A/Target.json').read_text())
j=metadata['bones'].index('hand_l')
conv=np.array(metadata['v9_bind_orientation'])[j].T@np.array(metadata['rigid_corrections'])[j].T@np.array(metadata['controls']['hand_l']['rest'])[:3,:3]
def smooth(x,a,b):
    x=np.clip((x-a)/(b-a),0.,1.)
    return x*x*(3.-2.*x)
def track(fam,clip):
    fn=work/(fam+'.json')
    if fn.exists():
        a=np.array(json.loads(fn.read_text())['data'][clip])
        pr=R.from_quat(a[:,0,3:7]).inv()
        return pr.apply(a[:,2,:3]-a[:,0,:3]),pr*R.from_quat(a[:,2,3:7])
    d=np.load(src/f'R1/Animation/Poses/{clip}.npz')
    hand=np.linalg.inv(d['actors'][:,0].astype(float))@d['bones'][:,j]
    p=hand[:,:3,3]*[-1.,1.,1.]
    lo,hi=(46.,64.) if 'drum' in clip else (28.,48.)
    p*=1.+(1./.985-1.)*(1.-smooth(np.linalg.norm(p,axis=1),lo,hi))[:,None]
    q=np.diag([-1,1,1])@hand[:,:3,:3]@conv.T@np.diag([1,-1,1])
    return p,R.from_matrix(q)
def numbers(line):return np.array([float(k) for k in re.findall(r'(-?[\d.]+)f',line)])
def slerp(a,b,t):
    return a*R.from_rotvec((a.inv()*b).as_rotvec()*t[:,None])
data=(weapons/'ResonanceData.inl').read_text()
code=(weapons/'ResonanceGripR2.inl').read_text()
stats={}
for fam in ('AKM','A762'):
    for clip in ('reload','reload_empty','reload_drum','reload_empty_drum'):
        p,q=track(fam,clip)
        key=f'A_{fam}_MW19_{clip}'
        line=next(x for x in code.splitlines() if '"'+key+'"' in x)
        start,contact,end=map(int,re.findall(r'(\d+)\.',line))
        frames=np.arange(start,end+5)
        a=1.-smooth(frames,start,contact)
        phase=.268*(1.-smooth(frames,contact-2,end))
        stats[key]={}
        for st in [x for x in data.splitlines() if '{TEXT("ue_'+fam.lower()+'")' in x]:
            tag=st.split('// ')[-1].strip()
            vals=numbers(st.split(',Route')[1])
            origin=vals[:3];axes=R.from_quat(vals[3:7])
            route=re.search(r',Route(\d+),',st).group(1)
            keys=np.array([numbers(x) for x in data.split('FKey Route'+route+'[]')[1].split('};')[0].splitlines() if '{{' in x])
            times=np.array([0.,.092,.182,.268,.351,.449,.558,.670])
            k=np.clip(np.searchsorted(times,phase)-1,0,6)
            t=(phase-times[k])/(times[k+1]-times[k])
            pos=keys[k,:3]*(1-t[:,None])+keys[k+1,:3]*t[:,None]
            rot=slerp(R.from_quat(keys[k,3:]),R.from_quat(keys[k+1,3:]),t)
            source=axes.inv().apply(p[frames]-origin)
            point=pos*(1.-a[:,None])+source*a[:,None]+(4*a*(1.-a))[:,None]*[3.6,0,-1.2]
            angle=axes.inv()*q[frames]
            wrist=slerp(rot,angle,a)
            pace=np.linalg.norm(np.diff(point,axis=0),axis=1)
            angular=np.degrees((wrist[1:]*wrist[:-1].inv()).magnitude())
            distance=np.linalg.norm(point-keys[0,:3],axis=1)
            stats[key][tag]=dict(peak_cm=round(pace.max(),3),peak_at=int(frames[pace.argmax()]),peak_deg=round(angular.max(),2),rotation_at=int(frames[angular.argmax()]),tail_cm=round(distance[-1],4),outward_cm=round(np.maximum(0,np.diff(distance)).sum(),3))
            if tag.endswith('_0'):print(key,start,contact,end,stats[key][tag], 'to_grip_cm',distance.round(1).tolist())
label='compressed' if (work/'A762.json').exists() else 'original_motion'
(work/(label+'_return.json')).write_text(json.dumps(stats,indent=2))
