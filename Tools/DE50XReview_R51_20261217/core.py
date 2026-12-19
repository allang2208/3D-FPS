import sys,os,json,time
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='2'
os.environ['NUMBA_NUM_THREADS']='7'
here=Path(__file__).resolve().parent
root=here.parents[1];w=root/'Work'/here.name
sys.path.insert(0,str(w/'py'))
import numpy as np
from numba import njit,prange
from scipy.ndimage import gaussian_filter,distance_transform_edt as edt
from scipy.spatial.transform import Rotation
cuts=json.loads((w/'cuts.json').read_text(encoding='utf8'))
names=['Display','Crown','Accent','Old','New','V9']
rigsrc=root/'Work'/'DE50XMotion_R5_20261216'/'Bake'
skin=np.load(rigsrc/'skin.npz')
weights=skin['weights']
side=(weights[:,26:].sum(axis=1)>.5).astype('i')
mats=np.load(w/'poses.npy')
mesh=np.load(w/'V9.npz')
faces=mesh['vi'][mesh['tri']]
xyz=np.load(w/'hands.npy','r')
N,V=len(xyz),len(side)
def norm(x):return np.linalg.norm(x,axis=-1)
def unit(x):return x/np.maximum(norm(x)[...,None],1e-9)
def mv(r,p):return np.einsum('...ij,...j->...i',r,p)
def invert(m):
    ret=np.broadcast_to(np.eye(4,dtype='f'),m.shape).copy()
    ret[...,:3,:3]=np.linalg.inv(m[...,:3,:3])
    ret[...,:3,3]=-mv(ret[...,:3,:3],m[...,:3,3])
    return ret
def transform(p,m):
    return p@m[...,:3,:3].swapaxes(-1,-2)+m[...,:3,3][...,None,:]
def index(key):return next(e for e in cuts if e['id']==key)
def getframes(e):return np.arange(e['start']-1,e['end'])
def byframe(i):return next(e['id'] for e in cuts if e['start']<=i+1<=e['end'])
def pct(a):return np.percentile(a,[0,1,50,99,100]).round(3)
