"""Replace the collapsed crown with loops fitted to Photo09's swept exterior.
All other sections inherit their Game09 positions, including the fitted grip.
"""
import numpy as np, math, os,json
from pathlib import Path
from scipy.spatial.transform import Rotation
O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART']);G=A.parent/'Game09'
read=lambda p:json.loads(p.read_text('utf8'))
def smooth(x):return (lambda u:u*u*(3.-2.*u))(max(0.,min(1.,x)))
def unit(x):return x/np.maximum(1.e-12,np.linalg.norm(x,axis=-1,keepdims=True))
def flat(x):return unit(np.cross(x[:,2]-x[:,0],x[:,1]-x[:,0]))
def crown():
 # Subdivide the crest, the end sweep and the moving window independently.
 samples=np.unique(np.r_[np.linspace(-7.64,-5.37,17),np.linspace(-5.37,-.17,8),np.linspace(-.15,.24,15),np.linspace(.32,16.662,17)])
 angles=np.unique(np.r_[np.linspace(0.,math.pi,45),.682,math.pi-.682])
 def shell(y,d):
  rear=smooth((-y-5.37)/2.29);width=1.272-.055*rear-d
  origin=6.437-1.135*rear-.005*d;crest=8.102-1.728*rear-d
  low=4.615+.014*math.sin(-.188*y)+.128*rear
  bottom=low+(6.608-low)*smooth((y+.15)/.39)
  a=(1.-smooth((-y-5.17)/1.617))
  def point(t):
   cs=math.cos(t);sn=math.sin(t);band=abs(cs)
   z=origin+(crest-origin)*sn+.039*(1.-smooth((band-.635)/.115))*a+.027*math.exp(-((band-.77)/.045)**2)
   z+=min(1.,max(0.,(cs-.45)*2))*max(0.,bottom+.083-origin)*(1.-sn)
   return [.08-width*cs,y,z]
  arc=np.array([point(t) for t in angles])
  return np.vstack([[[.08-width,y,bottom+.0455]],arc,[[.08+width,y,low+.0455]]])
 def side(y,d):
  ps=shell(y,d)
  dy=(shell(y+.00005,d)-shell(y-.00005,d))/.0001
  tang=np.gradient(ps,axis=0)
  tang[:2]=[0,0,1];tang[-2:]=[0,0,-1]
  normal=unit(np.cross(tang,dy))*(1. if d==0 else -1.)
  return ps,normal
 rows=[];norms=[]
 for y in samples:
  out,no=side(y,0.);inside,ni=side(y,.091)
  # Semicircular bottom returns only influence their own loops. Their normals
  # cannot propagate up the side wall or around the window in the tangent bake.
  def turn(k):
   c=(out[k]+inside[k])*.5;r=(out[k]-inside[k])*.5
   pp=[];nn=[]
   for angle in np.linspace(0.,math.pi,7)[1:-1]:
    pp.append(c+math.cos(angle)*r-[0.,0.,.0455*math.sin(angle)])
    norm=no[k]*math.cos(angle)-np.array([0.,0.,math.sin(angle)])
    nn.append(norm)
   return pp,nn
  rp,rn=turn(-1);lp,ln=turn(0)
  rows.append(np.vstack((out,rp,inside[::-1],lp[::-1])))
  norms.append(np.vstack((no,rn,ni[::-1],ln[::-1])))
 V=np.array(rows);N=unit(np.array(norms));ny,nx=V.shape[:2]
 # Continuous UV along the crown, rather than a projection that changes on
 # the diagonal of a curved quad. Preserve world density down the length.
 u=np.cumsum(np.r_[0.,np.linalg.norm(np.diff(V[18],axis=0),axis=1)])
 ud=np.tile(u,(ny,1));tex=np.stack((V[:,:,1],ud),axis=-1)/3.84
 v=V.reshape(-1,3);n=N.reshape(-1,3);uv=tex.reshape(-1,2)
 faces=[];ns=[];uvs=[]
 for i in range(ny-1):
  for j in range(nx):
   a=i*nx+j;b=a+nx;c=(i+1)*nx+(j+1)%nx;e=i*nx+(j+1)%nx
   if np.linalg.norm(v[a]-v[c])<=np.linalg.norm(v[e]-v[b]):pairs=[[a,b,c],[a,c,e]]
   else:pairs=[[a,b,e],[e,b,c]]
   for indices in pairs:
    faces.append(indices);ns.append(n[indices]);uvs.append(uv[indices])
 # Explicit triangulated ends with separate end normals and no smoothing across the lip.
 count=len(angles)+2
 for iy,sign in [(0,-1),(ny-1,1)]:
  off=iy*nx
  def cap(idx):
   idx=np.array(idx)+off
   if flat(v[idx][None])[0,1]*sign<0:idx=idx[::-1]
   faces.append(idx);ns.append(np.tile([0.,sign,0.],(3,1)));uvs.append(v[idx][:,[0,2]]/3.84)
  for j in range(count-1):
   r=2*count+4-j
   cap([j,j+1,r-1]);cap([j,r-1,r])
  for j in range(1,6):
   cap([count-1,count-1+j,count+j]);cap([0,nx-j,nx-1-j])
 return v,np.array(faces),np.array(ns),np.array(uvs)
