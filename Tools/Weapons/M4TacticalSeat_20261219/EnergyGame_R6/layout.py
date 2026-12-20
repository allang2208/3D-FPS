"""Unroll turned elements, planar chart hard-surface groups and nest narrow components into openings. Unique UV0 in both atlases."""
import numpy as np,sys,json,math,cv2,numba,time
from pathlib import Path
from scipy.sparse import coo_matrix,csgraph
from scipy.spatial import ConvexHull
from shapely import polygons,STRtree,area,intersection
dst,tmp=map(Path,sys.argv[1:3]);W=4096;gap=4
def unit(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12)
def cross(t):return np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
def groups(f,g):
    ed=np.sort(np.stack((f,np.roll(f,-1,1)),axis=-1).reshape(-1,2),1)
    key=ed[:,0].astype('int64')*(int(ed.max())+1)+ed[:,1]
    order=np.argsort(key);a,b=order[:-1],order[1:];k=key[a]==key[b];a,b=a[k]//3,b[k]//3
    k=g[a]==g[b]
    conn=coo_matrix((np.ones(k.sum()),(a[k],b[k])),shape=(len(f),)*2)
    c,idx=csgraph.connected_components(conn,directed=False)
    for i in range(c):yield np.flatnonzero(idx==i)
def align(q):
    v=q.reshape(-1,2)
    try:h=v[ConvexHull(v).vertices]
    except Exception:return q
    e=unit(h-np.roll(h,1,0))
    R=np.stack([e,np.stack([-e[:,1],e[:,0]],axis=1)],axis=-1)
    sizes=np.prod(np.ptp(v@R,axis=1),axis=1)
    return q@R[sizes.argmin()] if sizes.min()<np.prod(np.ptp(v,axis=0))*.955 else q
def overlaps(q):
    if len(q)<2:return []
    shapes=polygons(q);a,b=STRtree(shapes).query(shapes);mask=a<b;a,b=a[mask],b[mask]
    for j in range(3):
        for z in range(2):
            X,Y=(q[a],q[b]) if z==0 else (q[b],q[a])
            v=X[:,j];d=X[:,(j+1)%3]-v;u=Y-v[:,None]
            good=np.max(d[:,None,0]*u[:,:,1]-d[:,None,1]*u[:,:,0],axis=1)>1e-10
            a=a[good];b=b[good]
    return list(zip(a,b))
