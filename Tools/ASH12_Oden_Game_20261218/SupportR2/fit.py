"""Fit actual skinned finger pads and palm to each hand stop; never change phalanx lengths."""
from study import *
from support_fit import raster
from scipy.ndimage import distance_transform_edt, binary_closing,gaussian_filter,map_coordinates
from scipy.optimize import least_squares
class Collision:
    def __init__(self,v,fam):
        self.step=.085
        self.low=np.array([-11.5,16.,-29.])
        dims=(220,339,306)
        occ=np.zeros(dims,bool)
        t=triangles(v,fam)
        keep=np.all((t.max(1)>self.low)&(t.min(1)<self.low+np.array(dims)*self.step),axis=1)
        raster(np.ascontiguousarray((t[keep]-self.low)/self.step),occ)
        occ=np.maximum.accumulate(occ,axis=0)&np.maximum.accumulate(occ[::-1],axis=0)[::-1]
        occ=binary_closing(occ,iterations=2)
        sdf=distance_transform_edt(~occ)-distance_transform_edt(occ)
        self.field=gaussian_filter(((sdf-.5*np.sign(sdf))*self.step).astype('f'),.7)
    def __call__(self,p):
        return map_coordinates(self.field,((p-self.low)/self.step).T,order=1,mode='nearest',output=np.float64)
def compute(v,fam):
    base=refpose(v,fam)
    guard=Collision(v,fam)
    grp=m.wts.argmax(1)
    ids=np.where(np.isin(grp,[H]+F))[0]
    wts=m.wts[ids]; ref=m.ref[ids]
    def skin(pose):
        q=(wts@((pose@rest_i)[:,:3].reshape(-1,12))).reshape(-1,3,4)
        return m.mv(q[:,:,:3],ref)+q[:,:,3]
    regions={}
    for name in FINGERS:
        for k in ['02','03']:
            key=name+'_'+k
            regions[key]=np.where(grp[ids]==m.bidx[key+'_l'])[0]
    palm=np.where(np.isin(grp[ids],[H]+[m.bidx[key+'_metacarpal_l'] for key in ['index','middle','ring','pinky']]))[0]
    regions['palm']=palm
    def stats(pose):
        d=guard(skin(pose))*10.
        return dict(pads={k:round(float(np.sort(d[i])[:6].mean()),3) for k,i in regions.items()},
                    depth=round(float(max(0.,-d.min())),3),beyond1=int((d<-1.).sum()))
    b=stats(base)
    print(v,fam,'old',b,flush=True)
    lim=np.array([.85,1.1,1.4,11.,10.,13.]+[15.,20.,17.,8.]*5)
    # Reach the object with the palm before closing fingers. Do not force
    # the little finger onto the short handstop or command a tip through a rail.
    def fun(x):
        p=skin(change(base,x))
        d=guard(p)
        pad=np.array([np.sort(d[i])[:6].mean() for k,i in regions.items() if not (fam in ('angled','prism') and k.startswith('pinky'))])
        return np.r_[np.minimum(d-.032,0.)*2.0,np.maximum(pad-.065,0.)*1.35,x/lim*.34]
    x=np.zeros(26)
    if fam=='vertical' or fam=='tactical_vertical':x[2]=-.5
    if fam=='base':lim[:6]=[.38,.6,.45,5.,4.,6.]
    res=least_squares(fun,x,bounds=(-lim,lim),diff_step=.00035,ftol=.00035,xtol=.00035,max_nfev=48)
    after=stats(change(base,res.x))
    print(v,fam,'new',after,np.round(res.x[:6],2),flush=True)
    (W/(v+'_'+fam+'.json')).write_text(json.dumps(dict(before=b,after=after,x=res.x.tolist()),indent=2),'utf8')
if __name__=='__main__':
    for v in sys.argv[1:] or variants:
        for fam in families:compute(v,fam)
