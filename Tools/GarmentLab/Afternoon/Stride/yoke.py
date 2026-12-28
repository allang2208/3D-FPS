"""Keep the native corrective pair on the pelvis gusset, including the two smallest influences."""
import numpy as np
def patch(body):
    v=body['v'];n=body['n'];t=body['t'];w=body['w']
    subset=np.vstack([t[r[1]//3:r[1]//3+r[2]] for r in body['sec'] if r[0] in (8,9,10,12,14)])
    z=v[:,2];region=(z>70.)&(z<96.)
    ids=np.unique(subset[region[subset].any(1)])
    dense=np.zeros((len(v),int(w['b'].max())+1),dtype='f')
    dense[w['v'],w['b']]=w['w']
    index=np.argsort(-dense[ids],axis=1)[:,:8]
    wt=np.take_along_axis(dense[ids],index,axis=1)
    wt/=np.maximum(wt.sum(1,keepdims=True),1.e-9)
    return v[ids]+.16*n[ids],np.stack([index,wt],axis=-1)
