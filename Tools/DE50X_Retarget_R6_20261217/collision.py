from contacts6 import *
from contact import locate,get
from scipy.ndimage import gaussian_filter1d
# Keep barycentric probes as well as vertices outside each visible object's envelope.
edges=np.column_stack(G.nonzero());edges=edges[edges[:,0]<edges[:,1]].astype('i')
samples=np.vstack([faces,edges[:,[0,1,1]]]).astype('i')
@njit(cache=True,parallel=True)
def skinwrap(p,tr,g,o,h,T,nface,ptr,nbr,iterations,margin):
    for f in prange(len(p)):
        mat=tr[f]
        if abs(mat[2,3])>130.:continue
        vcount=p.shape[1];q=np.empty_like(p[0])
        for j in range(vcount):
            x,y,z=locate(p[f,j,0],p[f,j,1],p[f,j,2],mat,o,h)
            q[j,0]=x;q[j,1]=y;q[j,2]=z
        ids=np.empty(len(T),np.int32);hits=0
        for j in range(len(T)):
            a,b,c=T[j]
            v0=.33333333 if j<nface else .5
            v1=v0;v2=1.-v0-v1
            x=v0*q[a,0]+v1*q[b,0]+v2*q[c,0]
            y=v0*q[a,1]+v1*q[b,1]+v2*q[c,1]
            z=v0*q[a,2]+v1*q[b,2]+v2*q[c,2]
            if x<1 or x>g.shape[0]-2 or y<1 or y>g.shape[1]-2 or z<1 or z>g.shape[2]-2:continue
            if get(g,x,y,z)<.388:ids[hits]=j;hits+=1
        if not hits:continue
        delta=np.zeros_like(q);copy=np.zeros_like(q)
        mask=np.zeros(vcount,np.int32);marks=np.empty(vcount,np.int32)
        for it in range(iterations):
            active=0
            for n in range(hits):
                j=ids[n];a,b,c=T[j]
                v0=.33333333 if j<nface else .5
                v1=v0;v2=1.-v0-v1
                x=v0*q[a,0]+v1*q[b,0]+v2*q[c,0]
                y=v0*q[a,1]+v1*q[b,1]+v2*q[c,1]
                z=v0*q[a,2]+v1*q[b,2]+v2*q[c,2]
                if x<1 or x>=g.shape[0]-2 or y<1 or y>=g.shape[1]-2 or z<1 or z>=g.shape[2]-2:continue
                dep=margin-get(g,x,y,z)
                if dep<=.0007:continue
                dx=get(g,x+.84,y,z)-get(g,x-.84,y,z)
                dy=get(g,x,y+.84,z)-get(g,x,y-.84,z)
                dz=get(g,x,y,z+.84)-get(g,x,y,z-.84)
                length=max(1.e-6,(dx**2+dy**2+dz**2)**.5)
                fac=min(.31,dep)*1.12/length
                for k in (a,b,c):
                    if mask[k]==0:
                        marks[active]=k;active+=1
                    delta[k,0]+=dx*fac;delta[k,1]+=dy*fac;delta[k,2]+=dz*fac
                    mask[k]+=1
            if active==0:break
            for j in range(active):
                k=marks[j];delta[k,0]/=mask[k];delta[k,1]/=mask[k];delta[k,2]/=mask[k]
            region=active
            for rep in range(4):
                lim=region
                for j in range(lim):
                    k=marks[j]
                    for u in range(ptr[k],ptr[k+1]):
                        ix=nbr[u]
                        if mask[ix]==0:
                            mask[ix]=-1;marks[region]=ix;region+=1
                for j in range(region):
                    k=marks[j]
                    for l in range(3):
                        sm=0.
                        for u in range(ptr[k],ptr[k+1]):sm+=delta[nbr[u],l]
                        t=.255 if j<active else .83
                        copy[k,l]=(1-t)*delta[k,l]+t*sm/max(1,ptr[k+1]-ptr[k])
                for j in range(region):
                    k=marks[j]
                    for l in range(3):delta[k,l]=copy[k,l]
            for j in range(region):
                k=marks[j]
                for l in range(3):
                    q[k,l]+=delta[k,l]/h
                    p[f,k,l]+=mat[0,l]*delta[k,0]+mat[1,l]*delta[k,1]+mat[2,l]*delta[k,2]
                mask[k]=0
                for l in range(3):delta[k,l]=0.
def envelope(p,m,seq=(0,3,4),gap=.105):
    for i in seq:
        t=inv(m[:,i]).astype('f');g,o,h=grids[i]
        skinwrap(p,t,g,o,h,samples,len(faces),G.indptr,G.indices,7,gap)
def solve(p,m):
    project(p,m,.067,(0,1,2,3,4),7)
    envelope(p,m,(0,3,4,0,3,4),.103)
    project(p,m,.045,(0,3,4),4)
    envelope(p,m,(0,3,4),.088)
    return p
if __name__=='__main__':
    d=np.load(work/'FK.npz');m=d['m'];b=prep(d['bones'],m);p=deform(b)
    filter_surface(p,m)
    print('contact projection',flush=True)
    solve(p,m)
    save('pressure',p,m,b)
    print('done',flush=True)
