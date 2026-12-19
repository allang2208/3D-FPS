from contact import *
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix,diags
from scipy.ndimage import gaussian_filter1d
from math import sqrt
def smooth(u):u=np.clip(u,0.,1.);return u*u*(3-2*u)
def win(t,a,b,c,d):return smooth((t-a)/(b-a))*smooth((d-t)/(d-c))
e0=np.concatenate((faces[:,0],faces[:,1],faces[:,2]));e1=np.concatenate((faces[:,1],faces[:,2],faces[:,0]))
G=coo_matrix((np.ones(len(e0),'f'),(e0,e1)),shape=(V,V)).tocsr()
G=(G+G.T);G.data[:]=1.
W=diags(1/np.maximum(1,G.sum(axis=1).A1))@G
def spread(x,n=5):
    x=x.copy()
    for _ in range(n):x=x*.33+.67*(W@x)
    return x
def body_shift(p,ids,offset,mask):
    for f,d in zip(ids,offset):
        if np.max(abs(d))>.00001:p[f]+=mask[:,None]*d
wristmix=spread(np.sum(weights[:,[2]+list(range(7,26))],axis=1)+.68*weights[:,3]+.19*weights[:,4],18)
def anchors(p,mx):
    centers=np.load(w/'srccenters.npy')
    freearm=np.flatnonzero(side==0)
    # Use the existing tucked pose before the first reveal, then hand off to the original exit.
    e=index('AW5_draw_first');ids=getframes(e)[:23]
    local=transform(p[ids[-1]],invert(mx[ids[-1],0]))
    for j,i in enumerate(ids):
        k=smooth((j-11)/11)
        p[i]=(p[i]+(transform(local,mx[i,0])-p[i])*(1-k)*wristmix[:,None])
    # The opening pose is outside the frustum. Use the preceding coherent wrist segment
    # and the same offstage change of basis for shoulder, elbow, hand and fingertips.
    j=ids[13]
    for f in ids[:13]:
        p[f,freearm]=transform(p[j,freearm],mx[f,0]@invert(mx[j,0]))
    for e in cuts:
        ids=getframes(e);n=len(ids)
        if e['mode']=='inspection':
            hidden=ids[(centers[ids,2,2]<-32.)&(np.arange(n)>.45*n)]
            first,last=hidden[0],hidden[-1]
            # During the offstage inspection hold, interpolate between the two anatomically
            # coherent edge poses. Do not retain the over-rotated intermediate arm.
            a,b=p[first,freearm].copy(),p[last+1,freearm].copy()
            for i in range(first+1,last+1):
                u=(i-first)/(last+1-first)
                k=smooth(u)
                p[i,freearm]=a+(b-a)*k+np.sin(np.pi*u)*np.array([-1.1,0,-1.8])*wristmix[freearm,None]
        if e['mode']=='exchange':
            times={ev['key']:ev['frame']-1 for ev in e['events']}
            # Keep both V9 fingertips and thumb in contact through the last visible carry frame.
            u=np.arange(n)-times['seat']
            dz=mx[ids,4,:3,:3]@unit(np.array([0,.237,.971]))
            amp=win(u,-6.,-1.,1.,7.)*(1.43-.185*('xmag' in e['id'])-.27*('lrg' in e['id']))
            body_shift(p,ids,dz*amp[:,None],wristmix)
            # Smooth camera reframing so the lower edge of the carry remains visible.
            pitch=-3.6*win(np.arange(n),times['release']-12,times['incoming']+2,times['seat']+2,times['grip_return'])
            mx[ids,5,:3,:3]=mx[ids,5,:3,:3]@Rotation.from_euler('x',pitch[:,None],degrees=True).as_matrix()
        if e['mode']=='inspection':
            u=np.arange(n)/max(1,n-1);split=(.502 if 'empty' in e['id'] else .414)
            pitch=-3.45*win(u,.035,split*.36,split*.65,split)
            mx[ids,5,:3,:3]=mx[ids,5,:3,:3]@Rotation.from_euler('x',pitch[:,None],degrees=True).as_matrix()
    # Resolve excessive wrist bend by moving the forearm path, retaining palm placement.
    anchors=(weights**3);anchors/=anchors.sum(0,keepdims=True)
    for start in (0,26):
        nearby=spread(.98*weights[:,start+4]+.59*weights[:,start+1]+.31*weights[:,start+6]+.14*weights[:,start+3],20)
        mask=weights[:,start+2]+weights[:,start+7:start+26].sum(1)
        nearby*=1.-mask
        for repeat in range(2):
            data=np.concatenate([anchors[:,start+np.array([2,3,4,12])].T@p[j:j+128] for j in range(0,N,128)])
            a,b,c,h=np.moveaxis(data,1,0);fwd=unit(b-c);v=unit(h-.66*a-.34*b)
            angle=np.arccos((v*fwd).sum(1).clip(-1,1))
            target=np.maximum(0,angle-.72)
            offset=unit(v-fwd*np.sum(v*fwd,axis=1)[:,None])*(-np.minimum(.36,target*.78)*norm(b-c))[:,None]
            body_shift(p,np.arange(N),offset,nearby)
    print('wrists solved',time.time()-begin,flush=True)
