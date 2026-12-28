"""Permit the immediate neighbours of residual proximal forearm faces to share load.
All travel caps, surfaces on the hand and the solver remain unchanged."""
from refine import *
targets=['76c36e674403','569bdd3723f4','e46b0564d88d']
def masks(k):
    f=k+'.npy'
    v=linked(k,k,'lod')
    h=np.load(D/'lod_mask'/f)
    cnt=np.load(D/'post_base_counts'/f)+np.load(D/'post_grip_counts'/f)
    ids=v.face[:,:3]
    fore=np.char.startswith(v.m.dom[v.ids[ids]],'lowerarm').all(1)
    t=v.weld[ids]
    mark=np.unique(t[fore&(cnt[v.faceid]>0)])
    for i in range(1,3):
        adj=np.isin(t,mark).any(1)&fore
        mark=np.unique(t[adj]);h[v.faceid[adj]]+=1
        folder=D/('fore'+str(i));folder.mkdir(exist_ok=True)
        np.save(folder/f,h)
def solve():
    groups=dict(base=load(D/'routes.json'),grip=gl.pairs())
    orig=gd.compact
    # Run the production evaluator with the same movement diagnostics as R1.
    import gzip
    start=time.time()
    with ThreadPoolExecutor(10)as pool:
        gl.pool=gd.pool=pool
        for k in targets:
            masks(k)
            old=load(D/'post'/(k+'.json'));print('old',k,metrics_of(old))
            for i in [1,2]:
                folder='fore'+str(i)
                gd.compact=lambda k,l,p,mask=None,full=False:orig(k,l,p,folder,full)
                result=dict(old=[],alias=[],overlay=[])
                for name,g in groups.items():
                    rows=[]
                    for pair,tracks in g.items():
                        if not pair.startswith(k):continue
                        rows.extend(gl.run(pair,tracks,'lod',True,None)if name=='grip'else gd.job(pair,tracks,'lod',None,96))
                    result[name]=rows
                left=metrics_of(result)
                print('fore',i,k,left,round(time.time()-start,1))
                save(D/folder/(k+'.json'),result)
                if left[0]<metrics_of(old)[0] and all(x<=y for x,y in zip(left[1:],metrics_of(old)[1:])):break
if __name__=='__main__':solve()
