from solve12 import *
from scipy.ndimage import maximum_filter1d
import solve12
rot=np.load(root12/'delta.npy')
indices=np.arange(len(rot))
pressure=smooth(170,184,indices)*smooth(225,218,indices)
extra=np.maximum(rot+.00255,gaussian_filter1d(rot*pressure,1.1)+.00266)
extra*=smooth(163,175,indices)*smooth(236,223,indices)
def controlled(i):
    cp,Q=tune_pose(i,a[i])
    add=Rotation.from_rotvec(unit(np.array([1.,0.,.29]))*extra[i]).as_matrix()
    return cp[0]+(cp-cp[0])@add.T,add@Q
solve12.rigid=controlled
if __name__=='__main__':run(sys.argv[1])
