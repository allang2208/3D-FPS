"""Resolve small near-coplanar intersections using posed triangles in the actual review cameras."""
from hand_cut import *
from trace import refs
from surface import dressed,transform
from numba import njit
@njit(cache=True)
def raster_hits(x,t):
    z=np.full((864,1080),1.e6);f=np.full(z.shape,-1)
    for i,(a,b,c) in enumerate(t):
        ax,ay,az=x[a];bx,by,bz=x[b];cx,cy,cz=x[c]
        if min(az,bz,cz)<.2:continue
        ux=bx-ax;uy=by-ay;vx=cx-ax;vy=cy-ay
        det=ux*vy-uy*vx
        if abs(det)<1e-10:continue
        for y in range(max(int(min(ay,by,cy)),0),min(int(max(ay,by,cy))+1,864)):
            for u in range(max(int(min(ax,bx,cx)),0),min(int(max(ax,bx,cx))+1,1080)):
                dx=u+.5-ax;dy=y+.5-ay
                bb=(dx*vy-dy*vx)/det;cc=(ux*dy-uy*dx)/det
                if bb<0 or cc<0 or bb+cc>1:continue
                d=1./((1-bb-cc)/az+bb/bz+cc/cz)
                if d<z[y,u]:z[y,u]=d;f[y,u]=i
    return z,f
def cast(v,t,cam):
    eye=np.array(cam['eye']);aim=np.array(cam['aim']);n=aim-eye;n/=np.linalg.norm(n)
    right=np.cross([0.,0.,1.],n);right/=np.linalg.norm(right);up=np.cross(n,right)
    scale=540./np.tan(np.deg2rad(cam['fov']/2))
    v=v-eye
    d=v@n
    return raster_hits(np.c_[540.+v@right*scale/d,432.-v@up*scale/d,d],t)
@functools.lru_cache(20)
def clothes(group,rig,p):
    g=next(g for g in sets if g['id']==group)
    w=refs(rig,g)
    out=[]
    for label in ('shirt','pants'):
        v,a,b=dressed(w[label],rig,p,'spine')
        keep=[i for i,x in enumerate(mm.meta(key(w[label]))['materials'])if 'SimulationProxy'in x['slot']or 'StairCap_'in x['slot']]
        t=a['t'][~np.isin(mm.slots(a),[-1]+keep)]
        out.append((transform(v,poses(rig,p)[2]),t))
    return out
def trace(k,level=0,view='B',change=None):
    d=prepare(k,original=True)
    r,b,a,m,q,G,pose=d
    if level:
        low,ma,_,_,ids=reduce(k,level,d)
    else:
        low=dict(a);ma=m;ids=np.arange(len(a['v']))
    if change is not None:low['v']=low['v']+change(k,d)[ids]
    p=phase[2]if view in 'CD'else phase[1]
    camera=read(art/'After/Studio/cameras.json'if view!='D'else art/'Hand27Before/Studio/cameras.json')[r['code']+'_'+view]
    v=pose_fields(r,b,low,ma,q)[phase.index(p)][0]
    xy=transform(v,poses(r['sex'],p)[2])
    z,f=cast(xy,low['t'],camera)
    garment=np.minimum.reduce([cast(x,t,camera)[0]for x,t in clothes(r['group'],r['sex'],p)])
    results={}
    # Count projected overlap through front-facing webbing within the local clothing shell.
    for label,grid in G.items():
        mapping=np.full(len(a['v']),-1)
        mapping[grid]=np.arange(len(grid))[:,None]
        station=mapping[ids[low['t'][:,0]]]
        front=(station>=0)&(v[low['t'],1].mean(1)>0)
        issue=(f>=0)&(z>garment+.025)&(z<garment+1.8)&front[f]
        out=[]
        for start in range(0,len(grid),5):
            chosen=issue&(station[f]>=start)&(station[f]<start+5)
            if chosen.sum()>=12:out.append((start,int(chosen.sum()),round(float((z-garment)[chosen].max()),2)))
        if out:results[label]=out
    return results
if __name__=='__main__':
    for k,r in specs.items():
        if r['kind']=='web':print(name(r),trace(k),flush=True)
