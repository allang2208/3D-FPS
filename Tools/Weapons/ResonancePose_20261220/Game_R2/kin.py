from common_batch import *
import gzip
from functools import lru_cache
def rigid(A):
    u,_,vt=np.linalg.svd(A);return u@vt
plan=info()['catalog']
mounts=json.loads((batch/'mounts.json').read_text('utf8'))
def X(A,rate=1.):
    t=np.eye(4);t[:3,:3]=rot(A[3:7]);t[:3,3]=A[:3]*rate
    return t
def chain(n,key):
    p=pose(old/n/(key+'.pose'))
    return np.stack([X(p[k]) for k in names])
def grip_frame(n):
    m=mounts[n];return np.array(m['turn']),np.array(m['anchor'])
def put(T,R,t):
    q=T.copy();q[:,:3,:3]=R@T[:,:3,:3];q[:,:3,3]=T[:,:3,3]@R.T+t;return q
names=['hand_l']+[f'{d}_{j}_l' for d in digits for j in ['metacarpal','01','02','03'] if j!='metacarpal' or d!='thumb']
ix={n:i for i,n in enumerate(names)}
chains=np.array([[ix[f'{d}_0{j}_l'] for j in (1,2,3)] for d in digits])

parent=np.array([-1]+[0 if 'metacarpal' in k or k=='thumb_01_l' else j-1 for j,k in enumerate(names) if j>0])
def origin(n):
    fam=n.rsplit('_',1)[0]
    return 'prior' if fam in ['m249','m870','super90','saiga12k','svch','rsh12'] else 'first'
def geometry(n,key):
    g=json.load(gzip.open(batch/'Input'/(key+'.json.gz'),'rt'))
    p=np.array(g['positions'])*10.;t=np.array(g['triangles'])
    weights=np.zeros((len(p),len(names)))
    for i,r in enumerate(g['weights']):
        for b,a in r.items():
            if b.lower() in ix:weights[i,ix[b.lower()]]=a
    ok=weights.sum(1)>.47
    t=t[ok[t].all(1)];ids,f=np.unique(t.ravel(),return_inverse=True)
    v=p[ids];wt=weights[ids];wt/=wt.sum(1,keepdims=True)
    B=np.linalg.inv(np.array([X(np.array(g['rest'][k]),10.) for k in names]))
    np.savez(tmp/(key+'_hand.npz'),v=v,f=f.reshape(-1,3),W=wt,B=B)
    # Bone hierarchy and bind poses are the inputs used for offline shoulder and twist setup.
    if key.endswith('_skin'):save(tmp/(key+'_rig.json'),{a:b for a,b in g['rest'].items() if a.endswith('_l')})
def local(T):
    q=np.linalg.inv(T[parent])@T;q[0]=T[0];return q
def orient(n):
    # Match the palm and finger reference frame of each weapon, not the new wrist location.
    H=chain(n,origin(n));D=local(H)
    A=chain('ash12_0','first')
    probe=np.load(wp/'ash12_0_R2.npz')['T']
    a1=chain('m4a1_0','first')
    if n.startswith(('m4a1','hk416','m16a2','rsh12')):
        probe=np.load(wp/'m4a1_0_R2.npz')['T'].copy()
        r,t=grip_frame('m4a1_0');probe=put(probe,r.T,-r.T@t)
        A=a1
    if n.startswith(('m870','super90')):
        A=a1
    if not n.startswith(('super90','m870')):
        if n.startswith(('m16a2','ash12')):
            return np.load(wp/'ash12_0_R2.npz')['T'].copy()
        probe=np.load(wp/'m4a1_0_R2.npz')['T']
        r,t=grip_frame('m4a1_0')
        return put(probe,r.T,-r.T@t)
    # Alternate native axes on the two tube-fed shotguns.
    b0=H[0,:3,:3]@A[0,:3,:3].T
    if n.startswith(('m870','super90')):
        b0=rigid((H[1:,:3,3]-H[0,:3,3]).T@(A[1:,:3,3]-A[0,:3,3]))
    Q=probe.copy()
    Q[:,:3,:3]=probe[:,:3,:3]@A[:,:3,:3].transpose(0,2,1)@b0.T@H[:,:3,:3]
    for i,j in enumerate(parent):
        if i:Q[i,:3,3]=Q[j,:3,3]+Q[j,:3,:3]@D[i,:3,3]
    return Q
class Hand:
    def __init__(self,n,k='gloves'):
        data=np.load(tmp/(plan[n][k]+'_hand.npz'));self.__dict__.update({i:data[i] for i in data})
        self.T=orient(n)
        self.P=np.c_[self.v,np.ones(len(self.v))]
        self.group=self.W.argmax(1)
        self.A=np.einsum('nij,kj->kni',self.B,self.P)*self.W[:,:,None]
        self.A=self.A.reshape(len(self.v),-1).copy()
    def skin(self,Q,ids=None):
        return (self.A if ids is None else self.A[ids])@Q[:,:3].transpose(0,2,1).reshape(-1,3)
    def faces(self):
        return self.W[self.f].mean(1).argmax(1)
def shape_in_frame(n):
    m=plan[n]['grip'];data=np.load(tmp/(m+'_shape.npz'));v=data['v'];f=data['t']
    R,a=grip_frame(m)
    return (v-a)@R,f
if __name__=='__main__':
    for k in info()['hands']:geometry(None,k)
    for n in info()['grips']:
        h=Hand(n);p=h.skin(h.T)
        print(n,p.min(0).round(1),p.max(0).round(1),h.T[16,:3,3].round(2),flush=True)