def chart(P,F,I,meta):
    charts=[]
    def add(ids,q,k):
        q=q-q.min((0,1))
        det=np.linalg.det(q[:,1:]-q[:,:1])
        if det.mean()<0:q[:,:,0]=q[:,:,0].max()-q[:,:,0];det=-det
        if det.min()<=1e-12:raise RuntimeError((name,len(q),'degenerate projected chart',det.min()))
        issues=overlaps(q)
        if issues:
            skip=np.unique([a if det[a]<det[b] else b for a,b in issues]);good=np.ones(len(ids),bool);good[skip]=False
            for t in skip:add(ids[t:t+1],align(q[t:t+1]),k)
            if good.any():add(ids[good],q[good],k)
            return
        charts.append((ids,q*k))
    axes=np.vstack((np.eye(3),-np.eye(3)))
    for i,(name,rot,start) in enumerate(meta):
        ids=np.flatnonzero(I==i);t=P[F[ids]];norm=unit(cross(t))
        k=1.
        if name.startswith(('Titanium • vented','Upper •','Lower •','Rear sweep','Magazine well','Titanium • swept','Rotor •','Radiator  /  crown','Ceramic nozzle','RH • six','Brushed copper','Shoulder •','Receiver  /  crown')):k=1.28
        if name.startswith(('EA cell • vertical','Escutcheon','01 |','03 |','Bezel •','Vane •','Knurl • valley','Knurl • brushed','Selector','Port • lid','Release','End ear','Flux • bridge','Drive • slider','Seat • shadow','Outer bearing','Captive driver','Bolt','EA • graphite','Rear shoe','Well • bright')):k=1.54
        if name.startswith(('Knurl • valley','Seat • shadow','EA cell • vertical','Captive driver')):k=1.98
        if name.startswith(('Exchange jacket','Sink •','Spool','Grip • seal','Conductor •','Panel • captive','Packed fin','Drive • border','Drive • well','Bezel • shadow','Throat •','Optical •','Closed socket','EA cell • recessed','Reactor occluder','Reactor surround','Receiver • coupling','Carrier  / ','Shoulder • central')):k=.53
        if rot:
            ax,n,h,cap=rot;grid=P[start:start+n*h].reshape(h,n,3)
            end=2*n*(h-1 if cap else h)
            a=F[ids[:end]]-start
            col=a%n;row=a//n
            col[(np.ptp(col,1)>1)[:,None]&(col==0)]=n
            if not cap:row[(np.arange(len(a))>=end-2*n)[:,None]&(row==0)]=h
            width=np.linalg.norm(np.diff(grid,axis=1),axis=2).mean()*n
            path=grid if cap else np.concatenate([grid,grid[:1]])
            travel=np.r_[0,np.linalg.norm(np.diff(path,axis=0),axis=2).mean(1).cumsum()]
            q=np.stack((width*col/n,travel[row]),axis=2)
            add(ids[:end],q,k*(.58 if name.startswith(('Seat •','Cap','Reactor','Optical')) else 1.))
            if cap:
                for a in [ids[end:end+n-2],ids[end+n-2:]]:
                    pts=P[F[a]]
                    outward=cross(pts).mean(0)[ax]*pts[:,:,ax].mean()
                    add(a,np.delete(pts,ax,axis=-1),k*(1. if ax==0 and outward>0 else .22))
            continue
        if name.startswith(('EA cell • vertical','EA • graphite','EA • lamp contact')):
            add(ids,-t[:,:,[1,2]],k);continue
        # Connected projections. Per-face choice guarantees a positive Jacobian, including the angular shoulders.
        dom=norm@axes.T
        axis=dom.argmax(axis=1)
        if name.startswith(('Receiver  /','Radiator  /','Vane  /','Titanium •','Upper •','Magazine well','Lower •')):
            for target in [0,3]:
                slot=dom[:,target]>.412;axis[slot]=target
        for sub in groups(F[ids],axis):
            xyz=t[sub];g=axes[axis[sub[0]]]
            direction=unit(cross(xyz).sum(0))
            if (norm[sub]@direction).min()<.31:direction=g
            a=unit(np.cross(np.eye(3)[np.argmin(abs(direction))],direction));b=np.cross(direction,a)
            q=align(xyz@np.stack((a,b),axis=-1))
            weight=1.
            if abs(g[0])>.8 and xyz[:,:,0].mean()*g[0]<-2.5:weight=.32
            if name.startswith(('Graphite fin','Vent louvre','Inset rule','Azimuth','Insulated bridge','Subduct','Pocket •','Key • relief')) and abs(g[0])<.9:weight=.47
            if name.startswith(('Vane  /  spine','Radiator  /  base')):weight*=.72
            add(ids[sub],q,k*weight)
    return charts
@numba.njit(cache=True)
def large_rect(a):
    h=np.zeros(a.shape[1]+1,np.int32);s=h.copy();best=0;rect=(0,0,0,0)
    for i in range(a.shape[0]):
        h[:-1]=(h[:-1]+1)*a[i];k=0
        for x,v in enumerate(h):
            while k and h[s[k-1]]>v:
                k-=1;t=h[s[k]];l=s[k-1]+1 if k else 0
                w=x-l;score=t*w*min(1.,min(t,w)/8)
                if score>best:rect=(l,i-t+1,w,t);best=score
            s[k]=x;k+=1
    return rect
def nest(charts,density):
    # Fit small charts into unused openings first; conservative gutter measured at a density below final scale.
    sz=np.array([q.max((0,1)) for ids,q in charts]);area=np.prod(sz,axis=1)
    order=np.argsort(-area);used=np.zeros(len(area),bool);res=[]
    r=density*.45;pad=6
    dims=np.maximum(2,np.ceil(sz*r)).astype(int)
    for index in order:
        if used[index]:continue
        used[index]=True
        ids,q=charts[index];ls=[(ids,q)]
        blank=area[index]-abs(np.linalg.det(q[:,1:]-q[:,:1])).sum()*.5
        w,h=dims[index]
        if blank*r*r>285 and min(w,h)>13:
            mat=np.zeros((h+1,w+1),'uint8')
            for poly in np.int32(np.rint(q*r)):cv2.fillConvexPoly(mat,poly,1)
            mat=cv2.dilate(mat,np.ones((2*pad+1,)*2,'uint8'))
            for _ in range(70):
                x,y,b,c=large_rect(1-mat)
                if min(b,c)<2 or b*c<24:break
                fit=(~used)&(((dims[:,0]<=b)&(dims[:,1]<=c))|((dims[:,1]<=b)&(dims[:,0]<=c)))
                if not fit.any():mat[y:y+c,x:x+b]=1;continue
                j=np.argmax(area*fit);used[j]=True
                ii,T=charts[j];ww,hh=dims[j]
                if ww>b or hh>c:T=np.stack((T[:,:,1],T[:,:,0].max()-T[:,:,0]),axis=-1);ww,hh=hh,ww
                ls.append((ii,T+[x/r,y/r]))
                mat[max(0,y-pad):y+hh+pad+1,max(0,x-pad):x+ww+pad+1]=1
        res.append((np.concatenate([a for a,b in ls]),np.concatenate([b for a,b in ls])))
    return res

