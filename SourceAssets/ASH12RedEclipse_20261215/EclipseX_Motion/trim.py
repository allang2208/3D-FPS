"""Locate the existing swatches in R3 UV space. The slider uses the gun's actual trim and light materials."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'EclipseX_R3'))
from surface import map_tri,W,cv2,np,N
out=D.parents[2]/'Work/ASH12EclipseX_Motion_20261215'
atlas={}
pal=list(json.loads((W/'palette.json').read_text()))
for k in ['A_Armor','C_Trim','D_Frame']:
 f=np.load(W/(k+'.npz'));uv=np.load(W/(k+'_UV.npz'))
 ts=[];pos=[];ids=[]
 for i in range(len(f['names'])):
  a=str(i);ti=f[a+'tri'];ts.append(uv[a][ti]*[N,-N]+[0,N]);pos.append(f[a+'xyz'][ti]);ids.append(f[a+'mid'])
 m,p,face=map_tri(np.concatenate(ts),np.concatenate(pos),np.concatenate(ids))
 for ii in np.unique(m):
  if not ii:continue
  mat=pal[int(ii)-1]
  dist=cv2.distanceTransform((m==ii).astype('uint8'),cv2.DIST_C,3)
  _,r,_,xy=cv2.minMaxLoc(dist)
  if mat not in atlas or atlas[mat][0]<r:atlas[mat]=[int(r),k,*xy]
 print(k,flush=True)
(out/'swatches.json').write_text(json.dumps(atlas))
print(atlas)
