"""Generate the 4K clean-finish surface set for Blender and the game's WS1 instances."""
from pathlib import Path
import numpy as np, cv2, pickle, json
from PIL import Image, ImageFont, ImageDraw
from concurrent.futures import ThreadPoolExecutor
t=Path(__file__).resolve().parent;wk=t.parents[2]/'Work'/t.parent.name/t.name
pack,ch,labels,pal,parts=pickle.load((wk/'uv.pkl').open('rb'))
data=np.load(wk/'bake0.npy',mmap_mode='r');dst=wk/'PBR';dst.mkdir(exist_ok=True)
N=4096
cv2.setNumThreads(3)
rng=np.random.default_rng(1911226)
def noise(h,w):
 a=rng.standard_normal((h,w),dtype='f')
 return cv2.resize(a,(2048,2048),interpolation=cv2.INTER_CUBIC)
def quant(a):return np.rint(np.clip(a,0.,1.)*255.).astype('u1')
fine=noise(1617,1845);mould=noise(860,804);grain=noise(1928,62);middle=noise(370,330)
colors=np.float32([[0,0,0]]+[list(v[0]) for v in pal.values()])
rough=np.float32([.48]+[v[1] for v in pal.values()])
metal=np.float32([0]+[float(v[3]=='metal') for v in pal.values()])
bc=np.zeros((N,N,3),'u1');orm=np.zeros_like(bc)
mask=np.zeros((N,N,4),'u1');height=np.ones((N,N),'f')*.5
holes=np.uint8(data[:,:,6]==0)
ao=cv2.GaussianBlur(data[:,:,7],(5,5),1.)/np.maximum(.001,cv2.GaussianBlur(np.float32(1-holes),(5,5),1.))
ao=.16+.84*np.clip(ao,0.,1.)
def letters(txt):
 font=ImageFont.truetype('C:/Windows/Fonts/consolab.ttf',112)
 x,y,a,b=font.getbbox(txt)
 sheet=Image.new('L',(a-x+14,b-y+14))
 ImageDraw.Draw(sheet).text((7-x,7-y),txt,font=font,fill=255)
 return np.float32(sheet)/255.
codes=[(193.3,28.78,17.68,3.66,12.92,letters('Q  191'),.88),(193.62,32.03,16.59,1.64,12.92,letters('FRAME  /  02'),.58),(51.1,23.81,23.3,1.84,9.8,letters('191    /    S 02'),.55)]
for i in range(0,N,192):
 sl=slice(i,min(N,i+192))
 a=data[sl]
 x,y,z,nx,ny,nz,ind,_,edge=[a[:,:,l] for l in range(9)]
 k=ind.astype('i')
 def which(*args):return np.isin(k,[list(pal).index(v)+1 for v in args])
 rubber=which('rubber','mesh')
 plastic=which('polymer','handle')
 steel=which('tube','satin','edge','flute')
 cylinder=(x>18)&(x<153)&(abs(z)<13.3)&(y>16.9)&(y<52.4)&steel
 u=(x+z*.53)*12.7;v=(y+z*.8)*12.7
 v=np.where(cylinder, np.arctan2(y-np.where(y>39.90,46.,28.5),abs(z)+.0001)*121.,v).astype('f')
 def n(r):return cv2.remap(r,u,v,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
 tiny=n(fine);brush=n(grain);peb=n(mould);coarse=n(middle)
 cavity=(1-ao[sl])**1.47
 lip=np.clip(edge*(1.-cavity),0,1)
 contact=np.clip(.1+rubber*.67+plastic*.38+steel*.08+.08*coarse,0.,1.)
 # Fine compression diamonds on rubber contact surfaces, diminishing at the rim.
 q=np.where(x>233,z,x)
 r=np.where(x>233,y,z)
 lattice=np.abs(np.sin((q+r*.77)*3.57)*np.sin((q-r*.77)*3.57))**.4
 micro_tread=(lattice-.52)*rubber
 val=colors[k]*(1.+.015*tiny+.012*peb+.015*brush*steel+.021*coarse*rubber+.083*micro_tread)[:,:,None]
 val*=1.-.12*cavity[:,:,None]
 val+=lip[:,:,None]*np.where(rubber,2.,10.)[:,:,None]
 rf=rough[k]+.015*tiny+.021*peb+.022*brush*steel+.048*steel+.082*micro_tread+.048*cavity-.036*lip
 h=.50+.011*tiny+.014*peb+.011*steel*brush+.092*micro_tread+rubber*(.028*peb+.018*tiny)+plastic*.028*peb
 for cx,cy,W,H,D,im,strength in codes:
  zone=(abs(x-cx)<W*.5)&(abs(y-cy)<H*.5)&(abs(abs(z)-D)<(1.13 if cx<80 else .19))&(abs(nz)>.74)
  if not zone.any():continue
  fu=(x[zone]-cx)*np.sign(z[zone])/W+.5
  fv=(y[zone]-cy)/H+.5
  ink=im[np.minimum((fv*im.shape[0]).astype(int),im.shape[0]-1),np.minimum((fu*im.shape[1]).astype(int),im.shape[1]-1)]*strength
  val[zone]+=ink[:,None]*(np.array([153,154,144])-val[zone])
  h[zone]-=.15*ink;rf[zone]+=.09*ink
 bc[sl]=np.uint8(np.clip(val,0.,255.))
 orm[sl]=quant(np.stack([ao[sl],rf,metal[k]],axis=2))
 mask[sl]=quant(np.stack([lip,cavity,ao[sl],contact],axis=2))
 height[sl]=np.clip(h,.08,.92)
dist,labs=cv2.distanceTransformWithLabels(holes,cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
keep=(holes!=0)&(dist<=16);idx=np.flatnonzero(holes.ravel()==0)[labs[keep]-1]
for a in (bc,orm,mask,height):a[keep]=a.reshape((-1,)+a.shape[2:])[idx]
height[dist>16]=.5;orm[dist>16]=[255,120,0];mask[dist>16]=[0,0,255,0]
dx=cv2.Sobel(height,cv2.CV_32F,1,0,ksize=3,scale=-.304)
dy=cv2.Sobel(height,cv2.CV_32F,0,1,ksize=3,scale=.304)
dz=1./np.sqrt(1.+dx*dx+dy*dy)
gl=quant(np.stack([dx*dz,dy*dz,dz],axis=2)*.5+.5);direct=gl.copy();direct[:,:,1]=255-gl[:,:,1]
maps=dict(BaseColor=bc,NormalGL=gl,NormalDX=direct,ORM=orm,AO=orm[:,:,0],Roughness=orm[:,:,1],Metallic=orm[:,:,2],Height=np.uint16(height*65535.),SurfaceMask=mask)
def save(pair):
 name,im=pair
 if im.ndim==3:im=cv2.cvtColor(im,cv2.COLOR_RGBA2BGRA if im.shape[2]==4 else cv2.COLOR_RGB2BGR)
 if not cv2.imwrite(str(dst/('T_191Sk_'+name+'.png')),im,[cv2.IMWRITE_PNG_COMPRESSION,3]):raise RuntimeError(name)
with ThreadPoolExecutor(4) as pool:list(pool.map(save,maps.items()))
print('Saved',list(maps),'4096')