@numba.njit(cache=True)
def fit(dims,order):
    n=len(order);buf=np.empty((n*8+100,4),'int32');buf[0]=[0,0,W,W];size=1
    res=np.empty((n,3),'int32')
    for j in order:
        dw,dh=dims[j]
        best=123456789.
        x=y=w=h=0;rot=0
        for i in range(size):
            a,b,r,t=buf[i]
            for k in range(2):
                dx=dh if k else dw;dy=dw if k else dh
                u=r-a-dx;v=t-b-dy
                if u>=0 and v>=0:
                    merit=min(u,v)*10000+max(u,v)+.002*b+.00002*a
                    if merit<best:best=merit;x=a;y=b;w=dx;h=dy;rot=k
        if best>1.e8:return None
        res[j]=[x,y,rot];rx=x+w;ry=y+h
        limit=size;i=0
        additions=np.empty((4*size+1,4),np.int32);count=0
        while i<size:
            a,b,r,t=buf[i]
            if x>=r or y>=t or rx<=a or ry<=b:i+=1;continue
            if x-a>=10:additions[count]=[a,b,x,t];count+=1
            if r-rx>=10:additions[count]=[rx,b,r,t];count+=1
            if y-b>=10:additions[count]=[a,b,r,y];count+=1
            if t-ry>=10:additions[count]=[a,ry,r,t];count+=1
            size-=1;buf[i]=buf[size]
        for ii in range(count):
            a,b,r,t=additions[ii]
            ok=True
            for i in range(size):
                if a>=buf[i,0] and b>=buf[i,1] and r<=buf[i,2] and t<=buf[i,3]:
                    ok=False;break
            if not ok:continue
            for i in range(ii+1,count):
                aa,bb,rr,tt=additions[i]
                if a>=aa and b>=bb and r<=rr and t<=tt:
                    ok=False;break
            if ok:
                if size==len(buf):raise ValueError('rect capacity')
                buf[size]=additions[ii];size+=1
    return res
def pack(charts,n):
    sizes=np.array([q.max((0,1)) for ids,q in charts])
    def dims(d):return np.maximum(3,np.ceil(sizes*d)).astype('i')+gap*2
    L=0;H=W/np.sqrt(np.prod(sizes,axis=1).sum())
    for i in range(20):
        d=(L+H)/2
        if (np.prod(dims(d),axis=1).sum()<W*W):L=d
        else:H=d
    maxd=L
    best=None;d=maxd
    for weight in (.45,1.,.05,-1):
        order=np.argsort(-(sizes.max(1)+sizes.min(1)*weight if weight>=0 else np.prod(sizes,axis=1)))
        d=maxd
        while d>(best[0] if best else .45*maxd):
            sizes2=dims(d);r=fit(sizes2,order)
            if r is not None:
                best=(d,r,sizes2)
                break
            d-=maxd*.006
    if best is None:raise ValueError('packing failed')
    d,r,di=best;uv=np.zeros((n,3,2))
    for j,(ids,q) in enumerate(charts):
        x,y,rot=r[j]
        q=q*((di[j]-gap*2)/np.maximum(sizes[j],1e-12))
        if rot:q=np.stack([q[:,:,1],q[:,:,0].max()-q[:,:,0]],axis=-1)
        uv[ids]=(q+[x+gap,y+gap])/W
    return uv,d
for k in sys.argv[3:] or ('Action','Front'):
    t=time.time()
    data=dict(np.load(tmp/(k+'_low.npz')))
    meta=json.loads((tmp/(k+'.json')).read_text('utf8'))
    charts=chart(data['p'].astype('d'),data['f'],data['i'],meta)
    size=np.array([q.max((0,1)) for ids,q in charts])
    print('CHARTS',k,len(charts),np.sqrt(W*W/np.prod(size,axis=1).sum()),flush=True)
    nested=nest(charts,np.sqrt(W*W/np.prod(size,axis=1).sum())*.894)
    print('NESTED',len(nested),flush=True)
    uv,d=pack(nested,len(data['f']))
    uv=uv.astype('f')
    area=float(np.abs(np.linalg.det(uv[:,1:]-uv[:,:1])).sum()*.5)
    info=dict(charts=len(charts),nested=len(charts)-len(nested),density=d,coverage=area,padding_px=gap,tris=len(uv))
    np.save(tmp/(k+'_uv.npy'),uv)
    (dst/(k+'_layout.json')).write_text(json.dumps(info,indent=2))
    print(k,info,'time',time.time()-t,flush=True)
