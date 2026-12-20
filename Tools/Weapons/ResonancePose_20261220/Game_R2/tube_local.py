from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from seat import *
from mathutils import Matrix
def choose(n):
    route=np.load(tmp/(n+'_smooth.npy'))
    G=tree(*shape_in_frame(n))
    skin=Hand(n,'skin');glove=Hand(n)
    def check(H):
        for h in [glove,skin]:
            p=h.skin(H);A=tree(p,h.f)
            if A.overlap(G):return False
            g=h.faces()
            for i,j in A.overlap(A):
                if i>=j or names[g[i]].split('_')[0]==names[g[j]].split('_')[0] or 'hand_l' in (names[g[i]],names[g[j]]):continue
                a,b=h.f[i],h.f[j]
                if not set(a)&set(b) and np.linalg.norm(p[a,None,:]-p[b][None,:,:],axis=2).min()>.005:return False
        return True
    samples=[(a,b) for a in [0,.1,.2,.3,.4,.5,.7,1.0] for b in [0,.1,.2,.3,.4,.55,.7,1.]]
    for a,b in sorted(samples,key=lambda x:x[0]*x[0]+x[1]*x[1]):
        y=route[1].copy()
        for k,s in [(6,a),(10,-b)]:
            m=np.asarray(Matrix.Rotation(np.deg2rad(s),3,'Y'))
            anchor=y[k,:3,3]
            y[k:k+3,:3,:3]=m@y[k:k+3,:3,:3]
            y[k:k+3,:3,3]=(y[k:k+3,:3,3]-anchor)@m.T+anchor
        if check(y):
            route[1]=y
            print(n,'relax angles',a,b,flush=True);np.save(tmp/(n+'_smooth.npy'),route);return
    print(n,'retain fit')
for n in ('m870_0','super90_0'):choose(n)
