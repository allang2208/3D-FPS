"""Solve V9 support-hand contacts against the ASH-12 rail-space render triangles."""
from pathlib import Path
import os, sys, json
os.environ["OPENBLAS_NUM_THREADS"]="1"
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=ROOT/'Work'/HERE.name
sys.path.insert(0,str(HERE.parent/'ASH12_Oden_GMod_20261218'))
import motion as m
import numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt, map_coordinates, binary_closing
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as R
from numba import njit
SOURCE=Path(os.environ.get('ODEN_R1','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12_Oden_20261218/R1/Animation'))
FINGERS=['thumb','index','middle','ring','pinky']
H=m.bidx['hand_l']
F=[m.bidx[n] for n in m.bones if n.endswith('_l') and n.split('_')[0] in FINGERS]
rest_i=np.linalg.inv(m.bind)
def take(v,k):
    return np.load(SOURCE/v/'Poses'/(k+'.npz'))
@njit(cache=True)
def raster(tris,occ):
    # Dense area samples, including the long faces between edge loops.
    for tri in tris:
        a,b,c=tri
        steps=int(max(np.linalg.norm(a-b),np.linalg.norm(c-b),np.linalg.norm(c-a))*1.7)+1
        for i in range(steps+1):
            for j in range(steps+1-i):
                x,y,z=[int(round(a[d]+(b[d]-a[d])*i/steps+(c[d]-a[d])*j/steps)) for d in range(3)]
                if 0<=x<occ.shape[0] and 0<=y<occ.shape[1] and 0<=z<occ.shape[2]:occ[x,y,z]=True
class Guard:
    def __init__(self,var):
        desc=json.loads((m.WORK/'mesh.json').read_text('utf8'))
        a=np.load(m.WORK/'body.npz')
        tris=np.vstack([a[str(i)][:,:3] for i,(v,n,b,ma,cap) in enumerate(desc) if v==var and b=='WPN_root' and not ma.startswith('Ink')]).reshape(-1,3,3)
        self.low=np.array([-8.,15.,-25.])
        self.step=.08
        shape=(201,390,290)
        keep=np.all((tris.max(1)>self.low)&(tris.min(1)<self.low+np.array(shape)*self.step),axis=1)
        occ=np.zeros(shape,dtype=bool)
        raster(np.ascontiguousarray((tris[keep]-self.low)/self.step),occ)
        # Close the receiver across X. Ignore decorative recesses too narrow for a finger.
        occ=np.maximum.accumulate(occ,axis=0)&np.maximum.accumulate(occ[::-1],axis=0)[::-1]
        occ=binary_closing(occ,iterations=2)
        field=(distance_transform_edt(~occ)-distance_transform_edt(occ))
        field=(field-.5*np.sign(field))*self.step
        self.field=gaussian_filter(field.astype('f'),sigma=.85)
    def __call__(self,p):
        return map_coordinates(self.field,((p-self.low)/self.step).T,order=1,mode='nearest',output=np.float64)
def change(base,x):
    out=base.copy()
    # Common palm motion about the center of the knuckles.
    origin=base[H,:3,3]*.48+base[m.bidx['middle_01_l'],:3,3]*.52
    r=R.from_rotvec(np.deg2rad(x[3:6])).as_matrix()
    sel=[H]+F
    out[sel]=m.mat(r,origin+x[:3]-r@origin)@base[sel]
    for j,digit in enumerate(FINGERS):
        jids=m.chain_ids(digit,'l')
        angles=x[6+j*4:10+j*4]
        for i,bn in enumerate(jids):
            anchor=out[bn]
            rot=anchor[:3,:3]@R.from_rotvec(np.deg2rad([angles[3] if i==0 else 0.,0.,angles[i]])).as_matrix()@anchor[:3,:3].T
            out[jids[i:]]=m.mat(rot,anchor[:3,3]-rot@anchor[:3,3])@out[jids[i:]]
    return out
def fit(v):
    guard=Guard(v)
    raw=take(v,'idle')
    base=np.linalg.inv(raw['actors'][0,0].astype('d'))@raw['bones'][0].astype('d')
    dom=m.wts.argmax(1)
    chosen=np.isin(dom,[H]+F)
    # Skinning uses actual V9 vertex weights, not joint centers.
    indices=np.where(chosen)[0]
    ref=m.ref[indices];wts=m.wts[indices]
    def skin(pose):
        q=(wts@((pose@rest_i)[:,:3].reshape(-1,12))).reshape(-1,3,4)
        return m.mv(q[:,:,:3],ref)+q[:,:,3]
    first=skin(base)
    groups={}
    for digit in FINGERS:
        for segment in ('02','03'):
            name=f'{digit}_{segment}_l'
            groups[name]=np.where(dom[indices]==m.bidx[name])[0]
    for d in ['middle','pinky','index']:
        groups['palm_'+d]=np.where(dom[indices]==m.bidx[d+'_metacarpal_l'])[0]
    groups['thenar']=np.where((dom[indices]==H)&(first[:,1]>base[H,1,3]+2.0))[0]
    groups={k:g for k,g in groups.items() if len(g)>3}
    def stats(p):
        d=guard(p)
        return dict(gap_mm={k:round(float(np.sort(d[g])[:5].mean()*10),2) for k,g in groups.items()},max_depth_mm=round(float(-d.min()*10),2),inside_1mm=int((d<-.1).sum()))
    before=stats(first)
    print(v,len(indices),'before',before,flush=True)
    x0=np.zeros(26)
    x0[:3]={'OT':[-.15,-.45,1.75],'EX':[.05,.45,.6],'RL':[.05,0.,1.25]}[v]
    lim=np.array([1.8,2.5,3.9,18,18,20]+[29,29,23,16]*5,dtype=float)
    def fun(x):
        pos=skin(change(base,x))
        d=guard(pos)
        gaps=np.array([np.sort(d[ids])[:5].mean() for ids in groups.values()])
        # Let pads kiss the surface; penalize deep contacts more strongly.
        prior=(x/lim)*.38
        return np.r_[np.minimum(d-.018,0.)*1.7, np.maximum(gaps-.025,0.)*2.7,prior]
    x1=x0.copy()
    x1[:6]=[-.5,1.8,.15,-10.,-6.,-10.]
    x2=x0.copy()
    x2[:6]=[-.7,2.3,-.5,6.,-15.,-5.]
    seeds=[x0,x1,x2] if v=='EX' else [x0]
    res=min([least_squares(fun,x,bounds=(-lim,lim),diff_step=.00025,ftol=.0002,xtol=.0002,max_nfev=65) for x in seeds],key=lambda r:r.cost)
    after=stats(skin(change(base,res.x)))
    print(v,'after',after, np.round(res.x,2),flush=True)
    (OUT/(v+'_fit.json')).write_text(json.dumps(dict(correction=res.x.tolist(),before=before,after=after),indent=2),'utf8')
if __name__=='__main__':


    for v in sys.argv[1:] or ['OT','EX','RL']:fit(v)
