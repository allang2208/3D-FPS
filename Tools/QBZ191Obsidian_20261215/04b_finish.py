"""Analytic 4096² PBR authoring. No camera projection from the reference images.
World-directional procedural finishes, engraved vector lettering and ray AO."""
import sys,time,os,json,pickle,math
from pathlib import Path
import numpy as np, cv2
from PIL import Image,ImageDraw,ImageFont
from concurrent.futures import ThreadPoolExecutor
tool=Path(__file__).resolve().parent;wk=tool.parents[1]/'Work'/tool.name
pk,ch,labels,pal,groups=pickle.load(open(wk/'uv.pkl','rb'))
names=list(pal)
dst=wk/'PBR';dst.mkdir(exist_ok=True)
cv2.setNumThreads(4)
rng=np.random.default_rng(19161215)
def noise(y,x):
 a=rng.standard_normal((y,x),dtype='f')
 return cv2.resize(a,(2048,2048),interpolation=cv2.INTER_CUBIC)
# Real lamina-shaped chips and aligned fibre hairlines, layered at three scales.
flakes=np.full((2048,2048),.04,'f')
for layer in range(3):
 factor=[1.8,1.,.56][layer]
 n=[4400,6200,6300][layer]
 chips=rng.uniform([0,0,15,3,-math.pi,-.75],[2048,2048,58,17,math.pi,.93],(n,6))
 for x,y,ll,ww,a,b in chips:
  u=np.array([math.cos(a),math.sin(a)])*ll*factor
  v=np.array([-math.sin(a),math.cos(a)])*ww*factor
  center=np.array([x,y])
  pts=np.array([[-.56,-.35],[-.32,-.44],[.27,-.46],[.45,-.22],[.53,.36],[.03,.44],[-.39,.41]])+rng.normal(0,.064,(7,2))
  shape=np.int32(center+pts@np.array([u,v]))
  cv2.fillConvexPoly(flakes,shape,float(b))
  for j in [-.2,.0,.18]:
   start=center+v*j-u*.37;end=center+v*j+u*.38
   cv2.line(flakes,np.int32(start),np.int32(end),float(b+rng.uniform(-.16,.16)),1)
flakes=cv2.GaussianBlur(flakes,(3,3),.53)*.96+noise(127,127)*.126+noise(650,650)*.077
micro=noise(1740,1618);mid=noise(320,320);broad=noise(45,45)
linear=noise(1510,62)*.68+noise(1789,193)*.32
grit=noise(980,980)*.63+noise(620,620)*.36
scuff=np.zeros((2048,2048),'f')
for i in range(2200):
 x,y=rng.integers(0,2048,2);dx=int(rng.integers(3,67));dy=int(dx*rng.uniform(-.7,.7))
 cv2.line(scuff,(x,y),(x+dx,y+dy),float(rng.uniform(.035,.38)))
scuff=cv2.GaussianBlur(scuff,(3,3),.47)
colors=np.array([[0,0,0]]+[list(pal[k][0]) for k in names],dtype='f')
rough=np.array([.5]+[pal[k][1] for k in names],dtype='f')
metal=np.array([0.]+[pal[k][2] for k in names],dtype='f')
def stencils():
 data=[]
 for part,text,x,y,wide,sign,high,dep in labels:
  font=ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf',100)
  x0,y0,x1,y1=font.getbbox(text)
  im=Image.new('L',(x1-x0+16,y1-y0+14),0)
  ImageDraw.Draw(im).text((8-x0,7-y0),text,255,font)
  data.append((x,y,wide,high,sign,dep,np.float32(im)/255.))
 return data
masks=stencils()
def to8(img):
 return np.rint(np.clip(img*255.,0,255)).astype(np.uint8)
def write(name,im):
 if im.ndim==3:im=cv2.cvtColor(im,cv2.COLOR_RGB2BGR)
 if not cv2.imwrite(str(name),im,[cv2.IMWRITE_PNG_COMPRESSION,3]):raise RuntimeError(name)
