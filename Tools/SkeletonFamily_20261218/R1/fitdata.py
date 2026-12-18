"""Read posed UE LOD0 sections and put them in a stock-local review frame."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np,json,cv2,sys
from scipy.spatial import cKDTree
t=Path(__file__).resolve().parent
root=t.parents[2];w=root/'Work'/t.parent.name/t.name
prod=Path('F:/FPSGAMEData/ArtProduction')/t.parent.name/t.name
rev=Path('F:/FPSGAMEData/ArtReviews')/t.parent.name/t.name
poses=json.loads((w/'frames.json').read_text())
families=json.loads((t/'families.json').read_text())
def name(k):
 home,body=k.split('__')
 return 'red' if body=='iron_sturgeon_red_ridge' else home
def read(file):
 raw=file.open('rb')
 def readmat():
  v=np.fromfile(raw,'<f4',12).reshape(4,3).astype('d')
  a=np.eye(4);a[:3,:3]=v[1:];a[3,:3]=v[0]
  return a
 bone,mesh=readmat(),readmat()
 sections=[]
 while True:
  h=np.fromfile(raw,'<i4',2)
  if not len(h):break
  typ,c=h;assert typ in (0,1,2) and 0<c<20000000,(file,typ,c)
  frame=readmat() if typ else mesh
  pts=np.fromfile(raw,'<f4',c*3).reshape(-1,3)
  n=int(np.fromfile(raw,'<i4',1)[0]);assert 0<n<30000000,(file,n)
  fs=np.fromfile(raw,'<u4',n).reshape(-1,3)
  sections.append((typ,frame,pts,fs))
 return bone,mesh,sections
def matrices(k):
 a=poses[name(k)]
 return np.array(a['R']),np.array(a['C'])
def load(file):
 k=file.stem
 R,C=matrices(k)
 bone,mesh,sections=read(file)
 mount=next((m for typ,m,p,f in sections if typ==1),None)
 if mount is None:raise RuntimeError('No stock '+k)
 basis=np.linalg.inv(mount)
 def convert(p):return (p@basis[:3,:3]+basis[3,:3]-C)@R.T
 def collect(whitelist):
  vs=[];fs=[];idx=0
  for typ,m,p,f in sections:
   if typ not in whitelist:continue
   v=convert(p)
   valid=np.all(np.isfinite(v),axis=1)
   tri=v[f];vf=valid[f].all(1)
   vf&=(tri[:,:,0].max(1)>-21.)&(tri[:,:,0].min(1)<26.)&(tri[:,:,1].min(1)<8)&(tri[:,:,1].max(1)>-8)&(tri[:,:,2].min(1)<12)&(tri[:,:,2].max(1)>-22)
   if not vf.any():continue
   ix,fi=np.unique(f[vf].ravel(),return_inverse=True)
   vs.append(v[ix]);fs.append(idx+fi.reshape(-1,3));idx+=len(ix)
  return np.concatenate(vs),np.concatenate(fs)
 body=collect([0,2]);stock=collect([1])
 return body,stock,mount,bone
def local(k,pts):
 R,C=matrices(k);return (pts-C)@R.T
def triangles(a):
 return a[0][a[1]]
def ranges(p):
 return np.round(np.stack([p.min(0),p.max(0)]),3)
def render_pair(body,stock,view,xc,span,width=452,height=252,scale=1.0):
 # Diagnostic orthographic projection. Amber denotes the separate stock, blue denotes the host.
 d=width/span
 a=np.array([0,1,0] if view==0 else [0,0,1])
 b=np.array([0,0,1] if view==0 else [0,1,0])
 vv=[];ff=[];rgb=[]
 for j,(v,f) in enumerate((body,stock)):
  f=f[(np.abs(v[f,0].mean(1)-xc)<span*.72)&(np.abs((v@b)[f].mean(1))<height*.73/d)]
  tri=v[f]
  n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
  n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1.e-10)
  rgb.append(np.clip(np.array([(93,145,177),(220,146,72)][j])*(.76+.33*np.abs(n@a)+.19*np.abs(n@b))[:,None],0,255).astype(np.uint8))
  ff.append(f+sum(len(u) for u in vv));vv.append(v)
 v=np.concatenate(vv);f=np.concatenate(ff);rgb=np.concatenate(rgb)
 p=np.int32(np.round(np.column_stack([(v[:,0]-xc)*d+width/2.,height*.45-(v@b)*d])))
 pic=np.full((height,width,3),24,'u1')
 depth=(v@a)[f].mean(1)
 for ix in depth.argsort():
  cv2.fillConvexPoly(pic,p[f[ix]],rgb[ix].tolist())
 return Image.fromarray(pic)
def cells(stage):
 for path in sorted((w/stage).glob('*.bin')):
  yield path.stem,load(path)
if __name__=='__main__':
 stage=sys.argv[1] if len(sys.argv)>1 else 'Baseline'
 files=sorted((w/stage).glob('*.bin'))
 pages={}
 for i,path in enumerate(files):
  k=path.stem
  try:
   body,stock,mount,bone=load(path)
  except Exception as exc:
   print('ERR',k,str(exc));continue
  q=body[0]
  rear=q[(abs(q[:,1])<2.1)&(q[:,2]>-2.1)&(q[:,2]<2.1)]
  if not len(rear):rear=q
  print(k, 'front',np.round(stock[0][:,0].min(),3),'host',np.round(rear[:,0].max(),3),'stock',len(stock[1]),'scale',np.linalg.norm(mount[:3,:3],axis=1).round(3),flush=True)
  page=pages.setdefault(i//8,Image.new('RGB',(1792,1256),(39,40,43)))
  x,y=(i%2)*896,(i%8//2)*314
  ImageDraw.Draw(page).text((x+9,y+7),k,fill='white',font=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',20))
  xc=stock[0][:,0].min()
  for h in range(2):
   page.paste(render_pair(body,stock,h,xc,12.,442,266),(x+4+h*446,y+37))
 for i,im in pages.items():im.save(w/(stage+str(i)+'.png'))
