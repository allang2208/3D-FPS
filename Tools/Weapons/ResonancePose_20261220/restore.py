from pose_data import *
from scipy.ndimage import gaussian_filter, map_coordinates, binary_closing,distance_transform_edt
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
import numba
@numba.njit
def raster(a,q):
    for tri in a:
        u,v,r=tri
        l=int(max(np.linalg.norm(v-u),np.linalg.norm(r-u),np.linalg.norm(v-r))*1.6)+1
        for i in range(l+1):
            for j in range(l+1-i):
                x,y,z=[int(round(u[d]+(v[d]-u[d])*i/l+(r[d]-u[d])*j/l)) for d in range(3)]
                q[x,y,z]=True
def field(p,f,step=.64):
    lo=p.min(0)-[12,10,10];hi=p.max(0)+[12,10,10]
    occ=np.zeros(np.ceil((hi-lo)/step).astype(int),bool)
    raster(np.ascontiguousarray((p[f]-lo)/step),occ)
    occ=np.maximum.accumulate(occ,axis=0)&np.maximum.accumulate(occ[::-1],axis=0)[::-1]
    occ=binary_closing(occ,iterations=1)
    d=distance_transform_edt(~occ)-distance_transform_edt(occ)
    return gaussian_filter(((d-.5*np.sign(d))*step).astype('f'),.72),lo,step
def solve(guard,X,init=(0,0,0),margin=.84):
    grid,lo,step=guard
    c=X.mean(0)
    def M(x):return Rotation.from_rotvec(x[3:]*np.pi/180.).as_matrix()
    def pose(x,p):return (p-c)@M(x).T+c+x[:3]
    def measure(x):
        Y=pose(x,X)
        d=map_coordinates(grid,((Y-lo)/step).T,order=1,mode='nearest',output=np.float64)
        return np.r_[np.minimum(d-margin,0.),.42*x[:3],x[3:]*.56]
    best=least_squares(measure,np.r_[init,0.,0.,0.],bounds=(-32.,32.),ftol=.00002,xtol=.00005,max_nfev=80,diff_step=.00004)
    x=best.x
    return M(x),c+x[:3]-M(x)@c,x,round(best.cost,2)
def ash():
    batch=Path('F:/FPSGAMEData/ArtProduction/ASH12DirectFit_20261219/Game_R3')
    loc=json.loads((batch/'placements.json').read_text('utf8'))
    p,f=raw(batch/'Game/ue_ash12__0_1/angled_foregrip1.bin')
    gp=p*[1,-1,1]+loc['ASH12_0_1_RL']['offset_mm']
    guard=field(gp,f)
    arms=[];pts=[]
    for k in ('gloves','skin'):
        a=np.load(work/f'ASH_0_r1_{k}.npz');p=a['p'];t=a['f'];arms.append((p,t,k))
        pts.append(p[np.unique(t)]);pts.append(p[t[::3]].mean(1))
    X=np.vstack(pts)
    for j,seed in enumerate([[0,0,0],[12,0,-4],[0,-9,-3],[5,-10,5]]):
        R,v,x,cost=solve(guard,X,seed)
        print(j,cost,x,flush=True)
        for p,t,k in arms:np.savez(work/f'ASH_0_fit{j}_{k}.npz',p=p@R.T+v,f=t,params=x,R=R,v=v)
if __name__=='__main__':ash()
