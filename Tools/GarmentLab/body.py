"""Read native A-pose, preserve source, derive centimetre landmarks, fitting avatar and temporary motion groups."""
from pathlib import Path
import numpy as np,trimesh,sys,json,hashlib
out=Path(sys.argv[1]);src=out/'Input/Body.glb'
s=trimesh.load(str(src),force='mesh',process=False)
v=np.asarray(s.vertices).copy(); f=np.asarray(s.faces)
v[:,1]-=v[:,1].min()
h=float(v[:,1].max());scale=h/1.90075
# The R2 body faces glTF +Z, Blender -Y. All pattern coordinates are centimetres.
with (out/'Pattern/Avatar.obj').open('w') as fp:
    fp.write('# Y-up metres, temporary collision avatar\n')
    np.savetxt(fp,v,fmt='v %.8f %.8f %.8f')
    # Reject zero-area slivers only on the disposable collision avatar.
    viable=s.nondegenerate_faces(height=0.00004)
    np.savetxt(fp,f[viable]+1,fmt='f %d %d %d')
p=v[:,[0,2,1]];p[:,1]*=-1
np.savez(out/'Author/body.npz',v=p,f=f)
def measure(z,cut=1.,arm=False):
    q=p[(np.abs(p[:,2]/scale-z)<.012)&((p[:,0]/scale>cut) if arm else (np.abs(p[:,0]/scale)<cut))]
    if len(q)<5:raise ValueError('No section at '+str(z))
    mn,mx=q.min(0),q.max(0)
    return [round(float(a)*100,3) for a in [*mn[:2],*mx[:2]]]
sections={str(z):measure(z,cut) for z,cut in [(.84,.25),(1,.25),(1.10,.23),(1.2,.19),(1.28,.17),(1.35,.153),(1.43,.157),(1.52,.148),(1.57,.21),(1.62,.115),(1.65,.10),(1.71,.155),(1.76,.15),(1.82,.15)]}
arms={str(z):measure(z,cut,True) for z,cut in [(.92,.29),(.99,.29),(1.07,.26),(1.16,.21),(1.24,.18),(1.31,.16),(1.36,.158),(1.45,.157),(1.50,.153)]}
def pelvis(z):
    a,b,c,d=sections[str(z)]
    return np.pi*((c-a+d-b)/2)
record=dict(source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),height_cm=h*100,scale=scale,half_width_cm=p[:,0].max()*100,
            waist_cm=float(pelvis(1.2)),hip_cm=float(pelvis(1)),sections_cm=sections,arm_cm=arms,
            frame='unrigged R2 A-pose, +X anatomical left, -Y anterior, Z up, soles at zero. Measurements specific to this character.')
(out/'Author/fit.json').write_text(json.dumps(record,indent=2),'utf8')
print('Source measurements',record['height_cm'],record['waist_cm'],record['hip_cm'])
