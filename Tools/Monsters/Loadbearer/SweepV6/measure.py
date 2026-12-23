"""Body-space articulation & coverage on poses extracted from the compressed UE sequence."""
import json,sys,numpy as np
from scipy.spatial.transform import Rotation
from pathlib import Path
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix
from math import degrees

root=Path(sys.argv[1]);base=root/'Master'
old=Path(sys.argv[2])/'Master'
spec=json.loads((base/'bind.json').read_text())
bind={k:np.array(row[1],float) for k,row in spec.items()}
flip=np.diag([1.,-1.,1.])
points=np.load(base/'axe.npz')['v']@np.load(base/'rest.npy').T
shaft=np.array(json.loads((base/'grip.json').read_text())['shaft'])
names=list(spec)
def norm(v):return np.linalg.norm(v,axis=-1)
def unit(v):return v/np.maximum(1.e-8,norm(v)[...,None])
def dot(u,v):return np.sum(u*v,axis=-1)
def angle(u,v):return np.degrees(np.arccos(dot(unit(u),unit(v)).clip(-1,1)))
def tr(M):return M.swapaxes(-1,-2)
def rot(q):return Rotation.from_quat(q).as_matrix()
def deg(R):return np.degrees(Rotation.from_matrix(R).magnitude())
def twists(R,axis):
    q=Rotation.from_matrix(R).as_quat()
    return np.abs(np.degrees((2*np.arctan2(dot(q[:,:3],unit(axis)),q[:,3])+np.pi)%(2*np.pi)-np.pi))
def poseFromUE(path):
    raw=json.loads(path.read_text())
    ref=raw['reference']
    m={}
    for k in ref:
        f=np.array([frame[k] for frame in raw['Slash']])
        mat=np.zeros((len(f),4,4))
        mat[:,3,3]=1
        mat[:,:3,:3]=flip@rot(f[:,3:])@rot(ref[k][3:]).T@flip
        mat[:,:3,3]=f[:,:3]@flip-mat[:,:3,:3]@bind[k]
        m[k]=mat
    return m
def load(p):
    rows=np.load(p/'Slash.npy')
    return {k:rows[:,i] for i,k in enumerate(names)}
def measure(m):
    def r(k):return m[k][:,:3,:3]
    def p(k):return r(k)@bind[k]+m[k][:,:3,3]
    active=slice(52,77)
    def extent(v):return [float(v.min()),float(v.max())]
    def moment(v):
        az=np.degrees(np.unwrap(np.arctan2(v[:,0],-v[:,1])))
        speed=np.gradient(az)*60
        return int(speed[33:81].argmax()+33)
    def bone(k):
        return r(k)@tr(r(spec[k][0]))
    result={}
    for side in ['r','l']:
        h,l,b,j=[k+'_'+side for k in ['upperarm','lowerarm','hand','middle_01']]
        upper=p(l)-p(h);lower=p(b)-p(l)
        axis=unit(np.cross(upper,lower))
        hinge0=unit(np.cross(bind[l]-bind[h],bind[b]-bind[l]))
        local=bone(h)
        error=angle(r(h)@hinge0,axis)
        result[side]={'elevation_cm':extent((p(l)[:,2]-p(h)[:,2])[active]),
            'elbow_flex_deg':extent(angle(upper,lower)[active]),
            'upper_roll_peak_deg':float(twists(local,upper).max()),
            'shoulder_relative_peak_deg':float(deg(local).max()),
            'elbow_plane_error_peak_deg':float(error.max()),
            'elbow_peak_step_cm':float(norm(np.diff(p(l),axis=0)).max()),
            'wrist_rotation_peak_deg':float(twists(bone(b),lower).max()),
            'palm_bend_peak_deg':float(angle(lower,p(j)-p(b)).max()),
            'arm_length_error_cm':float(max(abs(norm(p(x)-p(y))-norm(bind[x]-bind[y])).max() for x,y in [(h,l),(l,b)]))}
    s=r('grip_r')@shaft
    hub=p('grip_r')+s*109.
    result['hub_cm']=extent(hub[active,2])
    result['peak_yaw_rate_frames']=[moment(v) for v in [r('pelvis')@[0,-1.,0],r('chest')@[0,-1.,0],p('lowerarm_r')-p('upperarm_r'),p('hand_r')-p('lowerarm_r'),s]]
    result['arm_seam_cm']=float(max(norm(p(k)[0]-p(k)[-1]) for k in m))
    return result

def sample_contacts(m,source):
    d=np.load(base/'skin.npz')
    w=d['W'];v=d['V']
    owner=w.argmax(1)
    matrices=np.stack([m[k] if k in m else source[k] for k in names],1)
    def skin(bones):
        choose=np.isin(owner,[names.index(k) for k in bones])
        op=csr_matrix((w[choose,:,None]*np.c_[v[choose],np.ones(choose.sum())][:,None,:]).reshape(choose.sum(),-1))
        return (op@matrices[:,:,:3,:].transpose(1,3,0,2).reshape(len(names)*4,-1)).reshape(choose.sum(),len(matrices),3).transpose(1,0,2)
    def closest(A,B):
        d=norm(np.maximum(0.,np.maximum(A.min(1)-B.max(1),B.min(1)-A.max(1))))
        best=1e8
        for j in np.argsort(d):
            if d[j]>=best:break
            best=min(best,float(cKDTree(A[j]).query(B[j])[0].min()))
        return best
    H=skin(['head'])
    grip=m['grip_r']
    axe=points@tr(grip[:,:3,:3])+(grip[:,:3,:3]@bind['grip_r']+grip[:,:3,3])[:,None,:]
    return {'right_forearm_to_head':closest(H,skin(['hand_r','lowerarm_r'])),
        'right_upper_to_head':closest(H,skin(['upperarm_r'])),
        'axe_to_head':closest(H,axe),
        'axe_to_other_arm':closest(axe,skin(['upperarm_l','lowerarm_l','hand_l'])),
        'axe_to_chain':closest(axe,skin(['chain_01','chain_02','chain_03','chain_04','chain_05'])),
        'axe_to_lower_body':closest(axe,skin(['apron_01','apron_02','thigh_l','thigh_r','calf_l','calf_r']))}

def coverage():
    path=np.array(json.loads((base/'arc.json').read_text()))
    results={}
    for d in [126,140,160,180,190,200,220,240,250]:
        # Standing 42 x 96 player in front, ground level. Query geometry only, not occlusion/latency.
        center=np.array([d,0,-26.])
        hits=[]
        for i,row in enumerate(path):
            for a,b,radius in [(3,4,9.),(4,5,9.),(2,4,16.),(0,2,8.)]:
                x=row[a]+np.linspace(0.,1.,160)[:,None]*(row[b]-row[a])-center
                x[:,2]-=np.clip(x[:,2],-54.,54.)
                if norm(x).min()<=42.+radius:hits.append(i+52);break
        results[str(d)]=hits
    return results
ue=poseFromUE(root/'Receipts/powercheck.json')
src=load(base)
result={'V5_source':measure(load(old)),'V6_compressed':measure(ue),
    'near_vertex_distances_cm':sample_contacts(ue,src),'sampled_reach_cm':coverage()}
result['samples']=len(ue['hand_r'])
report=json.dumps(result,indent=2)
(root/'Receipts/drive.json').write_text(report)
print(report)
