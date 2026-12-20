"""T2 Meshy gothic kit. Preserve the user's original atlas and calibrate to limestone in the planted hedge courts."""
from pathlib import Path
import os,sys,ast,json
import numpy as np,cv2,trimesh
from PIL import Image
root=Path(sys.argv[1])
src=next(root.glob('*.glb'))
m=next(iter(trimesh.load(src,process=False).geometry.values()))
mat=m.visual.material
tree=ast.parse((Path(__file__).parents[1]/'acquire_and_calibrate_v3_assets.py').read_text(encoding='utf8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('rgb_to_hsv','hsv_to_rgb')],type_ignores=[]),'garden','exec'))
def save(name,a):
    Image.fromarray(np.uint8(np.clip(a,0,255))).save(root/('T_BC1_Limestone_'+name+'.png'))
n=np.asarray(mat.normalTexture)[:,:,:3].copy()
n[:,:,1]=255-n[:,:,1]
save('N',n)
rough=np.asarray(mat.metallicRoughnessTexture)[:,:,1]
rgb=np.asarray(mat.baseColorTexture)[:,:,:3].copy()
uv=np.int32(np.clip(m.visual.uv*[4096,-4096]+[0,4096],0,4095))
# Estimate colour from covered texels, not Meshy's seam padding.
valid=np.zeros(rgb.shape[:2],np.uint8)
for tri in uv[m.faces]:cv2.fillConvexPoly(valid,tri,255)
luma=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
gain=.338/max(.03,cv2.mean(luma,mask=valid)[0]/255)
grain=cv2.GaussianBlur(luma.astype('f'),(0,0),2.35)
cavity=np.clip((grain-luma)*.031,0,1)
packed=np.empty_like(rgb)
packed[:,:,0]=np.uint8(np.clip(249-61*cavity,151,255))
packed[:,:,1]=np.uint8(np.clip(52+rough*.77+19*cavity,121,226))
# B = moisture/lichen receptivity (not metallic).
for y in range(0,len(rgb),128):
    rows=slice(y,y+128)
    a=rgb[rows].astype('f')/255.
    moss=np.clip((a[:,:,1]-a[:,:,2]-.055)*4.4,0.,1.)*np.clip((a[:,:,1]-a[:,:,0]+.092)*9.,0.,1.)
    c=np.clip((a*gain-.338)*1.20+.338,.015,.88)
    h,s,v=rgb_to_hsv(c)
    col=hsv_to_rgb(h,np.clip(s*(.68+.12*moss),0,.53),v)*[.938,.98,1.015]
    col*=1.-moss[...,None]*[.17,.025,.10]
    rgb[rows]=np.uint8(np.clip(255*col,3,210))
    packed[rows,:,2]=np.uint8(np.clip(21+135*moss+95*cavity[rows],0,255))
save('D',rgb)
save('ARM',packed)
(root/'source.json').write_text(json.dumps(dict(source=src.name,atlas=4096,grade='HedgeMaze limestone',luma=.338,saturation=.68,contrast=1.20,normal='DirectX',packed=['occlusion','roughness','damp recess mask']),indent=2))
