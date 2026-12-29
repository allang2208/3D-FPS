"""Evaluate PKM's actual follower skin, using the same joint keys as FPSArmJointCorrectiveComponent."""
from pathlib import Path
import sys,os,gzip,json
os.environ['OPENBLAS_NUM_THREADS']='1'
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'ReloadArms_R5_20261229'))
from view import base,work,idx,bind,names,parents,take,unit,fk,np,Rotation as R,csr_matrix
from scipy.spatial import cKDTree
from functools import lru_cache
out=base/'Work/PKM_ReloadArms_R6_20261229'
def angle(a,b):return np.rad2deg(np.arccos((unit(a)*unit(b)).sum(-1).clip(-1.,1.)))
def qrot(g,j):
    return g[j,:3,:3]/np.linalg.norm(g[j,:3,:3],axis=0)
def curves(g,side,shapes):
    def J(n):return idx(n+'_'+side)
    def along(frame,i,j):return unit(frame[i,:3,3]-frame[j,:3,3])
    upper,elbow,wrist,roll,middle=[J(k) for k in ['upperarm','lowerarm','hand','lowerarm_twist_01','middle_01']]
    def bend(frame):return angle(along(frame,elbow,upper),along(frame,wrist,elbow))
    rest=bend(bind);el=bend(g)
    f=along(bind,middle,wrist);r=along(bind,J('index_metacarpal'),J('pinky_metacarpal'))
    r=unit(r-(r@f)*f);z=np.cross(f,r)
    I=qrot(bind,roll)@qrot(g,roll).T@along(g,middle,wrist)
    flex=np.degrees(np.arctan2(-I@z,I@f));dev=np.degrees(np.arctan2(I@r,I@f))
    sane=np.clip((max(abs(flex),abs(dev))-95.)/40.,0,1);sane=1.-sane*sane*(3.-2.*sane)
    suff='_'+side.upper()
    coeff={}
    for k,x in [(20,(rest-el)/(rest-20)),(75,min((el-rest)/(75-rest),(110-el)/35)),
            (110,min((el-75)/35,(135-el)/25)),(135,(el-110)/25)]:
        coeff['JC_ElbowFlex'+str(k)+suff]=np.clip(x,0.,1.)
    for k,x in [('FlexA',flex/40),('FlexB',-flex/40),('Radial',dev/20),('Ulnar',-dev/35)]:
        coeff['JC_Wrist'+k+suff]=np.clip(x,0.,1.)*sane
    def mcp(p,n):
        a,b,c=[J(n+'_'+name) for name in ('metacarpal','01','02')]
        return angle(along(p,b,a),along(p,c,b))
    digits=np.array([max(0.,mcp(g,n)-mcp(bind,n)) for n in ('index','middle','ring','pinky')])
    rel=qrot(g,elbow).T@qrot(g,wrist)@qrot(bind,wrist).T@qrot(bind,elbow)
    q=R.from_matrix(rel).as_quat(canonical=True)
    axial=np.degrees(2.*np.arctan2(q[:3]@(qrot(bind,elbow).T@along(bind,wrist,elbow)),q[3]))
    sig=np.r_[el,flex,dev,axial,digits]
    for k in shapes:
        if k.startswith('JC_Grip'+suff+'_'):
            dist=(digits-np.array(k.split('_')[3:],float))/12.
        elif k.startswith('JC_Pose'+suff+'_'):
            dist=sig-np.array([v.replace('m','-') for v in k.split('_')[3:]],float)
            dist[3]=(dist[3]+180)%360-180
            dist/=np.array([12,12,10,20,15,15,15,15])
        else:continue
        coeff[k]=np.exp(-.5*(dist@dist))
    return {k:float(v) for k,v in coeff.items() if v>=.001}
@lru_cache(None)
def follower(tag):
    with gzip.open(work/(tag+'.json.gz'),'rt',encoding='utf8') as fd:data=json.load(fd)
    p=np.array(data['points']);f=np.array(data['faces']);section=np.array(data['sections'])
    if tag!='BlueMage':f=f[~np.isin(section,data['covers'])]
    bone_names=sorted(set(k for row in data['weights'] for k in row))
    joints=[idx(k) for k in bone_names]
    source=np.array([data['bind'][k] for k in bone_names])
    b=np.tile(np.eye(4),(len(joints),1,1))
    b[:,:3,:3]=R.from_quat(source[:,3:7]).as_matrix()*source[:,None,7:]
    b[:,:3,3]=source[:,:3]
    ib=np.linalg.inv(b)
    i,j,w=np.array([(i,bone_names.index(k),wt) for i,r in enumerate(data['weights']) for k,wt in r.items()]).T
    i=i.astype(int);j=j.astype(int);w/=np.bincount(i,w)[i]
    def build(pos):
        return csr_matrix(((pos[i]*w[:,None]).ravel(),(i.repeat(4),(j[:,None]*4+np.arange(4)).ravel())),shape=(len(p),4*len(joints)))
    sk=build(np.c_[p,np.ones(len(p))]);motion={}
    if tag!='BlueMage':
        bank=np.load(out/(tag+'_morphs.npz'))
        dist,remap=cKDTree(bank['pts']).query(p)
        if max(dist)>.001:raise ValueError('Different arm reference surface')
        for k in bank.files:
            if k=='pts':continue
            delta=bank[k][remap];delta[abs(delta)<.00002]=0
            if np.max(abs(delta))>.0001:
                motion[k]=build(np.c_[delta,np.zeros(len(p))]);motion[k].eliminate_zeros()
    def posed(g):
        tr=(g[joints]@ib)[:,:3].transpose(0,2,1).reshape(-1,3)
        vertices=sk@tr
        if motion:
            for side in ('l','r'):
                for name,val in curves(g,side,motion).items():
                    if name in motion:vertices+=val*(motion[name]@tr)
        return vertices
    return p,f,posed
