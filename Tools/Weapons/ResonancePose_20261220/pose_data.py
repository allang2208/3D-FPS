from pathlib import Path
import json,sys,numpy as np
root=Path(__file__).resolve().parents[3]
work=root/'Work/ResonancePose_20261220'
out=Path('F:/FPSGAMEData/ArtReviews/Weapons/ResonancePose_20261220')
cases=json.loads((work/'cases.json').read_text('utf8'))
def raw(p):
    with p.open('rb') as h:
        n,m=np.fromfile(h,'i',2);v=np.fromfile(h,'f',n*3).reshape(-1,3).astype('d');f=np.fromfile(h,'I',m).reshape(-1,3)
    return v,f
def pose(p):
    return {l.split()[0].lower():np.asarray(l.split()[1:],dtype='d') for l in p.read_text('utf8').splitlines()}
digits=['index','middle','ring','pinky','thumb']
def left(B):
    return [k for k in B if k.endswith('_l') and any(k.startswith(s+'_') for s in digits) and k.split('_')[1] in ('01','02','03','metacarpal')]
def trim(p,f,lo,hi):
    xyz=p[f];mask=((xyz.max(1)>=lo)&(xyz.min(1)<=hi)).all(1)
    idx,inv=np.unique(f[mask].ravel(),return_inverse=True)
    return p[idx],inv.reshape(-1,3)
def unit(q):
    return q/np.linalg.norm(q)
def rot(q):
    x,y,z,w=unit(q)
    return np.array([[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],[2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],[2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]])
def local(A):
    H=A['hand_l']
    return (np.array([A[k][:3] for k in sorted(left(A))])-H[:3])@rot(H[3:7])
def diff(a,b):
    delta=lambda k:float(np.linalg.norm(a[k][:3]-b[k][:3]))
    angle=lambda k:float(np.degrees(2*np.arccos(np.clip(abs(a[k][3:7]@b[k][3:7]),0.,1.))))
    hand='hand_l'
    if hand not in a:return {}
    return dict(shape=round(float(np.max(np.linalg.norm(local(a)-local(b),axis=1))),3) if left(a) else None,wrist=round(delta(hand),3),angle=round(angle(hand),3),elbow=round(delta('lowerarm_l'),3),fingers=round(max([delta(k) for k in left(a) if k in b]+[0]),3),fingerAngle=round(max([angle(k) for k in left(a) if k in b]+[0]),3))
