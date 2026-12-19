from base12 import *
root11=root12
from depth import depth,triR,idsL,crosscheck
def summarize(label):
    a=np.load(root11/(label+'.npz'));p=a['p'];m=a['m'];b=a['bones']
    r=np.load(root11/(label+'_pairs.npz'))
    flags,h=r['mask'],r['hits'];gap=np.minimum(r['gap'],r['clear'])
    for k in range(15):
        ids=np.where(h[:,k])[0]
        if not len(ids):continue
        for g in np.split(ids,np.where(np.diff(ids)>2)[0]+1)[:8]:
            i=g[np.argmax(h[g,k])];flag=1 if k==0 else 2 if k<3 else 4<<((k-3)//2)
            idx=flags[i]&flag>0;print(k,int(g[0]),int(g[-1]),i,h[i,k],[bones[x] for x in np.where(wts[idx].sum(0)>.95)[0]][:6],xform(p[i,idx],inv(m[i,0])).mean(0).round(1))
    print('gap',gap[178:231:2].round(3))
    ids=np.flatnonzero(h[:,0])
    if len(ids):
        h2=depth(p,triR,idsL,ids,crosscheck(p[ids],triR,idsL));j=ids[h2[:,0].argmax()]
        print('mutual',j,h2[:,0].max()*10)
if __name__=='__main__':summarize(sys.argv[1])
