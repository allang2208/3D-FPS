"""Move the pads from their prior contact surface onto the revised mesh, not the prop into the fingers."""
from pads9 import *
from scipy.spatial import cKDTree
coords=np.load(work/'Shell.npz')['co']
samples=coords[np.load(work/'Shell.npz')['indices']]
spaced=np.concatenate([samples[:,0],samples.mean(1)]+[(samples[:,0]*i+samples[:,1]*j+samples[:,2]*(8-i-j))/8 for i in range(9) for j in range(9-i)])
tree=cKDTree(spaced)
def cap3(x,length):
    return x*np.minimum(1,length/np.maximum(.0001,norm(x)))[:,None]
def pads(n,a):
    b=a['bones'];m=a['m'];p=a['p'];t=np.arange(len(m))
    if n=='inspect':windows=[(3,114,146,388,427,[0,1,2,3])]
    if n=='reload':windows=[(4,44,67,180,207,[1,2,3]),(3,103,122,236,261,[0,1])]
    if n=='empty':windows=[(3,90,107,163,181,[0,1,2,3])]
    for mag,start,lo,hi,end,who in windows:
        ids=np.arange(start,end+1)
        env=smooth(start,lo,ids)*smooth(end,hi,ids)
        for f in who:
            selector=parts[f]
            local=xform(p[ids][:,selector,:],inv(m[ids,mag]))
            shifts=[]
            for block in local:
                gap=sdf(block);d=int(np.argmin(gap))
                if gap[d]>1.:
                    distance,ind=tree.query(block)
                    j=distance.argmin()
                    shift=(spaced[ind[j]]-block[j])*.64 if distance[j]<1.18 else np.zeros(3)
                else:
                    a0=block[d]
                    gradient=unit(sdf(a0+np.eye(3)*.05)-sdf(a0-np.eye(3)*.05))
                    shift=(.048-gap[d])*gradient
                shifts.append(shift)
            limit=.31 if f!=1 else .45
            delta=cap3(gaussian_filter1d(shifts,2.8,axis=0),limit)
            delta=mv(m[ids,mag,:3,:3],delta)*env[:,None]
            # Apply the same displacement to all joints of a digit, retaining the segment lengths.
            for j in chains[f]:b[ids,j,:3,3]+=delta
            mask=spread(weight([bones[j] for j in chains[f]]),3)
            for k,i in enumerate(ids):p[i]+=np.outer(mask,delta[k])
    for i in range(0,len(t),140):
        sel=slice(i,i+140)
        pp=p[sel];mm=m[sel]
        order=(3,4,0,3,4,1,0) if n=='reload' else (3,0,3,1,0)
        project(pp,mm,.052,order,7)
        envelope(pp,mm,order,.068)
    np.savez(work/(n+'Fit.npz'),p=p,m=m,bones=b,contact=a['contact'])
    print('fitted',n,flush=True)
if __name__=='__main__':
    for n in sys.argv[1:]:
        src={'inspect':w8/'inspect.npz','reload':w7/'reload.npz','empty':work/'empty3.npz'}[n]
        pads(n,np.load(src))
