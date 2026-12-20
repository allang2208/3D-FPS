import sys,json,gzip,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.dont_write_bytecode=True
from pose_data import *
w=work/'FourFinger_R2';dest=out/'FourFinger_R2'
source=Path('F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/FourFinger_R2')
before=work/'ThreeFinger_R1'
NAMES=['ash12_0','m4a1_0']
def X(A,rate=1.):
    t=np.eye(4);t[:3,:3]=rot(A[3:7]);t[:3,3]=A[:3]*rate
    return t
def matvec(T,p):
    return p@T[:3,:3].T+T[:3,3]
def qfile(n,k):
    f=before/(n+'_'+k+'.json.gz')
    if f.exists():return f
    if n=='ash12_0':return root/'Work/ASH12_Oden_Game_20261218/SupportR2'/(k+'.json.gz')
    raise FileNotFoundError(str(f))
names=['hand_l']+[f'{d}_{j}_l' for d in digits for j in ['metacarpal','01','02','03'] if j!='metacarpal' or d!='thumb']
ix={n:i for i,n in enumerate(names)}
chains=np.array([[ix[f'{d}_0{j}_l'] for j in (1,2,3)] for d in digits])
class Hand:
    def __init__(self,n='ash12_0',k='gloves'):
        data=np.load(before/f'{n}_{k}.npz');self.__dict__.update({i:data[i] for i in data})
        self.old=self.T.copy()
        ref=pose(work/'m4a1_0'/'four.pose')
        self.local4=np.linalg.inv(X(ref[names[13]]))@X(ref[names[14]])
        # Rotate the little finger at the original MCP. Its axes follow the released four-digit source.
        goal=self.T[13]@self.local4
        rotation=goal[:3,:3]@self.T[14,:3,:3].T
        roll=np.eye(4);roll[:3,:3]=rotation;roll[:3,3]=self.T[14,:3,3]-rotation@self.T[14,:3,3]
        self.T[14:17]=roll@self.T[14:17]
        self.P=np.c_[self.v,np.ones(len(self.v))]
        self.group=self.W.argmax(1)
        self.y=np.einsum('ij,nj->ni',np.eye(4),self.P)
        self.A=np.einsum('nij,kj->kni',self.B,self.P)*self.W[:,:,None]
        self.A=self.A.reshape(len(self.v),-1).copy()
    def skin(self,Q,ids=None):
        return (self.A if ids is None else self.A[ids])@Q[:,:3].transpose(0,2,1).reshape(-1,3)
    def faces(self):
        return self.W[self.f].mean(1).argmax(1)
