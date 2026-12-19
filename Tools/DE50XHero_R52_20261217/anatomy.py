from base import *
sys.path.insert(0,str(here.parent/'DE50XViewStudy_R4_20261216'))
import choreo as ch
from scipy.spatial.transform import Rotation
from scipy.sparse import diags,coo_matrix
def describe(h):
    for k,(z,t) in h.items():
        if k.endswith('_l'):print(k,z.round(2),end=' / ')
    print()
if __name__=='__main__':
    for s in [ch.neutral,ch.support,ch.grasp]:describe(s)
    print('samples',ch.W[LI[6000]],len(ch.P),ch.lid.shape, np.max(abs(np.sort(LI)-ch.lid)))
    print('bind position')
    for k in range(26):print(skin['names'][k],ch.P[weights[:,k]>.45].mean(0).round(2),before[0,weights[:,k]>.45].mean(0).round(2))
    print('old prop at 438');m=cam0[438];print(invert(m[0])@m[4]);print('rot',Rotation.from_matrix(m[0,:3,:3]).as_euler('xyz',degrees=True),m[0,:3,3]);print(mv(m[0,:3,:3],np.array([1,30,-14.5]))+m[0,:3,3])
