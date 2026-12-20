import sys,glob,json
from pathlib import Path
import numpy as np, trimesh,cv2,soundfile as sf
from PIL import Image
root=Path(sys.argv[1])
m=next(iter(trimesh.load(next(root.glob('*.glb')),process=False).geometry.values()))
mat=m.visual.material
# Use garden calibration functions only, without executing acquisition.
code=(Path(__file__).parents[1]/'acquire_and_calibrate_v3_assets.py').read_text(encoding='utf8')
exec(code[code.index('def rgb_to_hsv'):code.index('return np.clip(c, 0.008, 0.86)')+len('return np.clip(c, 0.008, 0.86)')])
mr=np.array(mat.metallicRoughnessTexture)
normal=np.array(mat.normalTexture)
normal[:,:,1]=255-normal[:,:,1]
Image.fromarray(normal).save(root/'T_TB_N.png')
rgb=np.array(mat.baseColorTexture).astype('f')/255
# mesh masks from UV islands
mask=np.zeros(rgb.shape[:2],np.uint8)
uv=(m.visual.uv*[4096,-4096]+[0,4096]).astype('i')
for tri,(x,y,z) in zip(m.faces,m.triangles_center):
 if abs(x)<.35 and y<.368:cv2.fillConvexPoly(mask,uv[tri],255)
mask=cv2.dilate(mask,np.ones((5,5),np.uint8))>0
mr[:,:,0]=255
mr[:,:,1]=np.clip(mr[:,:,1],95,235)
mr[:,:,2][mask]=np.maximum(mr[:,:,2][mask],175)
Image.fromarray(mr).save(root/'T_TB_ORM.png')
for k,(lum,sat,tint,con) in enumerate([(.205,.68,(.92,.98,1.02),1.2),(.325,.88,(1,.98,.94),1.12)]):
 sel=mask==k
 a=rgb[sel].reshape(-1,1,3)
 rgb[sel]=calibrate_color(a,lum,sat,tint,con).reshape(-1,3)
Image.fromarray((rgb*255).astype('uint8')).save(root/'T_TB_D.png')
# Struck bronze modal synthesis, slightly split modes for slow beating
t=np.arange(48000*9)/48000
out=np.zeros_like(t)
rng=np.random.default_rng(417)
for f,g,d in [(73,.44,3.8),(146.8,1,2.7),(175,.57,2.2),(219,.36,2),(294,.7,1.8),(397,.3,1.4),(557,.26,1.1),(784,.2,.83),(1030,.16,.48),(1539,.12,.34),(2870,.08,.14)]:
 for delta in [0,.0037]:
  out+=g*np.sin(2*np.pi*f*(1+delta)*t+rng.uniform(0,6.28))*np.exp(-t/d)
out+=rng.normal(size=t.size)*.37*np.exp(-t/.009)
out*= (1-np.exp(-t/.001))*np.clip((9-t)/1.25,0,1)**2
for delay,vol in [(.059,.14),(.103,.085),(.167,.057)]:
 n=int(delay*48000);out[n:]+=out[:-n]*vol
sf.write(root/'SW_ThornBell.wav',out*.82/max(abs(out)),48000,subtype='PCM_24')
(root/'provenance.json').write_text(json.dumps(dict(source=next(root.glob('*.glb')).name,audio='Original procedural modal synthesis, no samples or model',seed=417)))
