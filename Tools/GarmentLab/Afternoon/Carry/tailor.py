"""Fitted R15 case, trim and load-bearing sling in Kaitlin's +Y forward bind space (cm)."""
from pathlib import Path
import json,os
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree
base=Path(os.environ['AF_DAY'])
out=Path(os.environ['DN_WORK'])
d=json.loads((base/'Game/Traveler.json').read_bytes())
v=np.asarray(d['positions']);n=np.asarray(d['normals']);f=np.asarray(d['triangles'])
bones=d['bones'];weights=d['weights'];pelvis=bones.index('pelvis')
mask=np.zeros(len(v));up=np.array([0.,0.,1.])
def unit(q):return q/np.maximum(np.linalg.norm(q,axis=-1,keepdims=True),1e-9)
def ease(t):
    k=np.clip(t,0.,1.);return k*k*(3.-2*k)
def frame(angle,tip):
    a=np.radians(angle);D=np.array([np.cos(a),np.sin(a),0.])
    return np.stack([np.cross(D,up),D,up],1)@Rotation.from_euler('xy',[tip,-4.],degrees=True).as_matrix()
def rich(t):
    case=float(ease((t-.025)/.845));lower=float(ease((t-.03)/.665))
    row=[(pelvis,lower),(bones.index('spine_02'),(1.-lower)*.42),(bones.index('spine_03'),(1.-lower)*.58)]
    return [[i,w] for i,w in row if w>1.e-6],case
def sections():
    cur=0
    for key,count in d['sections']:
        yield key,np.unique(f[cur:cur+count]),cur,count
        cur+=count
before=np.array([25.32,9.70,84.32])
R=frame(26.,9.0)
delta=R@frame(np.degrees(np.arctan2(.65,.76)),0.).T
pivot=R[:,0]*0.+np.array([24.62,6.53,88.16])
def case(x):return pivot+np.array(x)@R.T
ends=[case([s*7.49,.44,7.14]) for s in [-1,1]]
# Body pressure is applied on the inner face of the leather, not the ribbon or books.
facts={'centre':pivot.tolist(),'front_normal':R[:,1].tolist(),'rings':[q.tolist() for q in ends],
       'probes':[case([u,-2.8,z]).tolist() for z in [-7.,-.8,5.]for u in [-6.,0.,6.]],'supports':[]}
