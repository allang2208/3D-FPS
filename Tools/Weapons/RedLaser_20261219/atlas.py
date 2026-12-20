"""Unroll the turned stock, give milled faces their own projections, pack at one density per surface class."""
import numpy as np,sys,json,math
from pathlib import Path
from scipy.sparse import coo_matrix,csgraph
from scipy.spatial import ConvexHull
dst,tmp=[Path(p).resolve() for p in sys.argv[1:3]]
d=np.load(tmp/'low.npz');p=d['p'].astype('d');f=d['f'];mat=d['m'];oi=d['i'];no=d['n']
tags=json.loads((tmp/'low.json').read_text())
def unit(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12)
def per_face(v):
    x=v[:,1]-v[:,0];y=v[:,2]-v[:,0]
    return np.cross(x,y)
def islands(f,typ):
    n=len(f)
    ed=np.sort(np.stack((f,np.roll(f,-1,1)),axis=-1).reshape(-1,2),1)
    key=ed[:,0].astype('int64')*(int(ed.max())+1)+ed[:,1]
    order=np.argsort(key);a,b=order[:-1],order[1:]
    k=key[a]==key[b];a,b=a[k]//3,b[k]//3
    k=typ[a]==typ[b]
    g=coo_matrix((np.ones(k.sum()),(a[k],b[k])),shape=(n,n))
    c,ids=csgraph.connected_components(g,directed=False)
    return [np.where(ids==j)[0] for j in range(c)]
def align(q):
    # Longest edge-aligned hull projection. Avoid an arbitrary rotation on primary flats.
    v=q.reshape(-1,2)
    if len(v)<3:return q
    try:
        h=v[ConvexHull(v).vertices]
    except Exception:return q
    e=h-np.roll(h,1,0);e=unit(e)
    R=np.array([[x,-y] for x,y in e]);R=np.stack([e,R[:,::-1]],axis=-1)
    area=np.prod(np.ptp(v@R,axis=1),axis=1);j=area.argmin()
    return q@R[j] if area[j]<np.prod(np.ptp(v,axis=0))*.938 else q
def planar(P,F,axis_snap=False):
    v=P[F];n=unit(per_face(v))
    # 45 degree bands for chamfers and seams. Principal axes for the irregular adapter feet.
    axes=np.eye(3)
    if not axis_snap:
        axes=np.concatenate([axes]+[unit(np.roll(axes,1,axis=0)*s+axes) for s in (1,-1)])
    axes=np.concatenate([axes,-axes])
    group=(n@axes.T).argmax(1)
    for ids in islands(F,group):
        normal=unit(per_face(v[ids]).sum(0))
        u=unit(np.cross(np.eye(3)[np.abs(normal).argmin()],normal))
        R=np.stack([u,np.cross(normal,u)],axis=-1)
        q=v[ids]@R
        cross=np.linalg.det(q[:,1:]-q[:,:1])
        if (cross<=1e-11).any():
            N=axes[group[ids[0]]];U=unit(np.cross(np.eye(3)[np.abs(N).argmin()],N))
            q=v[ids]@np.stack([U,np.cross(N,U)],axis=-1)
        yield ids,align(q)
