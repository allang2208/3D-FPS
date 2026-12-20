from pathlib import Path
import sys,numpy as np,json
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
out,w,art=map(lambda s:Path(s).resolve(),args[:3])
frames=art/'RedLaser_20261219/Game_R4/Rails'
r3=art/'RailLock_20261219/Direct_R3'
names=['factory','eclipse','rose'];cn=['原厂','蚀日','蔷薇线'];kinds=['red','gold','light']
grips=['angled_foregrip1','canted_foregrip2','prism_handstop0','tactical_vertical_foregrip3','vertical_foregrip3']
def source(i,side=1):return frames/f'ue_ash12__{i}_{side}'
def raw(f):
    with f.open('rb') as h:
        nv,ni=np.fromfile(h,'<i4',2)
        p=np.fromfile(h,'<f4',nv*3).reshape(-1,3).astype('d')
        t=np.fromfile(h,'<i4',ni).reshape(-1,3)
        return p,t
def norm(v,side=1):
    s=1 if side==1 else -1
    return np.c_[s*(31.9-v[:,1]),v[:,0],-s*v[:,2]]
def geo(i,k='receiver',s=1):
    p,f=raw(source(i,s)/(k+'.bin'));return norm(p,s),f
def unit(i,s,k):
    d=np.load(w/f'{k}_{0 if k=="light" else i}_{s}.npz')
    return norm(d['p'],s),d['f']
def crop(v,f,lo,hi):
    q=v[f];t=f[((q.max(1)>=lo)&(q.min(1)<=hi)).all(1)]
    a,j=np.unique(t.ravel(),return_inverse=True)
    return v[a],j.reshape(-1,3)
def fetch(k):
    d=np.load(w/(k+'.npz'));return d['p'],d['f']
def sense(st):return np.ones(3)
def modes(i):return ('main','other') if i!=2 else ('main','under')
def settings(i,mode):
    # Under the Roseline nose the rail is wider and deeper than the side strips.
    if mode=='top':return np.array([[0.,0.,-1.],[0.,1.,0.],[1.,0.,0.]]),np.array([.26,-15.75,34.587]),11.55,3.42
    if mode=='under':return np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]]),np.array([.35,152.,-55.2]),16.86,5.22
    sg=1 if mode=='main' else -1
    return np.diag([sg,1.,sg]),np.array([sg*[[31.94,31.42],[28.63,27.93],[28.62,27.92]][i][0 if sg==1 else 1],(55.8 if i!=2 else 47.),.69]),11.34,3.51
def rig(i,k,mode):
    if i==0:return crop(*geo(i),[-120,-152,-115],[122,231,126])
    ty='flashlight' if k=='FL' else 'laser'
    return fetch(f'{i}_{ty}'+('_skin' if mode=='under' else ''))
