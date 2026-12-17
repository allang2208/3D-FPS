"""Material atlas authoring • all surface positions come from the real mesh."""
from nest import *
from scipy.ndimage import distance_transform_edt
import math
P=W/'Package/Textures'
N=4096
palette=json.loads((W/'palette.json').read_text())
L=list(palette)
@njit
def map_tri(t,xyz,mid):
 coords=np.zeros((N,N,3),np.float32);pid=np.zeros((N,N),np.uint8);face=np.zeros((N,N),np.float32)
 for i in range(len(t)):
  a,b,c=t[i];A,B,C=xyz[i]
  det=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
  if abs(det)<1e-9:continue
  normal=np.cross(B-A,C-A)
  yn=abs(normal[1])/(np.sqrt((normal*normal).sum())+1.e-13)
  for y in range(max(0,int(min(a[1],b[1],c[1]))),min(N,1+int(max(a[1],b[1],c[1])))):
   for x in range(max(0,int(min(a[0],b[0],c[0]))),min(N,1+int(max(a[0],b[0],c[0])))):
    u=((x+.5-a[0])*(c[1]-a[1])-(y+.5-a[1])*(c[0]-a[0]))/det
    v=((b[0]-a[0])*(y+.5-a[1])-(b[1]-a[1])*(x+.5-a[0]))/det
    if u>=-1.e-7 and v>=-1.e-7 and u+v<=1.0000001:
     pid[y,x]=mid[i]+1
     for j in range(3):coords[y,x,j]=A[j]+(B[j]-A[j])*u+(C[j]-A[j])*v
     face[y,x]=yn
 return pid,coords,face