def bake(i):
 started=time.time()
 pixels=np.load(wk/f'bake{i}.npy',mmap_mode='r')
 pid=pixels[:,:,6].astype('u1');holes=np.uint8(pid==0)
 aweights=cv2.GaussianBlur(np.float32(1-holes),(7,7),1.34)
 ao=cv2.GaussianBlur(pixels[:,:,7],(7,7),1.34)/np.maximum(.001,aweights)
 ao=np.clip(.135+.865*ao,0,1)
 height=np.zeros(pid.shape,'f')
 bc=np.empty((4096,4096,3),'u1');orm=np.empty_like(bc)
 opacity=np.ones(pid.shape,'f') if i==2 else None
 def sel(*lst):return np.isin(index,[names.index(k)+1 for k in lst])
 for j in range(0,4096,256):
  ss=slice(j,j+256)
  p=pixels[ss]
  x,y,z=p[:,:,0],p[:,:,1],p[:,:,2]
  dn=p[:,:,5];index=pid[ss]
  e=np.clip(p[:,:,8],0.,1.)
  u=(x+z*.53)*6.81;v=(y+z*.84)*6.81
  def sample(a):return cv2.remap(a,u,v,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
  small=sample(micro); fibers=sample(linear)
  dots=sample(grit)
  scatter=sample(mid);weather=sample(broad)
  chip=sample(flakes);scratches=sample(scuff)
  forged=sel('carbon'); cold=sel('flute','tube','edge','ti','satin','frame','blued','upper')
  textured=sel('handle','rubber','mesh')
  resin=sel('transparent','rim','rib')
  dark=sel('jet','cut','void')
  brass=sel('gilt','trough','copper')
  abras=np.clip(e*(.81+.18*scatter+.08*small)+scratches*.24,0.,1.)*ao[ss]
  key=colors[index].copy()
  f=1.+.017*small+.012*scatter+.016*weather+.012*fibers
  f+=cold*.009*fibers+textured*(.115*dots+.032*weather)+brass*(.039*fibers+.027*scatter)
  f+=forged*(chip*.626+.021*small+.049*weather)
  key*=f[:,:,None]
  key[forged]*=np.array([.80,.80,.796],dtype='f')
  key[brass]*=np.array([.91,.945,1.19],dtype='f')
  key[sel('upper','satin','plane','ti')]*=.90
  key[sel('lower','frame','handle')]*=.88
  key[sel('rim','rib')]*=.90
  key[sel('orange')]*=np.array([.93,.77,.68],dtype='f')
  # Preserve the matte perimeter around the luminous orange enamel.
  polished=np.where(forged,.17,np.where(textured,.06,np.where(resin,.105,.295)))
  key+=((186.-key)*((polished*abras)[:,:,None])).astype('f')
  key*=np.float32(.85+.15*ao[ss])[:,:,None]
  rf=rough[index]+.013*small+.012*weather+.010*fibers+.010*scatter
  rf+=textured*(.063*dots)+forged*(-.087*chip)+resin*.026*dots+cold*.012*fibers
  rf+=.065*(1-ao[ss])-.091*abras-.068*scratches
  me=metal[index]+forged*.085*chip
  h=.51+.018*small+.014*scatter+.016*fibers-.035*abras-.079*scratches+.016*weather
  h+=textured*(.142*dots+.022*small)+forged*(.041*chip+.028*small)
  if i==0:
   for cx,cy,W,H,sign,depth,tex in masks:
    zone=(abs(x-cx)<W*.52)&(abs(y-cy)<H*.55)&(abs(sign*z-depth)<.89)&(dn*sign>.8)
    if not zone.any():continue
    sx=np.int32(((x[zone]-cx)*sign/W+.5)*(tex.shape[1]-1)).clip(0,tex.shape[1]-1)
    sy=np.int32(((y[zone]-cy)/H+.5)*(tex.shape[0]-1)).clip(0,tex.shape[0]-1)
    ink=tex[sy,sx]
    key[zone]=key[zone]*(1-ink[:,None]*.84)+np.array([194,192,183])*ink[:,None]*.84
    rf[zone]+=.12*ink;me[zone]-=.50*ink;h[zone]-=.19*ink
  if i==2:
   opa=opacity[ss];window=sel('transparent')
   opa[window]=np.clip(.292+.08*abras[window]+.015*dots[window]+.021*weather[window],.18,.47)
  height[ss]=np.clip(h,0,1)
  bc[ss]=np.clip(key,0,255).astype('u1')
  orm[ss,:,0]=to8(ao[ss]);orm[ss,:,1]=to8(np.clip(rf,.148,.95));orm[ss,:,2]=to8(me)
 # Multi-source nearest-texel dilation. No black borders at UV island seams.
 dist,lab=cv2.distanceTransformWithLabels(holes,cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
 keep=(holes!=0)&(dist<=12);ind=np.flatnonzero(holes.ravel()==0)
 idx=ind[lab[keep]-1]
 def dilate(a):
  a[keep]=a.reshape((-1,)+a.shape[2:])[idx]
  return a
 height=dilate(height)
 height[dist>12]=.5
 bc=dilate(bc);orm=dilate(orm)
 bc[dist>12]=[30,31,32];orm[dist>12]=[255,145,0]
 dx=cv2.Sobel(height,cv2.CV_32F,1,0,ksize=3,scale=-.296)
 dy=cv2.Sobel(height,cv2.CV_32F,0,1,ksize=3,scale=.296)
 dz=1./np.sqrt(1.+dx*dx+dy*dy)
 ngl=to8(np.stack([dx*dz,dy*dz,dz],axis=2)*.5+.5)
 prefix='T_OBS_'+chr(65+i)+'_'
 imgs={'BaseColor':bc,'NormalGL':ngl,'ORM':orm,'AO':orm[:,:,0],'Roughness':orm[:,:,1],'Metallic':orm[:,:,2],'Height':np.uint16(height*65535)}
 if opacity is not None:imgs['Opacity']=to8(dilate(opacity))
 ndx=ngl.copy();ndx[:,:,1]=255-ndx[:,:,1];imgs['NormalDX']=ndx
 with ThreadPoolExecutor(4) as pool:
  tasks=[pool.submit(write,dst/(prefix+k+'.png'),v) for k,v in imgs.items()]
  for task in tasks:task.result()
 print('FINISH',prefix,round(time.time()-started,1),len(imgs),'4K maps',flush=True)
for i in [int(x) for x in sys.argv[1:]] or range(4):bake(i)
