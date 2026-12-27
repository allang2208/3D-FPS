"""Actual non-coplanar intersection length in cm, across both faces of strap shells.
Includes hidden and internal contacts. Not a count of pixels or clipping defects."""
from hand_sections import *
from trace import refs
from surface import dressed
from numba import njit
@njit(cache=True)
def edge(a,b,t,buf,n):
    dx,dy,dz=b[0]-a[0],b[1]-a[1],b[2]-a[2]
    x,y,z=t[1,0]-t[0,0],t[1,1]-t[0,1],t[1,2]-t[0,2]
    u,v,w=t[2,0]-t[0,0],t[2,1]-t[0,1],t[2,2]-t[0,2]
    r,s,h=dy*w-dz*v,dz*u-dx*w,dx*v-dy*u
    det=r*x+s*y+h*z
    if abs(det)<1.e-11:return n
    j,k,l=a[0]-t[0,0],a[1]-t[0,1],a[2]-t[0,2]
    m=(j*r+k*s+l*h)/det
    if m<0 or m>1:return n
    r,s,h=k*z-l*y,l*x-j*z,j*y-k*x
    p=(r*dx+s*dy+h*dz)/det
    if p<0 or m+p>1:return n
    f=(r*u+s*v+h*w)/det
    if f<0 or f>1:return n
    buf[n,0]=a[0]+dx*f;buf[n,1]=a[1]+dy*f;buf[n,2]=a[2]+dz*f
    return n+1
@njit(cache=True)
def intersect(a,b,first,last):
    buf=np.empty((6,3));lengths=np.zeros(len(a))
    for i,j in zip(first,last):
        x,y=a[i],b[j];n=0
        for d in range(3):
            n=edge(x[d-1],x[d],y,buf,n)
            n=edge(y[d-1],y[d],x,buf,n)
        maximum=0.
        for c in range(n):
            for e in range(c):
                dx,dy,dz=buf[c,0]-buf[e,0],buf[c,1]-buf[e,1],buf[c,2]-buf[e,2]
                maximum=max(maximum,dx*dx+dy*dy+dz*dz)
        if maximum>1.e-12:lengths[i]+=np.sqrt(maximum)
    return lengths
@functools.lru_cache(maxsize=4)
def shells(sex,group,pose):
    models=refs(sex,next(x for x in sets if x['id']==group));batch=[]
    for label in ['shirt','pants']:
        ref=models[label]
        v,a,b=dressed(ref,sex,pose,'spine')
        hidden=[i for i,x in enumerate(mm.meta(key(ref))['materials'])if 'SimulationProxy'in x['slot']or 'StairCap_'in x['slot']]
        t=a['t'][~np.isin(mm.slots(a),[-1]+hidden)]
        t=t[(v[t,2].max(1)>72.)&(v[t,2].min(1)<173.)]
        batch.append(v[t])
    return np.vstack(batch)
def radii(A):
    c=A.mean(1);s=norms(A-c[:,None]).max(1)
    return c,s
def scan(A,B):
    a,ra=radii(A);b,rb=radii(B);t=cKDTree(a)
    limit=ra.max()
    lengths=np.zeros(len(A))
    for i in np.unique(np.ceil(np.log2(np.maximum(rb,.25)))):
        group=np.flatnonzero(np.ceil(np.log2(np.maximum(rb,.25)))==i)
        near=t.sparse_distance_matrix(cKDTree(b[group]),limit+2.**i,output_type='coo_matrix')
        pick=near.data<=ra[near.row]+rb[group[near.col]]
        lengths+=intersect(A,B,near.row[pick],group[near.col[pick]])
    return lengths
def cross(k,folder=None):
    data=prepare(k);r,b,a,m,q,g,pose=data
    _,_,base,mb,_,_,start=prepare(k,True)
    labels=np.full(len(a['v']),-1)
    for i,grid in enumerate(g.values()):labels[grid]=i
    rows=[]
    if folder:
        bones,layers=mm.unpack(k,folder=folder)
        paint=np.fromfile(folder/(k+'.rgba'),'u1').reshape(-1,4)[:,2]/255.
        at=0
    for level in range(-1,3):
        if level==-1:low,mask,ids=base,mb,np.arange(len(m))
        elif level==0:low,mask,ids=a,m,np.arange(len(m))
        else:low,mask,_,_,ids=reduce(k,level,data)
        if level>=0 and folder:
            exact=layers[level]
            err,idx=cKDTree(np.c_[low['v'],low['tex'],low['normal']]).query(np.c_[exact['v'],exact['tex'],exact['normal']])
            assert err.max()<.002 and len(np.unique(idx))==len(idx)
            low,mask,ids=exact,paint[at:at+len(idx)],ids[idx]
            at+=len(idx)
        poseset=pose_fields(r,b,low,mask,q)
        bands=labels[ids[low['t'][:,0]]]
        row={}
        for p,(v,_,_)in zip(phase,poseset):
            s=scan(v[low['t']],shells(r['sex'],r['group'],p))
            row[p]={label:round(float(s[bands==i].sum()),4)for i,label in enumerate(['hardware',*g.keys()],-1)}
        rows.append(row)
    return rows
def report(folder=None):
    records={}
    for k,r in specs.items():
        if r['kind']!='web':continue
        target=root/read(hand/'selected.json')[k]/'Geometry'if folder=='selected'else folder
        if folder=='selected'and read(hand/'selected.json')[k]==read(root/'Pass1/selection.json')[k]:
            # Same serialized geometry, no second reduction on these six variants.
            assert sha(target/(k+'.bin'))==read(root/'Pass1/cold.json')[k]['geometry']
            rows=read(root/'Pass1/cross.json')[k]
        else:rows=cross(k,target)
        records[k]=rows
        print(name(r),[round(sum(sum(z.values())for z in row.values()),2)for row in rows],flush=True)
    save(hand/('cross.json'if folder else 'cross_candidate.json'),records)
if __name__=='__main__':report(None if len(sys.argv)==1 else ('selected'if sys.argv[1]=='selected'else root/sys.argv[1]/'Geometry'))
