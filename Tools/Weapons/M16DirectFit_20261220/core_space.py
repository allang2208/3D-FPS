from shape import *
from station import rings
import trimesh
p,f=body(2)
v,_=lower(p,f)
c=np.array([-.04,172.,93.5])
radius=max(np.linalg.norm(q-c,axis=1).max() for q,b in rings())
sel=np.abs(v[:,2]-p[:,2])>.0001
_,d,_=trimesh.proximity.closest_point(trimesh.Trimesh(v,f[sel[f].any(1)],process=False),c[None])
report={'radius':float(radius),'frame_allowance':float(d[0]-radius)}
for k in range(3):
    end=max(np.load(tmp/f'{k}_{tag}_model.npz')['v'][:,1].max() for tag in grips)
    report[f'forward_space_{k}']={tag:float(np.load(tmp/f'{k}_{tag}_model.npz')['v'][:,1].min()-end) for tag in tags}
print(report)
if d[0]-radius<2.:raise RuntimeError('Keepout')
np.savez(tmp/'astral.npz',v=v,f=f)
save(src/'mount_limits.json',report)
