import numpy as np
def interpolate(left,right,factor):
    new=left.copy()
    for ij in np.ndindex(factor.shape):
        f=factor[ij]
        if f<.0001:continue
        weights={}
        for src,k in ((left,1-f),(right,f)):
            for b,v in src[ij]:
                if v>0:weights[int(b)]=weights.get(int(b),0)+k*v
        row=sorted(weights.items(),key=lambda v:-v[1])[:6]
        new[ij]=0
        new[ij][:len(row)]=row
        new[ij][:,1]/=new[ij][:,1].sum()
    return new