def strip(ids,front):
    p=v[ids].reshape(-1,8,3);c=p[:,3].copy()
    row=26 if front else 19
    goal=ends[0 if front else 1]
    length=len(c)-row
    q=np.linspace(0,1,length)
    # The cross-body course continues diagonally to the D-ring. Its last
    # few centimetres narrow down to a leather tongue through the fitting.
    way=np.array([c[row],*( [[8.5,14.48,107.15],[12.8,14.26,102.87],[16.48,14.13,99.26]]
        if front else [[9.45,-9.66,107.04],[15.30,-9.48,102.94],[21.16,-6.54,99.13]] ),
        goal+[(-.53 if front else -.91),(.12 if front else -.63),1.37],goal+[0.,0.,.38]])
    arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(way,axis=0),axis=1))]
    curve=PchipInterpolator(arc/arc[-1],way,axis=0)
    new=c.copy();new[row:]=curve(q)
    s=np.r_[np.zeros(row),q]
    join=ease(s/.20)
    new[row:row+4]=p[row:row+4,3]*(1.-join[row:row+4,None])+new[row:row+4]*join[row:row+4,None]
    # Parallel transport the existing leather edge, keep its thickness and both seams.
    tangent=unit(np.gradient(new,axis=0))
    oldWidth=unit(p[:,0]-p[:,6]);oldNormal=unit(c-(p[:,0]+p[:,6])*.5)
    N=np.tile(np.array([.08,1. if front else -1.,0.]),(len(c),1))
    endD=R[:,1] if front else np.array([.98,-.26,.0])
    m=ease((s-(.55 if front else .25))/.68)[:,None]
    N=unit(N*(1.-m)+endD*m)
    width=unit(np.cross(tangent,N))
    N=unit(np.cross(width,tangent))
    # Section ordering is different on the reverse. Keep the existing outward orientation.
    change=np.sum(width*oldWidth,axis=1)
    if change[row]<0:width=-width
    taper=1.-.48*ease((s-.79)/.18)
    width0=unit(oldWidth)
    offset=p-c[:,None]
    lateral=np.sum(offset*width0[:,None,:],2)
    thickness=np.sum(offset*oldNormal[:,None,:],2)
    fitted=new[:,None]+lateral[:,:,None]*width[:,None]*taper[:,None,None]+thickness[:,:,None]*N[:,None]
    result=p*(1.-join[:,None,None])+fitted*join[:,None,None]
    # Orient the fold at the metal gate and keep the socket-side leather modestly proud.
    path=result[:,3].copy()
    def basis(W,D):
        A=unit(np.cross(W,D))
        return np.stack([W,unit(np.cross(A,W)),A],axis=2)
    change=basis(width,N)@np.transpose(basis(oldWidth,oldNormal),(0,2,1))
    change=Rotation.from_rotvec(Rotation.from_matrix(change).as_rotvec()*join[:,None]).as_matrix()
    nn=n[ids].reshape(p.shape)
    n[ids]=unit(np.einsum('nij,nkj->nki',change,nn)).reshape(-1,3)
    v[ids]=result.reshape(-1,3)
    def anchors(t,original):
        if t<=0:return original,0.
        rowWeight,dynamic=rich(t)
        blend=ease(t/.22)
        combine={}
        for r,amount in [(original,1.-blend),(rowWeight,blend)]:
            for k,w in r:combine[k]=combine.get(k,0.)+amount*w
        norm=sum(combine.values())
        return [[int(k),float(z/norm)] for k,z in combine.items() if z>1.e-7],dynamic
    for i,bid in enumerate(ids):weights[bid],mask[bid]=anchors(s[i//8],weights[bid])
    facts['supports'].append(dict(point=path[row].tolist(),weights=[[bones[k],w]for k,w in weights[ids[row*8+3]]],
        rest=float(np.linalg.norm(path[row]-goal)),arc_cm=float(np.linalg.norm(np.diff(path[row:],axis=0),axis=1).sum())))
    def detail(tag,ix):
        if tag.startswith('Sling_adjuster'):return
        part=v[ix].copy()
        # Each stitch or rivet stays rigid across the transformed strip.
        size=10 if tag=='Sling_thread' else (len(ix)//2 if tag=='Sling_rivet' else len(ix)//3)
        blocks=ix.reshape(-1,size)
        for island in blocks:
            centre=v[island].mean(0)
            dist=((c-centre)**2).sum(1);j=int(np.argmin(dist))
            if j<=row:continue
            # Registration by arc length avoids piling the last few rivets together.
            t0=unit(c[min(len(c)-1,j+1)]-c[j-1])
            t1=tangent[j]
            frac=np.clip((centre-c[j])@t0,-.6,.6)
            span=np.linalg.norm(np.gradient(c,axis=0)[j])
            amt=np.clip(frac/max(.20,span),-.95,.95)
            centerline=path[j]+amt*t1*np.linalg.norm(np.gradient(path,axis=0)[j])
            rest=centre-c[j]-frac*t0
            moved=change[j]@rest
            moved+=width[j]*(taper[j]-1.)*(rest@oldWidth[j])
            v[island]=(v[island]-centre)@change[j].T+centerline+moved
            n[island]=n[island]@change[j].T
            for ix0 in island:
                weights[ix0],mask[ix0]=anchors(s[j],weights[ix0])
    return detail
busy=False;harness=None
for tag,ids,start,count in sections():
    if tag=='Saddlebag':busy=True
    if not busy:continue
    if d['slots'][start]!=1:raise ValueError(tag)
    d['slots'][start:start+count]=[3]*count
    if tag.startswith('Strap_'):
        harness=strip(ids,tag=='Strap_front')
    elif harness:
        harness(tag,ids)
    else:
        v[ids]=(v[ids]-before)@delta.T+pivot
        n[ids]=n[ids]@delta.T
        for i in ids:weights[i]=[[pelvis,1.]]
        mask[ids]=1.
d.update(positions=v.round(6).tolist(),normals=n.round(7).tolist(),motion=np.rint(mask*255).astype(int).tolist())
(out/'Game/Traveler.json').write_text(json.dumps(d,separators=(',',':')))
(out/'Author/Carry.json').write_text(json.dumps(facts,indent=2))
print(json.dumps(facts))
