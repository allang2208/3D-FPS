from matrix import *
def expanded(k,phase='author',extra='full_author_after',dest='expanded_counts'):
    d=D/dest;d.mkdir(exist_ok=True)
    hits=np.load(D/(phase+'_counts')/(k+'.npy'))
    residual=np.load(D/(extra+'_counts')/(k+'.npy'))
    if residual.sum():
        v=linked(k,k,phase)
        wt=v.weld[v.face[:,:3]]
        bad=wt[residual[v.faceid]>0]
        hit=np.isin(wt,np.unique(bad)).any(1)
        hits[v.faceid[hit]]+=1
    np.save(d/(k+'.npy'),hits)
if __name__=='__main__':
    for k in (sys.argv[1:]or group('main')):expanded(k)
