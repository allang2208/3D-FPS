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
  assert cv2.imwrite(str(dst/('T_EX_'+key+'_'+tag+'.png')),im,[cv2.IMWRITE_PNG_COMPRESSION,3])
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
  if kind in ('steel','edge','body','satin','gun','rim','lens','copper'):
   grainline=np.sin(v*29.+np.sin(u*.102+v*3.)+g*.9)*.66+np.cos(v*17.-u*.03)*.34
   dr+=.018*grainline;variation+=grainline*1.8
   dh+=grainline*.012
   if kind in ('steel','satin','edge'):variation+=np.where((ny>.14)&(ny<.94),7,0)
  if kind in ('red','wine','vermilion'):
   variation+=np.where((ny>.15)&(ny<.94),9,0);dh*=.63
   dr+=np.cos(v*2.3+u*.65)*.006
  if kind in ('poly','grip','rubber'):
   pebble=np.tanh(g*1.8+noise*.78)
   dr+=pebble*.035;variation+=pebble*2.5;dh+=pebble*.048
   if kind=='grip':
    u1=(x*.86+z*.5);v1=(z*.86-x*.5)
    pattern=np.minimum(np.cos(u1*3.3),np.cos(v1*3.3))
    dh+=.125*pattern;variation+=6.8*pattern
  if kind in ('sleeve','graphite','charcoal'):
   # Local polar UV in the painted artwork. On the planar sill, continue along the terminal tangent.
   coarse=s;theta=.109;rad=903.;last=theta+318.2/1.75/rad
   px=-x+(785.-870.)/1.55+rad*np.cos(theta)
   pz=-z+(129.-369.)/1.75+rad*np.sin(theta)
   phi=np.minimum(np.arctan2(pz,px),last)
   s=(px*np.cos(phi)+pz*np.sin(phi)-rad)*1.55+74
   t=((phi-theta)*rad+(pz*np.cos(phi)-px*np.sin(phi)))*1.75
   brushed=np.sin(t*9.2+np.sin(s*.27)+.42*noise)
   fine=np.tanh(g*1.33+noise*.76)
   # Differentiate satin raised edges and bead-blast recessed fields without painted shadows.
   if kind=='graphite':
    variation=.62*coarse+1.42*f+1.6*brushed+np.where((ny>.18)&(ny<.88),6.,0)
    dr=dr*.82+.021*brushed
    dh=.011*f+.008*brushed
   if kind=='sleeve':
    variation=f*2.65+coarse*.74+1.85*fine
    dr=.025*f+.023*fine+.011*coarse
    dh=.028*f+.025*fine
    # A quiet screen-printed index along the light inlet.
    stations=(t-46.)/16.98;dx=abs(s-73.7)
    ticks=(abs(stations-np.round(stations))<.026)&(stations>-.2)&(stations<7.15)&(dx>14.7)&(dx<18.2)&(ny>.98)
    variation+=ticks*38;dh-=ticks*.025
   if kind=='charcoal':
    cell=np.minimum(np.cos((t+s)*2.35),np.cos((t-s)*2.35))
    variation+=3.9*cell
    dh+=.033*cell;dr+=.019*cell
  if kind=='carbon':
   # Wrap the twill across the crown instead of planar mottle.
   sweep=(y-.35)+np.sign(y-.35)*np.maximum(-z-39.3,0.)
   a=(x+sweep)*.435;b=(x-sweep)*.435
   cross=(np.floor(a)-np.floor(b))%4<2
   thread=np.where(cross,a,b)
   woven=np.sin((thread%1)*np.pi)
   strand=np.sin(19*thread)
   dh=.126*woven+.017*strand+.017*f
   variation+=np.where(cross,13,-4)*woven+2.5*strand
   dr+=np.where(cross,-.076,.055)*woven
  if kind=='forged':
   facet=np.sin(np.floor(u*.24+np.cos(v*.32))*3.1+np.floor(v*.166-u*.11)*3.7)
   variation+=facet*4.25+np.sin(2*u+.63*v)*.9;dr+=facet*.031
  # Artist-authored falloff in object space keeps both painted faces continuous across UV charts.
  if kind=='glass':
   rr=np.hypot(x+174/1.55,z+165/1.75)/24.5
   az=np.arctan2(-z-165/1.75,-x-174/1.55)
   col=np.array([26,25,31])
   variation=variation*.14+np.clip(rr,0,1)**3*7+3*np.cos(az+1.25)*rr
   dh*=.045;dr=dr*.046+.023*rr**2
   rim=np.clip(rr[:,None],0,1)
   emit[mask]=np.clip((rim**4*.57+rim**16*.95)*[87,14,10]+[7,1,2],0,255)
  if kind in ('steel','body','satin','copper') and key=='B_Corona':
   r=np.hypot(x+174/1.55,z+165/1.75)
   sheen=np.where((r>25)&(r<54.1),np.sin(14*r)*.91+np.sin(6*r)*.92,0)
   variation+=sheen;dr+=.013*sheen
   r=palette[kind][2]
  if kind in ('peak','hot','rose','amber','straw','cherry','ember','reddish','brass'):
   rgb={'peak':[255,87,68],'hot':[233,59,48],'rose':[177,22,15],'cherry':[99,10,7],'ember':[125,17,12],'amber':[100,45,20],'straw':[141,85,49],'reddish':[41,6,3],'brass':[66,19,8]}[kind]
   val=np.full(x.shape,.91,np.float32)
   if key=='B_Corona':
    az=np.arctan2(-z-165/1.75,-x-174/1.55)
    dist=np.hypot(x+174/1.55,z+165/1.75)
    # Irregular luminous filament under a smooth rim, restrained, without spark particles.
    flick=.018*np.sin(az*77)+.025*np.sin(az*137+g*.28)+.02*np.sin(az*17)
    edge=.86+.118*np.cos(2*az+.74)+flick+.125*np.maximum(0,np.cos(az*8+2.13))**16
    val=np.where(dist<53,edge,.71+.094*np.sin(x*.7))
   if key=='A_Armor':
    px=785-x*1.55
    val=.81+.085*np.sin((px-640)/36.)+.07*np.cos(px/21.)+.15*np.clip((px-717)/44,0,1)
   if key=='C_Trim':
    val=np.clip(.64+.05*np.cos(x*.27)-.0011*(-z-155),.47,.73)
    col=col*np.array([.68,.72,.74])
   emit[mask]=np.clip(val[:,None]*rgb,0,255)
   dh*=.13;dr*=.32
  if key=='D_Frame':
   dark=((x>96)&(x<197)&(z<-133)&(np.abs(y)<12))
   dr+=np.where(dark,.14,0); variation-=np.where(dark,7.5,0)
  colors[mask]=np.clip(col+variation[:,None],0,255)
  rough[mask]=np.clip(255*(dr+r),0,255)
  mr[mask]=round(metal*255);bump[mask]=dh
 del p,face,micro,grain,soft
 labels=cv2.distanceTransformWithLabels((m==0).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)[1]
 idx=np.where(m>0);lb=labels[m==0]-1
 src=(idx[0][lb],idx[1][lb]);del labels,idx,lb
 for a in (colors,ao,rough,mr,bump,emit):a[m==0]=a[src]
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
