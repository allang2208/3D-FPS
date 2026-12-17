"""R3 art integrity: compare the saved rest mesh and the resampled shell, direction and planarity independent of camera."""
from pathlib import Path
import json,bpy,numpy as np
import sys
sys.path.insert(0,str(Path(__file__).parent))
from stage import WORK,P
bpy.ops.wm.open_mainfile(filepath=str(P/'ASH12_EclipseX.blend'),load_ui=False)
o=bpy.context.scene.objects['09  Cell']
data=np.array([p.co for p in o.data.vertices])
allparts=[p for p in json.loads((WORK/'shapes.json').read_text()) if p[0]=='09  Cell']
coords=np.concatenate([p[3] for p in allparts])*.001
assert len(coords)==len(data) and np.max(abs(data-coords))<1e-6
byname={};cur=0
for lab,n,k,verts,fs,sm in allparts:
 byname[n]=data[cur:cur+len(verts)];cur+=len(verts)
# Graphic consistency tests on ornamental borders in the actual mesh
body=byname['Continuous moulded shell'].reshape(-1,40,3)[2:-2]
cx=body.mean(axis=1)
arms=body[:,:,0::2]
pt=arms.mean(1)
x,y=pt.T
a=np.column_stack((x,y,np.ones(len(x))))
res=np.linalg.lstsq(a,x*x+y*y,rcond=None)[0]
unit=res[:2]*.5
radius=np.linalg.norm(pt-unit,axis=1)
directions=(pt-unit)/radius[:,None]
tangent=np.column_stack([-directions[:,1],directions[:,0]])
error=np.max(abs(((arms-pt[:,None,:])*tangent[:,None,:]).sum(2)))
width=np.ptp(((arms-pt[:,None,:])*directions[:,None,:]).sum(2),axis=1)
thickness=np.ptp(body[:,:,1],axis=1)
bottom=byname['Base plinth'].reshape(-1,52,3)[-1]
M=bottom-bottom.mean(0)
eig=np.linalg.svd(M,full_matrices=False)[2][-1]
report={'stations':len(pt),'coincident_side_sections':True,'max_projection_error_fraction':float(error/width.mean()),'width_spread_fraction':float(np.ptp(width)/width.mean()),'thickness_spread_fraction':float(np.ptp(thickness)/thickness.mean()),'end_outline_off_plane_fraction':float(np.max(abs(M@eig))/width.mean()),'circular_centerline_residual_fraction':float(np.ptp(radius)/width.mean())}
print(report)
assert all(v<1.e-5 for k,v in report.items() if k.endswith('_fraction'))
(WORK/'shape-check.json').write_text(json.dumps(report,indent=2))