def files(key):
 f=np.load(W/(key+'.npz'));uv=np.load(W/(key+'_UV.npz'))
 ts=[];pos=[];ids=[]
 for i in range(len(f['names'])):
  a=str(i);ti=f[a+'tri'];ts.append(uv[a][ti]*[N,-N]+[0,N]);pos.append(f[a+'xyz'][ti]);ids.append(f[a+'mid'])
 m,p,face=map_tri(np.concatenate(ts),np.concatenate(pos),np.concatenate(ids))
 dst=P/key;dst.mkdir(parents=True,exist_ok=True)
 def save(tag,im):
  if im.ndim==3:im=im[:,:,::-1]
  assert cv2.imwrite(str(dst/('T_RL_'+key+'_'+tag+'.png')),im,[cv2.IMWRITE_PNG_COMPRESSION,3])
 rng=np.random.default_rng(2277+ord(key[0]))
 def rand(n):return cv2.resize(rng.standard_normal((n,n),dtype=np.float32),(N,N),interpolation=cv2.INTER_CUBIC)
 micro=rand(N)
 grain=rand(1555)
 soft=rand(143)
 ao=np.load(W/(key+'_AO.npy'))
 # Smooth only tight noisy areas of the real 32-ray cavity bake.
 ao=cv2.bilateralFilter(ao,5,27,2)
 print(key,'covered',round(np.mean(m>0),4),'AO',np.percentile(ao[m>0],[5,50,95]),flush=True)
 colors=np.zeros((N,N,3),np.uint8);mr=np.zeros_like(m);rough=np.zeros_like(m);emit=np.zeros_like(colors)
 bump=np.zeros((N,N),np.float32)
 for j,kind in enumerate(L):
  mask=m==(j+1)
  if not mask.any():continue
  h,metal,r=palette[kind]
  col=np.array(list(bytes.fromhex(h)),np.float32)
  x,y,z=p[mask].T;ny=face[mask]
  noise=micro[mask];g=grain[mask];s=soft[mask]
  u=x+.32*y;v=z+.53*y
  f=noise*.45+g*.56
  variation=f*2.1+s*1.17;dr=f*.024+s*.016
  dh=f*.022
  chamfer=(ny>.08)&(ny<.95)
  if kind in ('silver','burnish','steel','body','gun','rim','satin','rosemetal','copper','gold','gilt','graphite','nickel','ochre','roselight'):
   brush=np.sin(v*16.6+.65*g+np.cos(u*.3))*.46+np.cos(v*10.3+u*.71+f*.58)*.43
   variation+=brush*2.54+chamfer*8.6
   dr+=brush*.027-.038*chamfer
   dh+=.012*brush
   if kind in ('rosemetal','copper','roselight'):
    variation+=np.cos((v-u)*.31)*2.5+chamfer*6.4;dr-=chamfer*.03
  if kind in ('sleeve','poly','grip','foam','rubber','charcoal'):
   grain1=np.tanh(g*1.3+noise*.81)
   dr+=grain1*.045;variation+=grain1*2.65;dh+=grain1*.034
   if kind in ('grip','foam'):
    p1=x*.944+z*.33;p2=z*.944-x*.33
    check=np.maximum(np.cos((p1-p2)*3.1+.11*f),np.cos((p1+p2)*3.1+.11*f))
    h=1.-np.clip((check-.52)/.48,0.,1.)
    dh+=(.079 if kind=='grip' else .051)*h
    variation+=h*6.1;dr+=.034*check
  if kind in ('rose','blush','petal','mauve','dust','red','pearl','milk','white','wine','nickel'):
   variation*=.73
   # Fine satin coating, exposed edges, a few hairline discontinuities only.
   enamel=np.sin(.46*v+.21*u)*.25+np.cos(.64*v-.16*u)*.24+.62*f
   variation+=enamel*1.8
   dr+=enamel*.012;dh*=.68
   dh+=.006*enamel
   wear=np.clip((g+noise*.5+s*.8-1.43)*1.24,0,1)*chamfer
   variation+=chamfer*5.4+wear*9.-4.*(1-ao[mask]/255)
   dr-=chamfer*.037+wear*.064
   dh-=.044*wear
   if kind in ('petal','rose','dust','mauve','blush'):
    col*=np.array([1.,.969,.975])
  if kind in ('glass','smoke','blueglass'):
   reflection=(.5+.5*np.cos(u*.058+v*.032))**3.4
   dh*=.1;dr=dr*.38+.038*reflection
   variation=variation*.24+reflection*17
   if kind=='glass':col=np.array([54.,47.,54.])
   if kind=='smoke':col=np.array([79.,72.,80.])
  if kind in ('softtouch','microtex','padgrain'):
   tiny=np.tanh(noise*1.32+g*.75)
   variation=2.9*tiny+1.12*s+3.7*chamfer
   dh=tiny*.033
   dr=.031*tiny+.024*g+.012*s
   if kind=='microtex':
    q=x*.857+z*.515;v1=z*.857-x*.515
    patt=np.minimum(np.cos(q*3.2),np.cos(v1*3.2))
    h=np.clip((patt+.35)*1.7,0.,1.)
    variation+=h*11.-4.;dh+=.099*h;dr-=.064*h
   if kind=='padgrain':
    embossed=np.cos(z*5.9+y*.14)
    variation+=1.7*embossed;dh+=.025*embossed
  if kind=='cavity':variation*=.28;dh*=.18
  if kind=='burnish':
   variation+=3.8*np.cos(z*.33)+1.5*np.sin(x*.28)
  if kind=='resin':
   # Smooth face and a subtly more frosted moulded edge.
   ao[mask]=255
   variation=.29*f+.3*s
   dr=.005*f+.006*s+.045*chamfer
   dh=.0012*g+.0024*s
  if kind=='black':dh*=.43
  if kind in ('magenta','blue'):
   rgb=[232,38,117] if kind=='magenta' else [51,164,239]
   emit[mask]=np.clip((.52+.42*np.sin(.22*x)**2)[:,None]*rgb,0,255)
   dh*=.22
  if kind=='gilt':emit[mask]=[33,25,15]
  if kind=='roselight':emit[mask]=[80,32,27]
  if kind=='red' and key=='B_Shell':emit[mask]=[62,14,26]
  # Dotted factory rubs and pencil-fine varnish scuffs in illustration space.
  if kind in ('rose','petal','milk','pearl','graphite','steel','mauve','white'):
   cu=944.-1.085*x;cv=226.-1.22*z
   w=np.zeros_like(x)
   for a,b,dx,dy in [(251,327,17,-17),(258,325,8,-10),(263,312,4,-5),(193,359,8,5),(139,289,7,4),(365,317,6,-5),(1217,417,-5,-7),(1251,346,5,0),(599,376,9,-3),(903,312,6,-6),(791,393,5,-2),(355,357,10,-8),(474,317,5,1),(1268,313,4,1),(69,302,8,3),(811,284,3,-1)]:
    sel=(np.abs(cu-a)<abs(dx)+2)&(np.abs(cv-b)<abs(dy)+2)&(ny>.73)
    if not sel.any():continue
    aa=cu[sel]-a;bb=cv[sel]-b
    t=np.clip((aa*dx+bb*dy)/(dx*dx+dy*dy),0,1)
    distance=np.hypot(aa-t*dx,bb-t*dy)+noise[sel]*.062
    w[sel]=np.maximum(w[sel],np.clip((.32-distance)*4.5,0,1)*(.62+.35*np.cos(t*14)))
   variation-=w*46;dh-=w*.076;dr+=w*.043
  if kind=='arcskin':
   speck=np.tanh(.92*noise+.95*g)
   variation=speck*2.42+s*.90
   dr=.038*speck+.016*s
   dh=.036*speck+.006*np.sin(z*4.1+.05*y)
   col=np.array([43.,44.,49.],np.float32)
  if kind=='shell_grip':
   from silhouette import masks,smooth
   a1,b1,c1,d1,e1=[a.astype(np.float32) for a in masks(944.-1.085*x,226.-1.22*z)]
   col=np.tile(np.array([58.,59.,63.],np.float32),(len(x),1))
   r=np.full_like(x,.45);metal=np.full_like(x,.35)
   for dist,tone,metallic,roughness in [(b1,(33,34,37),.04,.69),(a1,(239,172,176),.29,.325),(c1,(221,156,161),.14,.54),(d1,(41,42,46),.56,.37),(e1,(14,15,18),.22,.55)]:
    weight=smooth(-.11,.28,dist)
    seam=np.exp(-((dist+.11)/.34)**2)
    col+=(np.array(tone,np.float32)-col)*weight[:,None]
    col*=1.-.49*seam[:,None]
    metal+=weight*(metallic-metal)
    r+=weight*(roughness-r)
    dr+=.079*seam;dh-=.068*seam
    variation+=4.3*np.exp(-((dist-.61)/.41)**2)
   palm=smooth(.0,.74,b1);rose=smooth(.0,.68,c1)
   stipple=np.tanh(g*1.5+noise*.82)
   s1=x*.91+z*.38;s2=z*.91-x*.38
   dot=np.minimum(np.cos(s1*4.26+.2*g),np.cos(s2*4.26+.16*g))
   relief=smooth(-.4,.67,dot)
   dh+=palm*(stipple*.054+relief*.118)+rose*(stipple*.038+relief*.108)
   variation+=palm*(stipple*4.6+relief*8.6-2.2)+rose*(stipple*3.8+relief*8.1-1.5)
   dr+=(palm+.68*rose)*(.047*stipple-.046*relief)
  colors[mask]=np.clip(col+variation[:,None],0,255)
  rough[mask]=np.clip(255*(dr+r),0,255)
  mr[mask]=np.clip(np.rint(metal*255),0,255).astype("uint8");bump[mask]=dh
 del p,face,micro,grain,soft
 labels=cv2.distanceTransformWithLabels((m==0).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)[1]
 idx=np.where(m>0);lb=labels[m==0]-1
 src=(idx[0][lb],idx[1][lb]);del labels,idx,lb
 for a in (colors,ao,rough,mr,bump,emit):a[m==0]=a[src]
 if key=='C_Medallion':
  tran=(m==L.index('resin')+1).astype(np.uint8)*255;tran[m==0]=tran[src]
  save('Transmission',tran)
 del src
 save('BaseColor',colors);save('Roughness',rough);save('Metallic',mr);save('AO',ao)
 save('ORM',np.dstack([ao,rough,mr]));save('Emissive',emit)
 save('Height16',np.clip(32768+54000*bump,0,65535).astype('uint16'))
 # Tangent detail normals from the authored height, RGB +Y and -Y conventions.
 u=cv2.Sobel(bump,cv2.CV_32F,1,0,ksize=3,scale=-.38)
 v=cv2.Sobel(bump,cv2.CV_32F,0,1,ksize=3,scale=.38)
 norm=1/np.sqrt(1+u*u+v*v)
 nmap=np.clip(127.5+127.5*np.stack([u*norm,v*norm,norm],axis=-1),0,255).round().astype(np.uint8)
 save('NormalGL',nmap);nmap[:,:,1]=255-nmap[:,:,1];save('NormalDX',nmap)
 print('Finished',key,flush=True)
if __name__=='__main__':
 for k in sorted(W.glob('*_UV.npz')):
  if len(sys.argv)==1 or k.name[0] in sys.argv[1:]:files(k.stem[:-3])
