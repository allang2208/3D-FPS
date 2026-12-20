"""T7 texture authoring, aligned to T5 bronze. GLTF source units. Never resize supplied UVs."""
from source_mesh import *
import ast
from pathlib import Path
root=Path(sys.argv[1])
tree=ast.parse((Path(__file__).parents[1]/'acquire_and_calibrate_v3_assets.py').read_text(encoding='utf8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('rgb_to_hsv','hsv_to_rgb')],type_ignores=[]),'garden','exec'))
# GLTF +Z is beak, -X anatomical right. Blender cm forward X, left Y.
pts=v[:,[2,0,1]].copy()
pts[:,0]-=.026
pts[:,2]+=.389827
pts*=530.
np.savez(root/'surface.npz',co=pts,uv=uv,tri=tri,norm=norm[:,[2,0,1]])
al,orm,n=img(5),img(6),img(4)
def save(s,data):
 cv2.imwrite(str(root/('T_BW_'+s+'.png')),data[:,:,::-1],[cv2.IMWRITE_PNG_COMPRESSION,3])
n[:,:,1]=255-n[:,:,1]
save('N',n)
# Mask the two separately painted and displaced glints in the source atlas.
cent=v[tri].mean(1)
eye=((abs(cent[:,0])-.037)/.021)**2+((cent[:,1]-.148)/.020)**2+((cent[:,2]-.215)/.026)**2
mask=np.zeros(al.shape[:2],np.uint8)
for tr in tri[eye<1.28]:
 cv2.fillConvexPoly(mask,np.rint(uv[tr]*4096).astype('i'),255)
mask=cv2.GaussianBlur(cv2.dilate(mask,np.ones((6,6),np.uint8)),(15,15),3.)
co=(uv[:,::-1]*4096).astype(int).clip(0,4095)
lum=al[tuple(co.T)]@np.array([.299,.587,.114])/255.
for start in range(0,4096,128):
 sl=slice(start,start+128)
 c=al[sl].astype('f')/255
 t=orm[sl].astype('f')
 g=c@np.array([.299,.587,.114],'f')
 # Retain the rubbed gold ridges. Cool oxidized metal away from the ridges.
 a=np.clip((c*(.345/lum.mean())-.345)*1.12+.345,.015,.875)
 h,s,vv=rgb_to_hsv(a);a=hsv_to_rgb(h,np.minimum(.48,s*.79),vv)
 hi=np.clip((g-.30)*3.0,0,1)[:,:,None]
 a*=np.array([.83,.95,1.08])*(1-hi)+np.array([1,.987,.96])*hi
 m=mask[sl,:,None]/255.
 a=a*(1-m)+m*(.105+.22*g[:,:,None])*[.94,.90,.84]
 al[sl]=np.clip(a*255,4,224)
 t[:,:,0]=np.clip(195+g*155,185,255)
 t[:,:,1]=np.clip(t[:,:,1]*.8+29-15*hi[:,:,0],85,166)
 t[:,:,2]=np.clip(85+a[:,:,0]*210+(a[:,:,0]-a[:,:,1])*180,94,224)
 orm[sl]=t
save('D',al);save('ORM',orm)
print('source luminance',lum.mean(),'project bronze target .345')
