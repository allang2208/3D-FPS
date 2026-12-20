from registration import *
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
def components(p,t):
    v,j=np.unique(p.round(4),axis=0,return_inverse=True)
    F=j.ravel()[t];a,b,c=F.T;I=np.r_[a,b,c];J=np.r_[b,c,a]
    n,g=connected_components(coo_matrix((np.ones(len(I)),(I,J)),shape=(len(v),len(v))),directed=False)
    return g[j.ravel()]
if __name__=='__main__':
    for n in sorted(small):
        p,t=raw(work/n/'grip.bin');g=components(p,t)
        print(n,len(set(g)))
        for j in np.argsort(-np.bincount(g))[:5]:
            v=p[g==j]
            print(len(v),v.min(0).round(1),v.max(0).round(1))
