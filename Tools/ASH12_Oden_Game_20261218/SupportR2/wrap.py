"""Refine rail space using the actual Ash12 skin and weighted wrist underlap."""
from fit import Collision
from skin import *
from scipy.optimize import least_squares
def compute(v,fam):
    base=refpose(v,fam)
    guard=Collision(v,fam)
    ids,wts,skin=skin_data()
    dom=wts.argmax(1)
    regions={}
    for name in FINGERS:
        for k in ['02','03']:
            key=name+'_'+k
            regions[key]=np.where(dom==m.bidx[key+'_l'])[0]
    palm=np.where(np.isin(dom,[H]+[m.bidx[key+'_metacarpal_l'] for key in ['index','middle','ring','pinky']]))[0]
    regions['palm']=palm
    def stats(pose):
        d=guard(skin(pose))*10.
        return dict(pads={k:round(float(np.sort(d[i])[:6].mean()),3) for k,i in regions.items()},
                    depth=round(float(max(0.,-d.min())),3),beyond1=int((d<-1.).sum()))
    b=stats(base)
    print(v,fam,'old',b,flush=True)
    lim=np.array([3.,3.5,3.5,29.,28.,39.]+[35.,42.,35.,18.]*5)
    # Reach the object with the palm before closing fingers. Do not force
    # the little finger onto the short handstop or command a tip through a rail.
    def fun(x):
        p=skin(change(base,x))
        d=guard(p)
        pad=np.array([np.sort(d[i])[:6].mean() for k,i in regions.items() if k!='pinky_03'])
        return np.r_[np.minimum(d-.075,0.)*4.,np.maximum(pad-.065,0.)*1.45,x/lim*.38]
    seed=W/('live_OT_'+fam+'.json')
    if (W/('live_'+v+'_'+fam+'.json')).exists():seed=W/('live_'+v+'_'+fam+'.json')
    x=np.array(json.loads(seed.read_text())['x'])
    if fam=='base':lim[:6]=[.70,.95,.85,7.,7.,8.]
    seeds=[x,np.zeros_like(x),x.copy()]
    seeds[2][:6]=[-.5,1.4,0.,-10.,-14.,11.]
    res=min([least_squares(fun,np.clip(z,-lim,lim),bounds=(-lim,lim),diff_step=.0003,ftol=.0005,xtol=.0004,max_nfev=65) for z in seeds],key=lambda a:a.cost)
    after=stats(change(base,res.x))
    print(v,fam,'new',after,np.round(res.x[:6],2),flush=True)
    (W/('wrap_'+v+'_'+fam+'.json')).write_text(json.dumps(dict(before=b,after=after,x=res.x.tolist()),indent=2),'utf8')
if __name__=='__main__':
    import concurrent.futures
    todo=[(v,'angled') for v in variants]
    if len(sys.argv)>1:todo=[tuple(k.split(':')) for k in sys.argv[1:]]
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as pool:
        for future in [pool.submit(compute,v,f) for v,f in todo]:future.result()