def build(P,F,objects,T):
    charts=[]
    def add(ids,uv,k):
        uv=(uv-uv.min((0,1)))*k
        charts.append((ids,uv))
    for i,(label,group,_,lathe) in enumerate(T):
        ids=np.flatnonzero(objects==i);V=P[F[ids]];nn=unit(per_face(V))
        scale=1.0
        if label.startswith(('Inset ID','Satin index','Optical hood','Ruby','Pad','Slotted cap','Long shell','Machined bezel','Rear plunger')):scale=1.40
        if label.startswith(('Seam','Dark lens','Switch shadow','Hub','Neck','Seal','Saddle reveal','Button bed','Bottom gasket')):scale=.47
        if label.startswith(('Inner emitter','Optical point')):scale=2.
        if lathe and lathe[0] in (-1,-2):
            # The stepped socket is unfolded into nested radial bands. The button
            # crown uses its developed width and a pair of semicircular ends.
            method,n,a,b,c=lathe
            n=int(n)
            local=F[ids]-F[ids].min()
            row=local//n;col=local%n
            back=np.max(row,axis=1)==0
            if method==-1:
                theta=col*(2*math.pi/n)
                profile=np.array([1.87,1.80,1.74,1.59,1.35,1.26,1.14,1.04,.761,.653,.389,.316])
                wave=np.array([0.]*8+[.067,.067,.065,.056])
                rad=a*(profile[row]+wave[row]*(np.cos(6*theta)+.115*np.cos(12*theta)))
                q=np.stack((rad*np.cos(theta),rad*np.sin(theta)),axis=2)
                priority=1.11 if a>=2 else 1.26
            else:
                steps=n//2
                theta=(col%steps)*math.pi/(steps-1)
                sign=np.where(col<steps,1.,-1.)
                arc=np.array([.57*b+.86*c,.48*b+.45*c,.41*b+.24*c,.32*b+.08*c,.135*b])
                q=np.stack([sign*arc[row]*np.cos(theta),sign*(a+arc[row]*np.sin(theta))],axis=2)
                priority=1.2
            for subset,weight in ((~back,priority),(back,.17)):
                coords=q[subset].copy()
                if np.linalg.det(coords[0,1:]-coords[0,:1])<0:coords[:,:,0]*=-1
                add(ids[subset],coords,weight)
            continue
        if lathe:
            ax,u,v,n,levels=lathe
            ax,n,levels=int(ax),int(n),int(levels)
            if levels:
                base=F[ids].min()
                grid=P[base:base+n*levels].reshape(levels,n,3)
                # Start the profile seam on the hidden closing edge. One continuous rectangular strip.
                rates=np.linalg.norm(grid[:,0]-grid[:,1],axis=1)
                length=rates.mean()*n
                walk=np.r_[0,np.linalg.norm(np.diff(np.r_[grid[:,0],grid[:1,0]],axis=0),axis=1).cumsum()]
                a=F[ids]-base
                s=a%n;h=a//n
                s[(np.ptp(s,axis=1)>1)[:,None]&(s==0)]=n
                h[(np.ptp(h,axis=1)>1)[:,None]&(h==0)]=levels
                q=np.stack((s/n*length,walk[h]),axis=2)
                if np.linalg.det(q[0,1:]-q[0,:1])<0:q[:,:,0]*=-1
                add(ids,q,scale)
                continue
            # The entire knurled wall follows the actual zig-zag path instead of breaking into hundreds of slivers.
            k=np.abs(nn[:,ax])<.5
            base=F[ids].min()
            ring=P[base:base+n];walk=np.r_[0,np.linalg.norm(np.diff(np.r_[ring,ring[:1]],axis=0),axis=1).cumsum()]
            s=(F[ids[k]]-base)%n;s[(np.ptp(s,axis=1)>1)[:,None]&(s==0)]=n
            q=np.stack((walk[s],V[k,:,ax]),axis=2)
            if np.linalg.det(q[0,1:]-q[0,:1])<0:q[:,:,0]*=-1
            add(ids[k],q,scale*1.04);ids=ids[~k]
        elif (9<=i<=43 or 48<=i<=53 or i in (58,60,63,65)):
            ax=0 if i<26 or 48<=i<=53 else 2 if i<=43 else 1
            other=[a for a in range(3) if a!=ax]
            # Principal cylindrical walls on discs, plungers and control rims.
            k=np.abs(nn[:,ax])<.38
            if k.any():
                v=V[k][:,:,other];cen=(v.max((0,1))+v.min((0,1)))*.5
                r=v-cen;t=np.arctan2(r[:,:,1],r[:,:,0])
                t[(np.ptp(t,axis=1)>math.pi)[:,None]&(t<0)]+=math.tau
                rad=np.linalg.norm(r,axis=2)
                # Use flat charts instead for non-circular cutouts, e.g. the key slot wall.
                if rad.min()>.93*rad.max():
                    q=np.stack([t*rad.mean(),V[k,:,ax]],axis=2)
                    if np.linalg.det(q[0,1:]-q[0,:1])<0:q[:,:,0]*=-1
                    add(ids[k],q,scale);ids=ids[~k]
        if not len(ids):continue
        for sub,q in planar(P,F[ids],True):
            a=ids[sub]
            # Save atlas space on sealed backfaces and keep readable areas at priority density.
            area=np.linalg.norm(per_face(P[F[a]]),axis=1).sum()/2
            factor=.63 if area<6 else 1.
            if len(a)>8 and i in (1,2,3,4,9,26,30,31,35,39,40,44,45,46,47,48,50,52,53):
                normal=unit(per_face(P[F[a]]).sum(0))
                primary=(0,-1,0) if i in (1,2) else (0,1,0) if i in (3,4) else (-1,0,0) if i==9 else (1,0,0) if i>=48 else (0,0,1)
                if np.dot(primary,normal)<-.85:factor=.26
            add(a,q,scale*factor)
    return charts