d=np.load(G/'exterior.npz');v=d['v'];t=d['t'];n=d['n'];uv=d['uv'];param=d['parameters'];part=d['part'];tone=d['tone']
xyz=v[t];fn=flat(xyz)
master=np.load(A/'master_normals.npz')
refnorm=np.zeros_like(v);refnorm[master['ids']]=master['normals']
def errors(pts,normals):
 exact=flat(pts);sel=(np.abs(exact[:,0])>.999995)&(pts[:,:,0].mean(1)<-1.18)&(pts[:,:,2].mean(1)<6.51)&(pts[:,:,1].mean(1)<0.)
 deviation=np.degrees(np.arccos(np.einsum('ij,ikj->ik',exact[sel],normals[sel]).clip(-1.,1.)))
 return {'flat_right_triangles':int(sel.sum()),'max_deg':round(float(deviation.max()),4),'over_5deg':int((deviation>5.).sum())}
stats={};at=0
for name,count,kind in read(G/'pieces.json')['nodes']:
 idx=np.arange(at,at+count);at+=count
 if name=='Continuous formed top cover':
  oldids=idx;stats['old']=errors(xyz[idx],n[idx]);continue
 if name in ['Handguard | smooth die with recessed flanks','Pistol grip | rolled palm swell','Buttstock | dished cheek','Rubber heel']:
  ref=refnorm[t[idx]];ok=((ref*fn[idx,None,:]).sum(-1)>.5)
  n[idx]=np.where(ok[:,:,None],ref,n[idx])
 if name in ['Barrel | eased profile','Upper cover | tapered tube','Rolled nose']:
  ctr=np.array([.08,0.,6.656 if kind=='GasTube' else 3.953])
  radial=xyz[idx]-ctr;radial[:,:,1]=0.;radial=unit(radial)
  radial*=np.sign((radial*fn[idx,None,:]).sum(2,keepdims=True))
  sel=abs(fn[idx,1])<.075
  n[idx[sel]]=radial[sel]
  caps=abs(fn[idx,1])>.9999
  n[idx[caps]]=fn[idx[caps],None,:]
 if name.startswith(('09 | Integral','Bent receiver','Front shoulder','Left upper reinforcement','Rail |','Rolled rear closure')):
  sel=abs(fn[idx]).max(1)>.999995
  n[idx[sel]]=fn[idx[sel],None,:]
cv,ct,cn,cu=crown()
stats['new']=errors(cv[ct],cn)
keep=np.ones(len(t),bool);keep[oldids]=False
ids,tr=np.unique(t[keep],return_inverse=True)
v=np.vstack((v[ids],cv));t=np.vstack((tr.reshape(-1,3),ct+len(ids)))
n=np.vstack((n[keep],cn));uv=np.vstack((uv[keep],cu));param=np.vstack((param[keep],np.tile([1.,0.],(len(ct),3,1))))
tone=np.r_[tone[keep],np.ones(len(ct))]
part=np.concatenate((part[keep],np.repeat('ReceiverCover',len(ct))))
xyz=v[t]
# Keep the selector polish on the right outer receiver face only.
param[:,:,1]=((part=='Body')&(np.abs(xyz[:,:,0]+1.12).max(1)<.002))[:,None]
ref=next(b['world'] for b in read(O.parent/'Game07/final_skin.json')['bones'] if b['name']=='WPN_root')
rot=Rotation.from_quat(ref[3:7]).as_matrix()
coords=v@rot.T+ref[:3];attrs=np.concatenate((n@rot.T,uv,param,xyz[:,:,1:]),axis=2)
if not np.isfinite(attrs).all() or stats['new']['max_deg']>1.:raise RuntimeError(stats)
coords.astype('<f').tofile(O/'vertices.bin');t.astype('<i4').tofile(O/'index.bin');attrs.astype('<f').tofile(O/'corner.bin')
(O/'slots.json').write_text(json.dumps(part.tolist(),separators=(',',':')),'utf8')
np.savez_compressed(A/'exterior.npz',v=v,t=t,n=n,part=part,tone=tone,uv=uv,parameters=param)
stats.update(vertices=len(v),triangles=len(t),original_cover=len(oldids),new_cover=len(ct),master_transferred=len(master['ids']))
(A/'normals.json').write_text(json.dumps(stats,indent=2),'utf8');print(stats)
