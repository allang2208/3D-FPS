from core import *
import trimesh
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from restore import field
n=NAMES[0];pg,fg=raw(work/n/'grip.bin')
mesh=trimesh.Trimesh(pg,fg,process=False)
if not (w/'field.npz').exists():
    d,lo,step=field(pg,fg,.46)
    np.savez(w/'field.npz',d=d,lo=lo,step=step)
from scipy.ndimage import map_coordinates
ff=np.load(w/'field.npz')
def measure(p):
    return map_coordinates(ff['d'],((p-ff['lo'])/ff['step']).T,order=1,mode='nearest',output=np.float64)
hand=Hand();P=hand.skin(hand.T);R=measure(P)
for i,name in enumerate(names):
    idx=hand.group==i
    if not idx.any():continue
    print(name,round(R[idx].min(),1),(R[idx]<0).sum(),P[idx][R[idx].argmin()].round(1))
for z in range(-15,-101,-5):
    line=trimesh.intersections.mesh_plane(mesh,[0,0,1.],[0,0,z]).reshape(-1,3)
    v=line[(line[:,1]>132)]
    y=v[:,1];border=153-z*.49+10
    c=v[y<border];b=v[y>=border]
    if len(c) and len(b):print(z,c[:,1].min().round(1),c[:,1].max().round(1),b[:,1].min().round(1), ' /X',c[:,0].min().round(1),c[:,0].max().round(1))