# Best-short-side maximal rectangles. Cut all intersecting free rectangles then prune contained spans.
def fit(dims,w,h,gap,scale,policy=.62):
    sizes=np.maximum(np.ceil(dims*scale),2).astype(int)+2*gap
    free=[(0,0,w,h)]
    chosen={}
    for i in np.argsort(-(sizes.max(1)+sizes.min(1)*policy if policy>=0 else np.prod(sizes,axis=1))):
        dx,dy=sizes[i].tolist();best=None
        for a,b,c,d in free:
            if dx<=c-a and dy<=d-b:
                s1=c-a-dx;s2=d-b-dy
                val=(min(s1,s2),max(s1,s2),b,a,False)
                if best is None or val<best:best=val
            if dy<=c-a and dx<=d-b:
                s1=c-a-dy;s2=d-b-dx
                val=(min(s1,s2),max(s1,s2),b,a,True)
                if best is None or val<best:best=val
        if best is None:return None
        _,_,y,x,rot=best
        if rot:dx,dy=dy,dx
        chosen[i]=(x+gap,y+gap,rot,dx-2*gap,dy-2*gap)
        X=x+dx;Y=y+dy
        orig=[];new=[]
        for a,b,c,d in free:
            if x>=c or y>=d or X<=a or Y<=b:orig.append((a,b,c,d));continue
            if b<y:new.append((a,b,c,y))
            if a<x:new.append((a,b,x,d))
            if d>Y:new.append((a,Y,c,d))
            if c>X:new.append((X,b,c,d))
        for a,b,c,d in sorted(set(new),key=lambda r:-(r[2]-r[0])*(r[3]-r[1])):
            if c-a<2*gap+2 or d-b<2*gap+2:continue
            if not any(l<=a and t<=b and r>=c and u>=d for l,t,r,u in orig):orig.append((a,b,c,d))
        free=orig
    return chosen
def pack(charts,w,h,gap,nfaces,iters=11,policy=.62):
    dims=np.array([np.ptp(q,axis=(0,1)) for a,q in charts])
    lo=0;hi=np.sqrt(w*h/np.prod(dims,axis=1).sum());win=None
    for _ in range(iters):
        mid=(lo+hi)*.5
        if np.prod(np.ceil(dims*mid)+gap*2,axis=1).sum()>w*h:hi=mid;continue
        best=fit(dims,w,h,gap,mid,policy)
        if best is None:hi=mid
        else:win=best;lo=mid
    if win is None:raise ValueError(('capacity',len(charts),w,h))
    uv=np.zeros((nfaces,3,2),'d')
    for j,(x,y,rot,dx,dy) in win.items():
        ids,q=charts[j]
        if rot:q=np.stack([q[:,:,1],q[:,:,0].max()-q[:,:,0]],axis=-1)
        uv[ids]=[x,y]+q*[dx,dy]/np.maximum(q.max((0,1)),1e-14)
    return uv,lo
if __name__=='__main__':
    charts=build(p,f,oi,tags)
    print('charts',len(charts),flush=True)
    # The last strip is shared by mutually exclusive host-specific fitted feet.
    from nest import nest
    nested=nest(charts)
    print('nested',len(charts)-len(nested),flush=True)
    uv,rate=max((pack(nested,4096,3864,6,len(f),12,s) for s in [-1,.12,.3,.45,.62,.78,.93,1.1]),key=lambda x:x[1])
    uv/=4096.
    area=np.abs(np.linalg.det(uv[:,1:]-uv[:,:1])).sum()*.5
    print('Atlas',len(charts),area,rate,flush=True)
    np.save(tmp/'uv.npy',uv)
    (tmp/'density.json').write_text(json.dumps({'islands_body':len(charts),'uv_area_body':float(area),'nominal_px_mm':rate,'gutter_each_px':6}))
