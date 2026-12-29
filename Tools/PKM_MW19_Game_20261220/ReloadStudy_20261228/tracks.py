"""Game source clocks and local R2 donor matrices. No game package output."""
from pathlib import Path
import os,json,re
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.interpolate import CubicHermiteSpline,PchipInterpolator
from scipy.ndimage import gaussian_filter1d as blur
base=Path(__file__).resolve().parents[3]
job=base/'Work/PKM_ReloadStudy_20261228'
rig=json.loads((job/'rig.json').read_text())
names=rig['names'];parents=rig['parents'];I=names.index
if not (job/'rest_live.npy').is_file():
    snap=json.loads((base/'Work/BipodDeployAnimAndPhysics_20261227/all6_probe.json').read_text(encoding='utf8'))['weapons']['pkm']
    if snap['bone_names']!=names:raise ValueError('PKM reference skeleton differs')
    binds=[snap['bones'][n]['ref'] for n in names]
    np.save(job/'rest_live.npy',np.array([[*b['p'],*b['q'],*b['s']] for b in binds]))
source=json.loads((job/'ref/source.json').read_text())
def world(v,par):
    m=np.zeros(v.shape[:2]+(4,4));m[...,3,3]=1;m[...,:3,3]=v[...,:3]
    m[...,:3,:3]=R.from_quat(v[...,3:7].reshape(-1,4)).as_matrix().reshape(*v.shape[:2],3,3)
    if v.shape[-1]>7:m[...,:3,:3]*=v[...,None,7:10]
    for i,j in enumerate(par):
        if j>=0:m[:,i]=m[:,j]@m[:,i]
    return m
def resample(v,f):
    f=f.clip(0,len(v)-1);k=f.astype(int);j=np.minimum(k+1,len(v)-1)
    a,b=v[k],v[j].copy();w=(f-k)[:,None,None]
    b[...,3:7]*=np.where((a[...,3:7]*b[...,3:7]).sum(-1,keepdims=True)<0,-1.,1.)
    out=a+(b-a)*w
    out[...,3:7]/=np.maximum(1.e-10,np.linalg.norm(out[...,3:7],axis=-1,keepdims=True))
    return out
def game_data(role):
    return np.fromfile(job/(role+'.bin'),'<f4').astype(float).reshape(-1,len(names),10)
def clock(empty):
    label='PKMEmptyKnots' if empty else 'PKMKnots'
    body=(base/'Source/FPSGAME/Weapons/LMGBoxReloadTiming.h').read_text().split(label+'[] = {')[1].split('};')[0]
    key=np.array(re.findall(r'\{\s*([\d.]+)f,\s*([\d.]+)f,\s*([\d.]+)f',body),float)
    return CubicHermiteSpline(key[:,0],key[:,1],key[:,2])
def current_cam(empty,t):
    label='ReloadEmpty' if empty else 'Reload'
    raw=(base/'Source/FPSGAME/Weapons/PKMMW19Camera.inl').read_text().split('FSample '+label+'[]')[1].split('};')[0]
    xyz=np.array(re.findall(r'\{(-?\d+),(-?\d+),(-?\d+)\}',raw),float)/32767.
    xyzw=np.column_stack([xyz,np.sqrt(1.-(xyz*xyz).sum(1))])
    return R.from_rotvec(R.from_quat(xyzw).as_rotvec()[np.clip(np.rint(t*60).astype(int),0,len(xyzw)-1)])
def ref(num):
    data=np.load(job/'ref/native'/('anim_%02d.npz'%num))
    v=np.concatenate([data['p'],data['q']],axis=2).astype(float)
    m=world(v,source['parents'])
    idx=source['names'].index
    C=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
    cam=np.linalg.inv(m[:,idx('tag_camera')])
    angles=R.from_matrix(cam[:,:3,:3]).as_euler('xyz')
    r=R.from_euler('XZY',angles[:,[0,2,1]]*[1,-1,-1]).as_matrix()
    c=C@r@C.T
    root=m[:,idx('tag_sling')]
    rot=C@root[:,:3,:3]@C.T
    off=(C@root[:,:3,3,None]*2.54)[...,0]+rot@np.array([0.,7.6,-6.25])
    return off,rot,c,m
if __name__=='__main__':
    for role in ['reload','reload_empty']:
        v=game_data(role)
        m=world(v,parents)
        body=m[:,I('WPN_root')];origin=body[0,:3,3]
        pts=[I(n) for n in ['WPN_root','hand_r','hand_l','WPN_SOCKET_Muzzle']]
        print(role,'basis',body[0].round(3))
        print('time, receiver, angles from idle, wrist, muzzle, cover angle')
        for j in range(0,len(m),18):
            delta=body[j,:3,:3]@np.linalg.inv(body[0,:3,:3])
            print(round(j/60,2),body[j,:3,3].round(1),R.from_matrix(delta).as_rotvec(degrees=True).round(1),m[j,pts[2],:3,3].round(1),m[j,pts[3],:3,3].round(1),round((R.from_quat(v[j,I('PKM_Cover'),3:7])*R.from_quat(v[0,I('PKM_Cover'),3:7]).inv()).magnitude()*57.3,2))
    p,r,c,m=ref(49)
    print('donor',r[0])
    for j in range(0,len(p),9):
        print(round(j/30,2),p[j].round(1),R.from_matrix(r[j]@r[0].T).as_rotvec(degrees=True).round(1),R.from_matrix(c[j]@c[0].T).as_rotvec(degrees=True).round(2))
