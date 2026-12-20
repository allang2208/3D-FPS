import sys,json,gzip,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.dont_write_bytecode=True
from pose_data import *
w=work/'ThreeFinger_R1';dest=out/'ThreeFinger_R1'
source=Path('F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/ThreeFinger_R1')
NAMES=['ash12_0','m4a1_0']
def X(A,rate=1.):
    t=np.eye(4);t[:3,:3]=rot(A[3:7]);t[:3,3]=A[:3]*rate
    return t
def matvec(T,p):
    return p@T[:3,:3].T+T[:3,3]
def qfile(n,k):
    f=w/(n+'_'+k+'.json.gz')
    if f.exists():return f
    if n=='ash12_0':return root/'Work/ASH12_Oden_Game_20261218/SupportR2'/(k+'.json.gz')
    raise FileNotFoundError(str(f))
names=['hand_l']+[f'{d}_{j}_l' for d in digits for j in ['metacarpal','01','02','03'] if j!='metacarpal' or d!='thumb']
ix={n:i for i,n in enumerate(names)}
chains=np.array([[ix[f'{d}_0{j}_l'] for j in (1,2,3)] for d in digits])
def prep(n):
    d=work/n
    h=pose(d/'first.pose')
    T=np.array([X(h[k]) for k in names])
    for k in ['gloves','skin']:
        js=json.load(gzip.open(qfile(n,k),'rt'))
        rest={s.lower():X(np.asarray(a),10.) for s,a in js['rest'].items()}
        v=np.array(js['positions'])*10;f=np.array(js['triangles'])
        W=np.zeros((len(v),len(names)))
        for i,e in enumerate(js['weights']):
            for name,a in e.items():
                if name.lower() in ix:W[i,ix[name.lower()]]=a
        valid=W.sum(1)>.47
        f=f[valid[f].all(1)]
        ids,fi=np.unique(f.ravel(),return_inverse=True);f=fi.reshape(-1,3)
        v=v[ids];W=W[ids];W/=W.sum(1,keepdims=True)
        B=np.linalg.inv(np.array([rest[q] for q in names]))
        np.savez(w/f'{n}_{k}.npz',v=v,f=f,W=W,B=B,T=T)
        z=Hand(n,k)
        p=z.skin(T)
        print(n,k,v.shape,f.shape,p.min(0).round(1),p.max(0).round(1))
class Hand:
    def __init__(self,n='ash12_0',k='gloves'):
        data=np.load(w/f'{n}_{k}.npz');self.__dict__.update({i:data[i] for i in data})
        self.P=np.c_[self.v,np.ones(len(self.v))]
        self.group=self.W.argmax(1)
        self.y=np.einsum('ij,nj->ni',np.eye(4),self.P)
        self.A=np.einsum('nij,kj->kni',self.B,self.P)*self.W[:,:,None]
        self.A=self.A.reshape(len(self.v),-1).copy()
    def skin(self,Q,ids=None):
        return (self.A if ids is None else self.A[ids])@Q[:,:3].transpose(0,2,1).reshape(-1,3)
    def faces(self):
        return self.W[self.f].mean(1).argmax(1)
if __name__=='__main__':
    for n in NAMES:
        if qfile('ash12_0','skin').exists() and (n=='ash12_0' or (w/'m4a1_0_gloves.json.gz').exists()):prep(n)
