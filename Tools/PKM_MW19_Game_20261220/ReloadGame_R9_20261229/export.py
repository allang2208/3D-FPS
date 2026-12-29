"""Export the selected R9 keys. Only the idle seam uses the installed PKM rest hold."""
from pathlib import Path
import os,json,hashlib,sys
import numpy as np
from scipy.spatial.transform import Rotation
here=Path(__file__).resolve().parent
base=here.parents[2]
work=base/'Work/PKM_ReloadGame_R9_20261229'
work.mkdir(exist_ok=True,parents=True)
source=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/'PKM_MW19_GMod_20261220'
approved=source/'ReloadClean_R9_20261229'
inputs=source/'ReloadStudy_R1_20261228/Inputs'
manifest=Path(os.environ.get('FPS_ART_REVIEWS','F:/FPSGAMEData/ArtReviews'))/'Weapons'/source.name/approved.name/'candidate.json'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ramp(a,b,t):
 x=np.clip((t-a)/(b-a),0.,1.)
 return x**3*(10.+x*(-15.+6*x))
def export():
 data=json.loads(manifest.read_text(encoding='utf8'))
 names=json.loads((inputs/'rig.json').read_text())['names']
 idle=np.fromfile(inputs/'idle.bin','<f4').reshape(len(names),10).astype(float)
 rest=np.load(inputs/'rest_live.npy')
 result={'bones':names,'idle_hash':digest(inputs/'idle.bin'),'roles':{}}
 for name in ('reload','reload_empty'):
  path=approved/(name+'_local.npz')
  if digest(path)!=data['files'][path.as_posix()]:raise ValueError('R9 input changed')
  clip=np.load(path)
  if names!=list(clip['names']):raise ValueError('PKM joint order')
  v=clip['keys'].astype(float)
  t=clip['seconds']
  # Both new and old box remain seated at the exit. Never ease a spare
  # towards the idle backup position before its section is hidden.
  alpha=(ramp(0.,.27,t)*ramp(9.7,9.25,t))[:,None,None]
  ids=[i for i,n in enumerate(names) if 12<=i<=64 or n=='WPN_root']
  a=idle[None,ids,:];b=v[:,ids]
  b[:,:,3:7]*=np.where((a[:,:,3:7]*b[:,:,3:7]).sum(-1,keepdims=True)<0,-1.,1.)
  local=a+(b-a)*alpha
  for j in ('lowerarm_l','lowerarm_r','hand_l','hand_r'):
   i=ids.index(names.index(j))
   local[:,i,:3]*=np.linalg.norm(rest[names.index(j),:3])/np.linalg.norm(local[:,i,:3],axis=1,keepdims=True)
  v[:,ids]=local
  v[:,:,7:]=rest[None,:,7:]
  q=v[:,:,3:7]
  q/=np.linalg.norm(q,axis=-1,keepdims=True)
  q[1:]*=np.cumprod(np.where((q[:-1]*q[1:]).sum(-1,keepdims=True)<0,-1.,1.),axis=0)
  dest=work/(name+'.bin');v.astype('<f4').tofile(dest)
  result['roles'][name]=dict(source=path.as_posix(),sha256=digest(path),motion=digest(dest),frames=len(t))
 (work/'tracks.json').write_text(json.dumps(result,indent=2),encoding='utf8')
if __name__=='__main__':export()
