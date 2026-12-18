"""V5. Author PBR response in the original 4K UVs. The reference images are never texture inputs.
Finish RGB stores coat weight, coat microfacet roughness and brushed anisotropy.
Positions come from the established illustration-space rest mesh, in artwork pixels.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import sys, time, cv2, numpy as np, pickle, shutil, json
from numba import njit
tool=Path(__file__).resolve().parents[1]
wk=tool.parents[1]/'Work'/tool.name/'V5'
src=Path('F:/FPSGAMEData/ArtProduction')/tool.name/'V4/PBR'
out=wk/'PBR';out.mkdir(exist_ok=True,parents=True)
cv2.setNumThreads(4)
pk,ch,labels,pal,groups=pickle.load(open(wk/'uv.pkl','rb'))
names=list(pal)
# roughness, reflectance tint multiplier, metallic, coat, coat roughness, anisotropy, grain
# Exposed bead-blasted plastic and elastomer are intentionally left diffuse.
profile={
'jet':(.261,.74,.84,.13,.177,.08,.63),
'cut':(.398,.69,.53,0.,.28,0.,.86),
'void':(.584,.73,.15,.0,.4,0.,.85),
'frame':(.304,.84,.89,.13,.187,.18,.64),
'satin':(.245,1.05,.91,.18,.151,.26,.56),
'blued':(.244,.85,.912,.26,.169,.18,.55),
'tube':(.23,1.016,.913,.21,.154,.225,.44),
'flute':(.217,.98,.95,.26,.16,.19,.52),
'edge':(.206,1.03,.947,.21,.144,.12,.53),
'ti':(.275,1.,.898,.13,.169,.24,.65),
'upper':(.248,1.061,.896,.2,.174,.23,.58),
'plane':(.323,.924,.852,.11,.241,.154,.79),
'lower':(.343,1.109,.75,.08,.23,.18,.86),
'handle':(.436,.84,.01,.04,.32,0.,.95),
'carbon':(.346,.88,.084,.78,.17,.02,.83),
'rubber':(.602,.76,.005,.0,.43,0.,1.),
'orange':(.243,.91,.56,.49,.186,.05,.62),
'ember':(.298,.92,.48,.18,.188,.081,.65),
'pearl':(.38,1.,.45,.02,.16,.04,1.),
'gilt':(.224,.98,.929,.12,.17,.19,.41),
'copper':(.234,1.04,.9,.14,.17,.14,.49),
'transparent':(.152,.645,.0,.89,.111,.01,.22),
'rim':(.252,.79,.104,.42,.166,.015,.42),
'trough':(.313,.81,.83,.11,.18,.18,.71),
'rib':(.251,.89,.161,.49,.141,.0,.49),
'mesh':(.55,.71,0.,.04,.31,.0,.93),
'cf_face':(.336,1.13,.16,.86,.175,.0,.79),
'cf_night':(.371,.845,.189,.45,.231,.0,.89),
'cf_chips':(.352,1.24,.088,.499,.207,.0,.83),
'volcanic':(.424,.945,.02,.052,.24,0.,1.),
'grit':(.551,1.12,.01,.03,.35,0.,1.12),
'sable':(.327,.863,.081,.251,.199,0.,.68),
'fillet':(.253,.94,.18,.318,.146,.03,.49),
'citrine':(.256,1.085,.908,.122,.146,.13,.45),
'band':(.233,.9,.82,.25,.14,.13,.5),
'nacre':(.239,.953,.942,.185,.154,.28,.418),
'obsidian':(.426,.779,.082,.074,.214,0.,.886)
}
tab=np.array([(.6,1.,0.,0.,.45,0.,.75)]+[profile[n] for n in names],dtype='f')
old=np.array([.5]+[pal[n][1] for n in names],dtype='f')
@njit(nogil=True)
def uvbasis(uv,grad,outside):
 # Tangent frame from the unmodified triangles. Texture V in Blender is up.
 for i in range(len(uv)):
  a,b,c=uv[i]
  den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
  if abs(den)<1.e-12: continue
  for y in range(max(0,int(min(a[1],b[1],c[1]))),min(4096,int(max(a[1],b[1],c[1]))+1)):
   for x in range(max(0,int(min(a[0],b[0],c[0]))),min(4096,int(max(a[0],b[0],c[0]))+1)):
    f=((b[1]-c[1])*(x+.5-c[0])+(c[0]-b[0])*(y+.5-c[1]))/den
    if f<-.0000005 or f>1.0000005: continue
    h=((c[1]-a[1])*(x+.5-c[0])+(a[0]-c[0])*(y+.5-c[1]))/den
    if h<-.0000005 or f+h>1.0000005: continue
    for j in range(7):outside[y,x,j]=grad[i,j]
def norm(x):return x/np.maximum(1e-10,np.linalg.norm(x,axis=1)[:,None])
def frames(g):
 path=wk/f'frame{g}.npy'
 if not path.exists():
  buf=np.zeros((4096,4096,7),'i1')
  for o in pk:
   if groups[o['part']]!=g:continue
   uv=o['packed'].astype('d')*4096
   p=o['p'][o['f']].astype('d')
   a,b=p[:,1]-p[:,0],p[:,2]-p[:,0]
   s,t=uv[:,1]-uv[:,0],uv[:,2]-uv[:,0]
   det=np.sign(s[:,0]*t[:,1]-s[:,1]*t[:,0])[:,None]
   tangent=norm((a*t[:,1:]-b*s[:,1:])*det)
   up=norm((a*t[:,:1]-b*s[:,:1])*det)
   up=norm(up-tangent*np.sum(up*tangent,axis=1,keepdims=True))
   attrs=np.rint(np.column_stack([tangent*127,up*127,np.full(len(tangent),int(o['label'][:2]))])).astype('i1')
   uvbasis(uv,attrs,buf)
  np.save(path,buf)
 return np.load(path,mmap_mode='r')
def load(pref,key):
 a=cv2.imread(str(src/(pref+key+'.png')),cv2.IMREAD_UNCHANGED)
 return cv2.cvtColor(a,cv2.COLOR_BGR2RGB) if a.ndim==3 else a
def write(name,img):
 if img.ndim==3:img=cv2.cvtColor(img,cv2.COLOR_RGB2BGR)
 if not cv2.imwrite(str(name),img,[cv2.IMWRITE_PNG_COMPRESSION,3]):raise RuntimeError(str(name))
def b8(x):return np.rint(255*np.clip(x,0.,1.)).astype('u1')
def ease(x):
 a=np.clip(x,0.,1.)
 return a*a*(3.-2.*a)
def bake(i):
 start=time.time()
 pref='T_OBS_'+chr(65+i)+'_'
 px=np.load(wk/f'bake{i}.npy',mmap_mode='r')
 frame=frames(i)
 ids=px[:,:,6].astype('u1')
 bc=load(pref,'BaseColor');orm=load(pref,'ORM');nor=load(pref,'NormalGL')
 extra=np.zeros_like(bc);extra[:,:,1]=98
 opacity=load(pref,'Opacity') if i==2 else None
 for j in range(0,4096,256):
  q=slice(j,j+256);p=px[q];sid=ids[q]
  flags=frame[q];obj=flags[:,:,6]
  x,y,z,nx,ny,nz,_,ao,edge=p.transpose(2,0,1)
  rough,tint,metal,coat,gloss,aniso,grain=tab[sid].transpose(2,0,1)
  noise=orm[q,:,1].astype('f')/255-old[sid]
  tintRGB=np.ones(p.shape[:2]+(3,),'f')
  # The artwork is shaded in tangent space. No colour ramp or white stripe in albedo.
  sx=np.zeros_like(x); sy=np.zeros_like(x); sz=np.zeros_like(x)
  def ismat(n):return sid==(names.index(n)+1)
  side=ease((np.abs(nz)-.65)/.33)
  top=ease((-ny-.69)/.31)
  if i==0:
   # Distinguish the rolled recess from the brushed facet directly above it.
   recess=(obj==2)
   sy[recess]=np.clip((y[recess]-334.93)*.087,-.81,.226)*side[recess]
   rough[recess]=.236;coat[recess]=.23;aniso[recess]=.215
   tint[recess & ismat('edge')]=.68
   tint[recess & ismat('frame')]=1.28
   satin=(obj==1)&ismat('upper')
   mid=satin & (y>=314.6) & (y<=331.49)
   sy[mid]=(-.107+(y[mid]-322.)*.00141)*side[mid]
   tint[mid]*=1.158
   cap=satin & ~mid
   sy[cap]=np.clip(.043+(y[cap]-315)*.002,-.018,.112)*side[cap]
   tint[cap]*=1.012
   edgeLine=satin & (y>329.4) & (y<331.2)
   rough[edgeLine]=.196;sy[edgeLine]=-.123*side[edgeLine];tint[edgeLine]*=1.14
   sidecap=(obj==1)&ismat('satin')&(x>924)
   sy[sidecap]=np.clip((y[sidecap]-328)*.013,-.295,.24)*side[sidecap]
   low=(y>349)&(y<403)&(obj==1)&(ismat('plane')|ismat('lower'))
   sy[low]=((y[low]-380)*.0012+.01)*side[low]
   tint[low]*=1.124
   flank=low&ismat('plane')
   tint[flank]*=1.212;rough[flank]=.375
   reveal=(obj==1)&ismat('jet')&(y>338.)&(y<350.)&(x>784)&(x<922)&(nz<-.9)
   sy[reveal]=np.clip((y[reveal]-347.8)*.042,-.54,.042)
   tint[reveal]*=.902
   rough[reveal]=.331
   dark=ismat('jet')|ismat('cut')|ismat('void')
   sy[dark&~reveal]=side[dark&~reveal]*.187
   tint[dark]*=.886
   # Preserve the nonmetallic screen print.
   ink=(orm[q,:,2]<110)&(bc[q,:,0]>123)&(obj==1)
   metal[ink]=.23;coat[ink]=.018;rough[ink]=.44;tint[ink]=.945
   tint[ink&(y<335)]=.473
  if i==1:
   face=ismat('cf_face')
   sy[face]=np.clip((y[face]-317.4)*-.0105,-.084,.21)*side[face]
   aniso[face]=.038;coat[face]=.405;gloss[face]=.167;tint[face]*=1.058
   metal[face]=.059
   facet=face & (y>318.5)
   sy[facet]=-.097*side[facet]
   deck=ismat('cf_night')&(y<304.)
   sz[deck]=np.sign(z[deck])*.236*top[deck]
   sx[deck]=top[deck]*.096
   coat[deck]=.25;rough[deck]=.418
   topBrim=ismat('satin')&(y>318)&(y<321)&(obj==11)
   sy[topBrim]=-.102*side[topBrim]
   tint[topBrim]*=1.22
   lower=(obj==11)&(y>352)
   sy[lower]=np.clip((y[lower]-354.)*.009,.143,.238)*side[lower]
   tint[lower]*=.536
   coat[lower]*=.27
   sx[lower]=side[lower]*.36
   metal[lower]=.442
   specLip=lower & (ismat('ti')|ismat('satin')|ismat('frame'))
   tint[specLip]*=1.23;rough[specLip]=.259
   bevel=(lower&ismat('carbon')&(np.abs(ny)>.15))|(lower&ismat('ti')&(np.abs(nz)>.7))
   sx[bevel]=0;sy[bevel]=0;coat[bevel]=.39;tint[bevel]*=1.75
   ribs=lower&ismat('frame')&(y>359.)
   sx[ribs]=0;sy[ribs]=.069*side[ribs]
   orange=ismat('band')
   coat[orange]=.075;rough[orange]=.196;tint[orange]*=.775
   trim=ismat('nacre') & (obj==11)
   tint[trim]*=1.18
   swirl=(obj==12)&ismat('nacre')
   tint[swirl]*=1.132
   # Keep the blue-black of the long spiral neutral.
   fluted=(obj==12)&ismat('tube')
   tintRGB[fluted]=[1.05,1.,.934]
   dark=(obj==20)&(ismat('frame')|ismat('jet'))
   tint[dark]*=.916
   sy[dark]=.138*side[dark]
   rough[dark]=.25
  if i==2:
   insert=ismat('cf_chips')
   sy[insert]=side[insert]*np.clip((x[insert]-977)*.003+.205,.129,.32)
   tint[insert]*=1.337
   sx[insert]=.156*side[insert]
   coat[insert]=.308
   palm=(obj==50)&ismat('volcanic')
   soft=ease((449-y)/7.)*ease((y-386)/13.)
   sy[palm]=np.clip((y[palm]-442.1+.067*(x[palm]-935))*.067,-.452,.34)*side[palm]*soft[palm]
   sx[palm]=np.clip((435-y[palm])*.073,0,.812)*side[palm]
   dress=palm&(y>447)
   sx[dress]=.2*side[dress]
   rough[palm]=.453-.022*soft[palm]
   shine=ease((y-425)/10.)*ease((445-y)/5.)
   coat[palm]=.046+.251*shine[palm]
   rough[palm]-=.093*shine[palm]
   tint[palm]*=1.05
   # The smoked skin has a glossy outside and restrained coverage.
   win=ismat('transparent')
   opacity[q][win]=b8(np.clip(opacity[q][win].astype('f')/255*.818,.137,.35))
   sy[win]=np.clip(.115+(x[win]+(y[win]-462)*.41-736)*.0018,-.05,.22)*side[win]
   rough[win]=.165;coat[win]=.685
   gold=ismat('citrine')|ismat('gilt')
   tintRGB[gold]=[1.042,1.071,1.252]
   plastics=ismat('sable')|ismat('fillet')|((obj==40)&ismat('volcanic'))
   sy[plastics]=side[plastics]*.215
   sx[plastics]=.17*side[plastics]
   coat[plastics]*=.7
   amber=ismat('orange')|ismat('ember')
   tint[amber]*=.971
  if i==3:
   resin=(obj==70)&ismat('carbon')
   sy[resin]=np.clip((y[resin]-325.96)*.082,-.77,.202)*side[resin]
   sz[resin]=np.clip(z[resin]*.054-.042,-.64,.46)*top[resin]
   coat[resin]=.395;gloss[resin]=.172;rough[resin]=.415;tint[resin]*=1.202
   metal[resin]=.038
   band=(obj==60)&(x<1054.)&(y<380)&~ismat('orange')
   sy[band]=np.clip(np.where(y[band]<348.,(y[band]-335.3)*.071,(y[band]-365.4)*.085),-.736,.303)*side[band]
   grain[band]*=.833
   rough[band]=.291;coat[band]=.099
   tint[band]*=.785
   stripe=(obj==60)&(x>1042)&ismat('tube')
   tintRGB[stripe]=[1.08,1.048,.989]
   pad=(obj==60)&(x>1190)&(y>317)
   sy[pad]=np.clip((y[pad]-334.)*.005,-.29,.518)*side[pad]
   sx[pad]=np.clip((x[pad]-1269)*.018,-.178,.22)*side[pad]
   sy[pad]=np.where(y[pad]<341,np.clip((y[pad]-337.2)*.051,-.659,.18),sy[pad])*side[pad]
   tint[pad]*=1.13
   padsoft=ismat('rubber')&pad
   tint[padsoft]*=2.033;rough[padsoft]=.468;coat[padsoft]=.15;gloss[padsoft]=.387
   rough[padsoft]-=.046*ease((346-y[padsoft])/23.)
  metal+=.026*edge
  rgb=bc[q].astype('f')*tint[:,:,None]*tintRGB
  rgb*=np.float32(.87+.13*ao)[:,:,None]
  bc[q]=np.clip(rgb+.5,0,255).astype('u1')
  orm[q,:,1]=b8(np.clip(rough+noise*.56-.013*edge,.101,.923))
  orm[q,:,2]=b8(metal)
  extra[q,:,0]=b8(coat)
  extra[q,:,1]=b8(np.clip(gloss+noise*.34,.086,.84))
  extra[q,:,2]=b8(aniso)
  # Tangent micrograin with gentle, continuously varying optical curvature.
  a=sx*flags[:,:,0]+sy*flags[:,:,1]+sz*flags[:,:,2]
  b=sx*flags[:,:,3]+sy*flags[:,:,4]+sz*flags[:,:,5]
  dx=((nor[q,:,0].astype('f')-127.5)*grain+a)/127.5
  dy=((nor[q,:,1].astype('f')-127.5)*grain+b)/127.5
  zz=.5/np.sqrt(1.+dx*dx+dy*dy)
  nor[q,:,0]=b8(.5+dx*zz);nor[q,:,1]=b8(.5+dy*zz);nor[q,:,2]=b8(.5+zz)
 holes=np.uint8(ids==0)
 dis,which=cv2.distanceTransformWithLabels(holes,cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
 keep=(holes!=0)&(dis<=12); ix=np.flatnonzero(~holes.ravel().astype(bool))[which[keep]-1]
 for layer in (bc,nor,orm,extra,opacity):
  if layer is not None:layer[keep]=layer.reshape((-1,)+layer.shape[2:])[ix]
 bc[dis>12]=[30,31,32];orm[dis>12]=[255,145,0];nor[dis>12]=[128,128,255]
 ndx=nor.copy();ndx[:,:,1]=255-nor[:,:,1]
 images={'BaseColor':bc,'Roughness':orm[:,:,1],'Metallic':orm[:,:,2],'ORM':orm,'NormalGL':nor,'NormalDX':ndx,'Finish':extra}
 if i==2:images['Opacity']=opacity
 for key in ('Height','AO'):shutil.copyfile(src/(pref+key+'.png'),out/(pref+key+'.png'))
 with ThreadPoolExecutor(4) as pool:
  for task in [pool.submit(write,out/(pref+k+'.png'),img) for k,img in images.items()]:task.result()
 print(pref, round(time.time()-start,2),flush=True)
for i in [int(n) for n in sys.argv[1:]] or range(4):bake(i)
