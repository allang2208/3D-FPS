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

root=Path(__file__).resolve().parents[3]
old=root/'Work/ASH12TacticalReview_20261219'
r3=art/'RailLock_20261219/Direct_R3'
prior=art/'RedLaser_20261219/Game_R4/Rails'
modeltypes=['factory','eclipse','rose']
handles=['angled','canted','vertical','tactical_vertical','prism']
def ref(i,name):
    path=prior/f'ue_ash12__{i}_1'/(name+'.bin')
    p,f=raw(path)
    return np.c_[31.9+p[:,1],p[:,0],-p[:,2]],f
def profile(i,s):
    return np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]]) if i==2 and s==2 else np.diag([3.-2*s,1.,3.-2*s])
def key(i,s):return 'EX_L' if (i,s)==(1,1) else 'EX_R' if i==1 else 'RL_L' if i==2 and s==1 else None
def refmesh(i,s,tag):
    anchor=key(i,s)
    if anchor:return get(old/'RailRevision'/(anchor+'_'+tag+'.npz'))
    return get(old/('rose_under_'+tag+'.npz' if i else 'factory_'+('main_' if s==1 else 'other_')+tag+'.npz'))
def sections(i,s,tag):
    anchor=key(i,s)
    if anchor:
        h=7.55 if i==1 else 6.74
        return dict(station='ASH12',kind=tag,start=-22.32,end=22.32,half=h+.44,walls=[-3.33,-3.33],crest=0.,inset=[[c-1.74,c+1.74,-2.76] for c in (-14.28,4.76,14.28)])
    return json.loads((batch/'Inputs/trial_sections.json').read_text())[('rose_under_' if i else 'factory_'+('main_' if s==1 else 'other_'))+tag]
def write_mesh(path,v,t,no,uv):
    with path.open('wb') as h:
        h.write((json.dumps(dict(vertices=len(v),triangles=len(t),uv_sets=1))+'\n').encode())
        for part in [v.astype('f')*.1,t.astype('i'),no.astype('f'),uv.astype('f')]:part.tofile(h)
