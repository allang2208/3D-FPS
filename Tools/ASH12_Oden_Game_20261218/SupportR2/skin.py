from study import *
import gzip
from functools import lru_cache
@lru_cache(maxsize=6)
def meshdata(kind):
    data=json.load(gzip.open(W/(kind+'.json.gz')))
    rest=np.array([data['rest'][b] for b in m.bones])
    # World-space cm. Normalize away the root scale after reading the bind.
    ref=m.mat(m.mats(rest[:,3:7]),rest[:,:3])
    p=np.array(data['positions'])
    wts=np.zeros((len(p),len(m.bones)))
    for i,row in enumerate(data['weights']):
        for name,weight in row.items():
            if name in m.bidx:wts[i,m.bidx[name]]=weight
    return p,wts,ref,np.array(data['triangles'],dtype='i'),np.array(data['triangle_materials'])
def skin_data(kind='skin'):
    p,w,ref,faces,ma=meshdata(kind)
    ids=np.where(np.isin(w.argmax(1),[H]+F))[0]
    wt=w[ids].copy();wt/=wt.sum(1,keepdims=True)
    rel=m.mat(R_CONV_T)@F_FLIP@m.inv(ref)
    def project(pose):
        q=(wt@((pose@rel)[:,:3].reshape(-1,12))).reshape(-1,3,4)
        return m.mv(q[:,:,:3],p[ids])+q[:,:,3]
    return ids,wt,project
if __name__=='__main__':
    from scipy.spatial import cKDTree
    for fam in families:
        p=refpose('OT',fam)
        ids,wt,project=skin_data()
        a=project(p);b=m.deform(p[None])[0]
        dist=cKDTree(b).query(a)[0]
        print(fam,np.round(np.percentile(dist,[25,50,75,95,100])*10,2),len(a))
