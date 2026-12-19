from transfer import *
from contacts6 import W
from touch import crosscheck,triR,idsL
from scipy.spatial import cKDTree
def probe(name):
    if name=='idle':
        p=np.load(work/name/'evaluated.npy','r')
    else:p=np.load(work/(name+'.npz'))['p']
    hits=crosscheck(p,triR,idsL)
    a=hits.sum(1);ii=np.where(a>0)[0]
    np.savez_compressed(work/(name+'_inset.npz'),ii=ii,ids=idsL,mask=hits[ii])
    print(name,'frames',len(ii),'max points',a.max(),'at',a.argmax(),flush=True)
if __name__=='__main__':
    for n in sys.argv[1:]:probe(n)
