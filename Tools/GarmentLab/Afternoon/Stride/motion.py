"""Reconstruct full pose tracks as component matrices relative to the original body bind."""
import os,sys,json,hashlib
import numpy as np
from pathlib import Path
from scipy.spatial.transform import Rotation
a=Path(os.environ['DN_WORK'])/'Author'
assets=Path(os.environ['AF_BASE']).parent
tracks=a/'Tracks'
tracks.mkdir(parents=True,exist_ok=True)
def read(f):return json.loads(f.read_bytes())
rig=read(a/'rig.json');names=[b['name'] for b in rig['bones']]
def matrices(q):
    out=np.empty((*q.shape[:-1],4,4),dtype=np.float64)
    out[...,:3,:3]=Rotation.from_quat(q[...,3:7].reshape(-1,4)).as_matrix().reshape(*q.shape[:-1],3,3)*q[...,None,7:]
    out[...,:3,3]=q[...,:3];out[...,3,:]=[0,0,0,1]
    return out
inv=np.linalg.inv(matrices(np.array([b['tf'] for b in rig['bones']])))
def from_local(q):
    out=matrices(np.asarray(q))
    for i,b in enumerate(rig['bones']):
        if b['parent']>=0:out[:,i]=out[:,b['parent']]@out[:,i]
    return (out@inv)[:,:,:3].astype('f')
all_clips={};metadata={}
def add(key,array,source,fps=None):
    if not np.isfinite(array).all():raise ValueError(key)
    all_clips[key]=array
    metadata[key]=dict(frames=len(array),source=source,fps=fps)
if 'preset' not in sys.argv:
    manifest=read(tracks/'manifest.json')
    assert manifest['bones']==names and len(manifest['clips'])==8
    for k,clip in manifest['clips'].items():
        f=assets.parent/'Content'/(clip['asset'][6:]+'.uasset')
        if hashlib.sha256(f.read_bytes()).hexdigest()!=clip['sha256']:raise ValueError('Clip has changed '+k)
        q=np.fromfile(tracks/(k+'.bin'),dtype='<f4').reshape(clip['keys'],len(names),10)
        add(k,(matrices(q)@inv)[:,:,:3].astype('f'),clip['asset'],(clip['keys']-1)/clip['duration'])
else:
    for k,c in read(a/'motion.json')['clips'].items():
        if k in ('Death','CrouchDeath','Spin'):
            add(k,(matrices(np.array(list(c['poses'].values())))@inv)[:,:,:3].astype('f'),'archived '+str(list(c['poses'])))
folder=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PlayerJump3P20261209/Masters')
for k in ('RunStart','FallLoop','Land'):
    path=folder/('A_Jump3P_Kaitlin_'+k+'.json')
    clip=read(path)
    q=np.array([clip['tracks'][b]for b in names]).transpose(1,0,2)
    add('Jump'+k,from_local(q),path.name,clip['fps'])
dual=read(assets/'KukriDualIdleThirdPerson20261027/kaitlin-actions.json')
for k in ('Dual.Idle','Dual.Whirlwind.Start'):
    data=dual['clips'][k]
    q=np.array(data['frames'])[:,[dual['names'].index(name)for name in names]]
    add(k,from_local(q),'KukriDualIdleThirdPerson20261027/'+k,data['rate_num']/data['rate_den'])
suffix='preset' if 'preset' in sys.argv else 'all'
np.savez(tracks/(suffix+'.npz'),**all_clips)
(tracks/(suffix+'.json')).write_text(json.dumps(metadata,indent=2))
print('Tracks',[(k,len(t)) for k,t in all_clips.items()],sum(len(t) for t in all_clips.values()))
