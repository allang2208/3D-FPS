"""Resolve sub-millimetre pad and edge residuals; solve the first part of the finger release."""
from contact import *
from concurrent.futures import ProcessPoolExecutor
face=m.faces[(m.wts[:,5:25].sum(1)>.58)[m.faces].all(1)]
i=np.zeros(len(m.ref),int);i[use]=np.arange(len(use))
face=i[face];edges=np.unique(np.sort(np.vstack((face[:,:2],face[:,1:],face[:,[0,2]])),axis=1),axis=0)
coeff=np.vstack([co,co[edges].mean(1),co[face].mean(1)])
def run(tag):
    v,f=tag.split('_',1);path=W/'Fits'/(tag+'.json');raw=read(path)
    guard=field(v,f);p=seed(f)
    x=np.array(raw.get('seed',raw['x']));raw['seed']=x.tolist()
    def bones(x):return change(p,x)[5:25,:3].transpose(0,2,1).reshape(-1,3)
    select=coeff[guard(coeff@bones(x))<.36]
    lim=np.r_[[.29,.32,.33,4.,4.,4.],[6.,7.,7.,4.]*5]
    def fn(z):
        return np.r_[(guard(select@bones(z))-.076).clip(max=0.)*1.7,(z-x)/lim*.135]
    sol=least_squares(fn,x,bounds=(x-lim,x+lim),diff_step=.00023,ftol=.0005,xtol=.0002,max_nfev=28)
    x=sol.x;raw['x']=x.tolist()
    d=guard(coeff@bones(x))*10.
    pad=[round(float(np.sort(d[:len(dom)][dom==j])[:6].mean()),3) for j in [16,9,13,24,20]]
    raw['final']={'tip_mm':pad,'minimum_mm':float(d.min())}
    dump(path,raw)
    print(tag,d.min().round(2),pad,flush=True)
if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=3) as pool:
        for r in [pool.submit(run,tag) for tag in (sys.argv[1:] or [v+'_'+f for f in families for v in variants])]:r.result()
