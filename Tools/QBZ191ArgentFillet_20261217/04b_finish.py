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
  font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',100)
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
 finish=np.zeros_like(bc);emit=np.zeros_like(bc)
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
  cold=sel('silver','pewter','polished','shade','bright','upper','ti','edge','jet','tube','frame','satin','matte','shell','blued','plane')
  weave=sel('twill','pearlCF','darkCF','carbon')
  grip=sel('handle','rubber','rubberC','rubber2')
  led=sel('goldlit','heat','fire','line')
  abras=np.clip(e*(.87+.128*scatter+.08*small)+scratches*.235,0.,1.)*ao[ss]
  # Diagonal two-over, two-under twill. Highlights modulate both height
  # and finish; the dark carbon slots are not a flat colour multiplier.
  X=x+.20*z
  Y=y+.94*z
  if i==2:
   X=np.where(weave,x+.031*z,X)
   guide=300.2+10.8*np.clip((936.-x)/58.,0.,1.)
   Y=np.where(weave,21.*np.arctan2(y-guide,abs(z)+.05),Y)
  U=(X*.985+Y*.164)/1.48
  V=(Y*.985-X*.164)/1.48
  up=((np.floor(U)-np.floor(V))%4)<2
  T=np.where(up,U,V);Q=np.where(up,V,U)
  bow=np.sin(np.pi*(T%1))**.72
  wave=(.5+.5*np.cos((U-V)*1.570796+.27))
  tow=bow*(.24+.76*wave)
  hair=np.cos(12.56637*T+.093*small)
  wv=.65+.31*wave+(.32+.11*up)*bow+.058*hair
  key=colors[index].copy()
  key*= (1.+.015*small+.01*weather+.011*scatter+.014*fibers)[:,:,None]
  key[weave]*=wv[weave,None]
  key[grip]*=np.maximum(.4,1+.118*dots+.027*weather+.028*scatter)[grip,None]
  key[cold]*=(1.+.022*fibers+.009*scatter+.02*weather)[cold,None]
  lip=np.where(weave,.143,np.where(grip,.067,.24))
  key+=((185.-key)*(lip*abras)[:,:,None]).astype('f')
  key*=np.float32(.87+.13*ao[ss])[:,:,None]
  rf=rough[index]+.012*small+.009*weather+.010*fibers+.007*scatter
  rf+=grip*.05*dots+weave*(.052-.093*wave)+cold*(.019*fibers+.007*scratches)
  rf+=.047*(1-ao[ss])-.095*abras-.06*scratches
  me=metal[index]+weave*.023*wave
  h=.51+.012*small+.007*scatter+.015*fibers-.029*abras-.073*scratches+.018*weather
  h+=grip*(.114*dots+.023*small)+weave*(.135*tow+.026*hair)
  coat=np.where(weave,.32,np.where(led,.42,np.where(grip,.015,np.where(cold,.12,.055))))
  gloss=np.where(weave,.246,np.where(led,.145,np.where(grip,.44,.225)))
  aniso=np.where(cold,.21,np.where(weave,.08,.015))
  for cx,cy,W,H,sign,depth,stamp in masks:
   zone=(abs(x-cx)<W*.54)&(abs(y-cy)<H*.55)&(abs(sign*z-depth)<.94)&(dn*sign>.8)
   if not zone.any():continue
   sx=np.int32(((x[zone]-cx)*sign/W+.5)*(stamp.shape[1]-1)).clip(0,stamp.shape[1]-1)
   sy=np.int32(((y[zone]-cy)/H+.5)*(stamp.shape[0]-1)).clip(0,stamp.shape[0]-1)
   ink=stamp[sy,sx]
   paint=[196,148,88] if i==2 or cy>333 else [205,202,190]
   key[zone]=key[zone]*(1.-ink[:,None]*.87)+np.array(paint)*ink[:,None]*.87
   rf[zone]+=.092*ink;me[zone]-=.48*ink;h[zone]-=.22*ink;coat[zone]*=1.-.8*ink
  if i==1:
   # Fine curved version of the existing R3 diagonal witness. It is a
   # recessed brushed score with soft ends, never a floating object.
   r=np.clip((x-236.4)/26.8,0.,1.)
   d=np.abs(y-306.22)-(29.1-18.2*r+1.14*np.sin(np.pi*r))
   extent=np.clip(13.*np.minimum(r,1.-r),0.,1.)
   band=(sel('silver','shade')&(abs(z)>17.3))*extent
   score=np.exp(-(d/.317)**2)*band
   glint=np.exp(-((d-.53)/.27)**2)*band
   key*= (1.-.74*score+.083*glint)[:,:,None]
   rf+=.105*score-.049*glint
   h-=.31*score
   coat*=1.-.67*score
  E=np.zeros(key.shape,'f')
  for name,val in [('heat',(123,14,0)),('goldlit',(252,66,1)),('fire',(255,172,14)),('line',(47,15,0))]:
   E[sel(name)]=val
  core=sel('silver','pewter','shade','polished') & (x>275.) & (x<545.) & (np.abs(z)>19.)
  line=(x-274.3+np.maximum(0.,299.27-y)*-1.28-np.maximum(0.,y-311.2)*.96+2.4)%34.45
  glow=(np.exp(-np.minimum(line,34.45-line)*.375)*np.exp(-np.abs(y-305.9)*.135))*core
  E+=glow[:,:,None]*np.array([46.,6.,0.],dtype='f')
  E+=((sel('heatLow','ember')*np.exp(-np.maximum(0,np.abs(y-306)-6)*.204))[:,:,None]*np.array([89.,16.,0.],dtype='f'))
  if i==1:
   # Local amber/ivory highlight at the radius, not a solid white stripe.
   lamp=sel('goldlit','heat','fire') & (x>295) & (x<526)
   hot=np.exp(-((y-305.8)/2.13)**2)
   E[lamp,0]=232.+23.*hot[lamp]
   E[lamp,1]=33.+119.*hot[lamp]
   E[lamp,2]=3.+13.*hot[lamp]
  if i==2:
   rf[weave]+=.035
   rimpad=(sel('rubberC') & (x<882) & (y>384))
   rf[rimpad]-=.105
   coat[rimpad]=.106
   key[rimpad]*=.88
   key[weave]*=.89
  E*=(.89+.11*ao[ss])[:,:,None]
  emit[ss]=np.uint8(np.clip(E,0,255))
  finish[ss]=to8(np.stack([coat,gloss,aniso],axis=2))
  height[ss]=np.clip(h,0,1)
  bc[ss]=np.uint8(np.clip(key,0,255))
  orm[ss,:,0]=to8(ao[ss]);orm[ss,:,1]=to8(rf);orm[ss,:,2]=to8(me)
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
 prefix='T_AG_'+chr(65+i)+'_'
 imgs={'BaseColor':bc,'NormalGL':ngl,'ORM':orm,'AO':orm[:,:,0],'Roughness':orm[:,:,1],'Metallic':orm[:,:,2],'Height':np.uint16(height*65535)}
 imgs['Emissive']=dilate(emit);imgs['Finish']=dilate(finish)
 ndx=ngl.copy();ndx[:,:,1]=255-ndx[:,:,1];imgs['NormalDX']=ndx
 with ThreadPoolExecutor(4) as pool:
  tasks=[pool.submit(write,dst/(prefix+k+'.png'),v) for k,v in imgs.items()]
  for task in tasks:task.result()
 print('FINISH',prefix,round(time.time()-started,1),len(imgs),'4K maps',flush=True)
for i in [int(x) for x in sys.argv[1:]] or range(3):bake(i)