@njit(cache=True,parallel=True)
def correct(p,sd,tr,g,o,h,indptr,indices,margin,rounds):
    for f in prange(len(p)):
        m=tr[f]
        if abs(m[0,0])+abs(m[0,1])+abs(m[0,2])>32:continue
        n=len(sd)
        gap=np.zeros((n,3),np.float32)
        scan=np.empty(n,np.int32);cnt=0
        for k in range(n):
            x,y,z=locate(p[f,k,0],p[f,k,1],p[f,k,2],m,o,h)
            if x<1 or x>g.shape[0]-2 or y<1 or y>g.shape[1]-2 or z<1 or z>g.shape[2]-2: continue
            if get(g,x,y,z)<.43:scan[cnt]=k;cnt+=1
        if cnt==0:continue
        work=np.empty(n,np.int32);flag=np.zeros(n,np.uint8)
        prev=np.empty_like(gap)
        for it in range(rounds):
            seen=0
            for idx in range(cnt):
                k=scan[idx]
                x,y,z=locate(p[f,k,0],p[f,k,1],p[f,k,2],m,o,h)
                if x<1 or x>=g.shape[0]-2 or y<1 or y>=g.shape[1]-2 or z<1 or z>=g.shape[2]-2:continue
                depth=margin-get(g,x,y,z)
                if depth<=.00075:continue
                dx=get(g,x+.7,y,z)-get(g,x-.7,y,z)
                dy=get(g,x,y+.7,z)-get(g,x,y-.7,z)
                dz=get(g,x,y,z+.7)-get(g,x,y,z-.7)
                length=sqrt(dx*dx+dy*dy+dz*dz)
                if length<1.e-7:continue
                amp=min(depth,.42)/length
                work[seen]=k;seen+=1;flag[k]=1
                for a in range(3):gap[k,a]=(dx*m[0,a]+dy*m[1,a]+dz*m[2,a])*amp
            if not seen:break
            region=seen
            for it2 in range(4 if it<rounds-2 else 0):
                prevsize=region
                for j in range(prevsize):
                    k=work[j]
                    for k2 in range(indptr[k],indptr[k+1]):
                        q=indices[k2]
                        if flag[q]==0:
                            work[region]=q;region+=1;flag[q]=1
                for j in range(region):
                    k=work[j]
                    for a in range(3):
                        acc=0.
                        for k2 in range(indptr[k],indptr[k+1]):acc+=gap[indices[k2],a]
                        val=acc/max(1,indptr[k+1]-indptr[k])
                        prev[k,a]=.41*gap[k,a]+.59*val
                for j in range(region):
                    k=work[j]
                    for a in range(3):
                        gap[k,a]=.37*gap[k,a]+.63*prev[k,a] if j<seen else prev[k,a]
            for j in range(region):
                k=work[j];flag[k]=0
                for a in range(3):
                    p[f,k,a]+=gap[k,a]*1.025
                    gap[k,a]=0.
def fit(p,mx):
    grids=list(fields(mx))
    for i in [0,3,4,0,3,4,0]:
        correct(p,side,*grids[i],G.indptr,G.indices,.04 if i==0 else .037,7)
        print('contact',i,round(time.time()-begin,2),flush=True)
    # Solve the union at narrow seams instead of repeatedly pushing a fingertip
    # between two shells with conflicting normal directions.
    for repeat in range(3):
        used=False
        for i in [3,4,0]:
            d=report(p,side,*grids[i])
            ids=np.where(np.min(d[:,:,0],axis=1)<.009)[0]
            if not len(ids): continue
            used=True
            tr,g,o,h=grids[i]
            # A continuous outward direction follows the enclosing silhouette.
            local=transform(p[ids],invert(mx[ids,0]))
            for frame,f in enumerate(ids):
                for s in range(2):
                    if d[f,s,0]>=.009: continue
                    k=int(d[f,s,1])
                    delta=local[frame]-local[frame,k]
                    radius=norm(delta)
                    shift=mx[f,0,:3,:3]@unit(np.array([.38,.64,-.72]) if s==0 else np.array([.45,.65,-.15]))
                    p[f]+=np.exp(-radius[:,None]**2/.63)*(.138+.04*repeat)*shift*(side[:,None]==s)
        if not used:break
if __name__=='__main__':
    begin=time.time()
    p=np.lib.format.open_memmap(w/'clean.npy',mode='w+',dtype='f',shape=xyz.shape)
    p[:]=xyz;mx=mats.copy()
    anchors(p,mx)
    fit(p,mx)
    np.save(w/'mx.npy',mx);p.flush()
    assess(p,'new',mx);print('done',time.time()-begin,flush=True)
