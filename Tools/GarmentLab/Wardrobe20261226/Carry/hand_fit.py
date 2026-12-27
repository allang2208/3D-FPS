"""Compare contact on an identical cross-section grid, using the actual new triangle diagonals."""
from hand_cut import *
from scipy.sparse import csr_matrix
from numba import njit
@njit(cache=True)
def correspondence(tri,x,y,chart):
    count=len(x)
    which=np.full((count,3),-1,dtype=np.int32)
    weights_=np.zeros((count,3))
    for j in range(len(tri)):
        ia,ib,ic=tri[j]
        if x[ia]<0:continue
        u=y[ib]-y[ia];v=x[ib]-x[ia]
        s=y[ic]-y[ia];t=x[ic]-x[ia]
        det=u*t-v*s
        if abs(det)<1.e-8:continue
        for i in range(min(x[ia],x[ib],x[ic]),max(x[ia],x[ib],x[ic])+1):
            for d in range(min(y[ia],y[ib],y[ic]),max(y[ia],y[ib],y[ic])+1):
                ind=chart[i,d]
                a=((d-y[ia])*t-(i-x[ia])*s)/det
                b=((i-x[ia])*u-(d-y[ia])*v)/det
                if a>=-1.e-8 and b>=-1.e-8 and a+b<=1.00000001:
                    which[ind,0]=ia;which[ind,1]=ib;which[ind,2]=ic
                    weights_[ind,0]=1-a-b;weights_[ind,1]=a;weights_[ind,2]=b
    return which,weights_
def projector(n,low,ids,grids):
    x=np.full(n,-1);y=np.full(n,-1)
    chart=np.concatenate(list(grids.values()))
    x[chart]=np.arange(len(chart))[:,None]
    y[chart]=np.arange(13)[None,:]
    which,bary=correspondence(ids[low['t']],x,y,chart)
    fixed=np.where(x<0)[0]
    which[fixed]=fixed[:,None];bary[fixed,0]=1.
    assert (which>=0).all()and np.allclose(bary.sum(1),1.)
    order=np.full(n,-1)
    order[ids]=np.arange(len(ids))
    assert (order[which]>=0).all()
    return csr_matrix((bary.ravel(),(np.repeat(np.arange(n),3),order[which].ravel())),shape=(n,len(ids)))
def norms(a):
    return np.linalg.norm(a,axis=-1)
def pressure(field,v,sex,mask):
    off=7 if sex=='Kaitlin'else 0
    fixed=(mask<.08)&(v[:,2]>100.-off)&(v[:,2]<152.-off)
    delta=sample(field['radial'],v)
    top=(v[:,2]>133.-off)&(abs(v[:,1])<10.5)&(abs(v[:,0])>5.)&(abs(v[:,0])<16.)
    gap=np.where(delta>2.,norms(v[:,:2])-delta,-np.inf)
    h=raster(fill(field['top']),(v[:,0]+22)/STEP,(v[:,1]+18)/STEP)
    g=np.where(fixed&~top&(delta>2.),gap,np.inf)
    crown=np.where(fixed&top&(h>113.-off),np.maximum(v[:,2]-h,gap),np.inf)
    return g,crown
def comparable(k,level,prepared,readback=None):
    r,b,a,mask,q,grids,base=prepared
    low,m,_,info,ids=reduce(k,level,prepared)
    if readback is not None:low,m,ids=readback
    matrix=projector(len(a['v']),low,ids,grids)
    pose=pose_fields(r,b,low,m,q)
    out=[];flags=[]
    for (v,g,h),(z,_,_),p in zip(base,pose,phase):
        new=matrix@z
        distance=norms(new-v)
        f=env(r['sex'],r['group'],p)
        gap,top=pressure(f,new,r['sex'],matrix@m)
        row=dict(pose=p,p95_cm=round(float(np.percentile(distance,95)),4),peak_cm=round(float(distance.max()),4))
        if distance.max()>.65:flags.append(('drift',p,round(float(distance.max()),2),int(np.argmax(distance))))
        for part,pre,post in [('strap',g,gap),('saddle',h,top)]:
            u=np.isfinite(pre)&np.isfinite(post)
            before=pre[u];after=post[u]
            if not len(before):continue
            row[part]=dict(n=int(u.sum()),before=int((before<-.2).sum()),after=int((after<-.2).sum()),under_before_cm=float(before.min()),under_after_cm=float(after.min()),over_before=int((before>3).sum()),over_after=int((after>3).sum()))
            diff=100.*((after<-.2).mean()-(before<-.2).mean())
            if diff>.65 or after.min()<before.min()-.25:flags.append((part,p,round(diff,2),round(float(after.min()-before.min()),2),int(np.argmin(np.where(u,post,9999)))))
        out.append(row)
    return out,flags
if __name__=='__main__':
    result={}
    for k,r in specs.items():
        if r['kind']!='web':continue
        data=prepare(k)
        result[k]={}
        for level in (1,2):
            rows,flags=comparable(k,level,data)
            result[k][level]=dict(rows=rows,flags=flags)
            if flags:print(name(r),level,flags)
    save(hand/'prototype.json',result)
    print('FIXED_GRID',len(result))
