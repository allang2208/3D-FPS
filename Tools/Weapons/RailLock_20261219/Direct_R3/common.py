from pathlib import Path
import numpy as np,sys,json
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
src,w,batch,art,review=map(lambda x:Path(x).resolve(),args[:5])
tags={'laser':'RL','blessed_laser':'BL','flashlight':'FL'}
def raw(path):
    with path.open('rb') as h:
        n,t=np.fromfile(h,'<i4',2);v=np.fromfile(h,'<f4',n*3).reshape(-1,3).astype('d')
        return v*[1.,-1.,1.],np.fromfile(h,'<u4',t).reshape(-1,3)
def rotation(folder):
    if 'hk416' not in folder.name:return np.eye(3)
    theta=np.deg2rad(5.)
    c,s=np.cos(theta),np.sin(theta)
    return np.array([[c,0,s],[0,1,0],[-s,0,c]])
def part(folder,kind):
    v,t=raw(folder/(kind+'.bin'))
    return v@rotation(folder).T,t
def name(folder):
    fam,s=folder.name[3:].split('__')
    return ('M4' if fam=='m4a1' else fam.upper())+'_'+s
def body_files():return sorted((batch.parent/'Wrap_R2/Inputs').glob('ue_*'))
def get(p):
    d=np.load(p);return d['p'],d['f']
def clip(v,f,lo,hi):
    xyz=v[f];sub=f[((xyz.min(1)<=hi)&(xyz.max(1)>=lo)).all(1)]
    ix,rev=np.unique(sub.ravel(),return_inverse=True)
    return v[ix],rev.reshape(-1,3)
donors={'RL':'RL01_R4/Meshes/SM_RL01_QBZ191_argent_1','BL':'BL01_R3/Meshes/SM_BL01_QBZ191_argent_1','FL':'DualFit20261008/A762/SM_flashlight_1'}
def sense(st):
    return np.array([1,-1,-1] if st.startswith('HK416') else [1,1,1])
def fixture(path):
    with path.open('rb') as h:
        nv,ni=np.fromfile(h,'<i4',2)
        p=np.fromfile(h,'<f4',nv*3).reshape(-1,3).astype('d');t=np.fromfile(h,'<i4',ni).reshape(-1,3)
        ids=np.fromfile(h,'<i4')
        return p,t,ids
