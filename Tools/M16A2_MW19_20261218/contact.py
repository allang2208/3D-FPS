"""Solve each M16 fore-end and underbarrel with weighted V9 pads, in cm."""
from core import *
from scipy.ndimage import map_coordinates,distance_transform_edt,binary_closing,gaussian_filter
from scipy.optimize import least_squares
from concurrent.futures import ProcessPoolExecutor
from numba import njit
@njit(cache=True)
def raster(t,g):
    for a,b,d in t:
        q=1+int(max(np.linalg.norm(a-b),np.linalg.norm(b-d),np.linalg.norm(a-d))*1.65)
        for i in range(q+1):
            for j in range(q+1-i):
                x,y,z=[int(round(a[k]+((b[k]-a[k])*i+(d[k]-a[k])*j)/q)) for k in range(3)]
                if 0<=x<g.shape[0] and 0<=y<g.shape[1] and 0<=z<g.shape[2]:g[x,y,z]=True
def field(v,f):
    step=.10;lo=np.array([-10.,17.,-8.])
    g=np.zeros((175,265,230),bool)
    t=tris(v,f)
    t=t[(t.max(1)>lo).all(1)&(t.min(1)<lo+step*np.array(g.shape)).all(1)]
    raster(np.ascontiguousarray((t-lo)/step),g)
    g=np.maximum.accumulate(g,0)&np.maximum.accumulate(g[::-1],0)[::-1]
    g=binary_closing(g,iterations=2)
    q=distance_transform_edt(~g)-distance_transform_edt(g)
    sdf=gaussian_filter(((q-.5*np.sign(q))*step).astype('f'),.62)
    return lambda p:map_coordinates(sdf,((p-lo)/step).T,order=1,mode='nearest',output=np.float64)
wt=m.wts; use=np.where(wt[:,5:25].sum(1)>.55)[0];dom=wt[use].argmax(1)
pts=mv(inv(m.bind)[None,5:25,:3,:3],m.ref[use,None])+inv(m.bind)[None,5:25,:3,3]
co=(np.concatenate([pts,np.ones((*pts.shape[:2],1))],axis=-1)*wt[use,5:25,None]).reshape(len(use),-1)
co/=wt[use,5:25].sum(1,keepdims=True)
def skin(hand):
    return co@hand[5:25,:3].transpose(0,2,1).reshape(-1,3)
def calculate(tag):
    v,f=tag.split('_',1);guard=field(v,f);base=seed(f)
    regs={d+q:np.where(dom==m.bidx[d+'_0'+q+'_l'])[0] for d in fingers for q in ['2','3']}
    regs['palm']=np.where(np.isin(dom,[5,6,10,17,21]))[0]
    def stats(x):
        d=guard(skin(change(base,x)))*10.
        return dict(minimum_mm=round(float(d.min()),3),pads={k:round(float(np.sort(d[a])[:6].mean()),3) for k,a in regs.items()})
    bound=np.r_[[2.3,2.7,2.6,21.,22.,24.],[22.,28.,22.,10.]*5]
    def err(x):
        d=guard(skin(change(base,x)))
        pads=[np.partition(d[a],6)[:6].mean() for k,a in regs.items() if not (f=='prism' and k.startswith('pinky'))]
        return np.r_[np.minimum(d-.065,0.)*2.1,np.maximum(np.array(pads)-.085,0.)*1.8,x/bound*.47]
    x=np.zeros(26)
    if f=='tactical_vertical':x[2]=-1.4
    if f=='angled':x[:3]=[0.,0.,0.]
    if f=='base':x[0]=-.25
    def solve(x):
        return least_squares(err,x,bounds=(-bound,bound),ftol=.0003,xtol=.00025,diff_step=.0003,max_nfev=40)
    r=solve(x)
    if r.cost>2.0:
        z=np.zeros(26);z[:3]=[-.9,.8,-1.1]
        r=min([r,solve(z)],key=lambda a:a.cost)
    result=dict(x=r.x.tolist(),before=stats(np.zeros(26)),after=stats(r.x),cost=r.cost)
    dump(W/'Fits'/(tag+'.json'),result)
    print(tag,round(r.cost,2),result['after'],flush=True)
if __name__=='__main__':
    (W/'Fits').mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=3) as pool:
        for job in [pool.submit(calculate,k) for k in (sys.argv[1:] or [v+'_'+f for f in families for v in variants])]: job.result()
