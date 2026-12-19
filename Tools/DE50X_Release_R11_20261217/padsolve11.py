"""Find the first unobstructed thumb pad position above the rotating contact face."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from pairs6 import *
d=np.load(out/'bridge.npz');p=d['p'];m=d['m']
me=np.load(out/'lever.npz')
tips=weights[:,np.where(skin['names']=='thumb_03_r')[0][0]]
flt=(tips[right].max(1)>.02)
ids,tri=np.unique(right[flt],return_inverse=True)
tri=tri.reshape(-1,3)
def smooth(a,b,x):
    v=np.clip((x-a)/(b-a),0,1);return v*v*(3-2*v)
correction=np.zeros(len(p))
for f in range(156,239):
    lever=me['flat']+me['track'][f]*me['delta']
    mesh=mk(lever,me['faces'])
    local=transform(p[f,ids],np.linalg.inv(m[f,0]))
    weights1=smooth(33.25,35.26,local[:,1])
    shift=np.outer(weights1,[0.,0.,1.])
    def hit(z):return len(mk(local+shift*z,tri).overlap(mesh))>0
    if not hit(0.):continue
    lo=0.;hi=1.05
    if hit(hi):raise RuntimeError('tip jam '+str(f))
    for k in range(12):
        mid=.5*(lo+hi)
        if hit(mid):lo=mid
        else:hi=mid
    correction[f]=hi
np.save(out/'press_delta.npy',correction)
print('Delta',correction[170:232:2].round(3))
