"""Evaluate actual UE triangle contacts using Blender's CPU BVH. No images or scene edits.

The V10 branch courses intentionally grow through each other. Compare against
the same folded geometry at each sampled azimuth before adding the lean.
"""
import json
import os
import sys
import math
from pathlib import Path
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector

OUT=Path(os.environ.get("FPSGAME_ART_PRODUCTION","F:/FPSGAMEData/ArtProduction"))/"RootseerLord/V10Motion_20261230"
track=json.loads((OUT/"anchored.json").read_text(encoding="utf8"))
rows=track["rows"]
bones=track["meta"]["bones"]
mid=bones.index("trunk_mid")
mat=np.fromfile(OUT/"anchored.skin","<f4").reshape(len(rows),len(bones),4,4).astype(float)
rest=next(i for i,r in enumerate(rows) if r["action"]=="settle")
seat=np.array(rows[rest]["mid"][:3])


def read(name,l):
    with (OUT/f"{name}{l}.bin").open("rb") as f:
        n,k=np.fromfile(f,'<i4',2)
        count=10 if name=="roots" else 3+2*np.fromfile(f,'<i4',1)[0]
        v=np.fromfile(f,"<f4",n*count).reshape(n,count).astype(float)
        faces=np.fromfile(f,"<u4",k).reshape(-1,3)
    return v,faces


def skin(body,i):
    n=(body.shape[1]-3)//2
    p=np.zeros((len(body),3))
    weights=body[:,3+n:]
    for k in range(n):
        m=mat[i,body[:,3+k].astype(int)]
        p+=weights[:,k,None]*(np.einsum("ij,ijk->ik",body[:,:3],m[:,:3,:3])+m[:,3,:3])
    return p/weights.sum(1)[:,None]


def falloff(p):
    u=np.clip((p[:,2:3]-88)/66,0,1)
    return u*u*(3-2*u)


def follow(p,k):
    return p+falloff(p)*(p@k[1:]+k[0])


def unbend(p,row):
    a=np.asarray(row["inverse"])
    t=p-row["body_origin"]+a[4]
    d=(t-a[0])@a[1:4]-a[0]
    h=np.einsum("ij,j->i",t+d,a[5])
    u=np.clip((h-88)/66,0,1)[:,None]
    return p+(1-u*u*(3-2*u))*d


def bvh(v,index):
    return BVHTree.FromPolygons(v.tolist(),index,all_triangles=True)


def compact(v,f):
    ids,j=np.unique(f.ravel(),return_inverse=True)
    return v[ids],j.reshape(-1,3)


def strain(restp,p,tri):
    edges=np.vstack([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]])
    restlen=np.linalg.norm(restp[edges[:,0]]-restp[edges[:,1]],axis=1)
    curlen=np.linalg.norm(p[edges[:,0]]-p[edges[:,1]],axis=1)
    usable=restlen>.25
    s=np.abs(curlen[usable]/restlen[usable]-1)
    a,b,c=tri.T
    def cross(t):
        return np.cross(t[b]-t[a],t[c]-t[a])
    nr,nd=cross(restp),cross(p)
    inverted=(np.einsum("ij,ij->i",nr,nd)<0)&(np.linalg.norm(nr,axis=1)>.1)
    return float(np.percentile(s,99)), int(inverted.sum())


def bend_error(p,k,tri):
    # Error of the linear triangle interpolation relative to the common
    # nonlinear field, sampled at the centre of each triangle and three edges.
    w=follow(p,k)
    a,b,c=tri.T
    val=0.
    for ids in ((a,b,c),(a,b),(b,c),(c,a)):
        x=sum(p[ii] for ii in ids)/len(ids)
        y=sum(w[ii] for ii in ids)/len(ids)
        val=max(val,float(np.max(np.linalg.norm(follow(x,k)-y,axis=1))))
    return val


def choose(quick):
    selected=set()
    for tag in dict.fromkeys(r["action"] for r in rows):
        ix=[i for i,r in enumerate(rows) if r["action"]==tag and r["growth"]>=.9999]
        if not ix:continue
        strength=lambda j:np.linalg.norm(rows[j]["wpo"][1:])
        selected.add(max(ix,key=strength))
        if not quick:
            selected.update(ix[::(18 if tag=="turn_two_circuits" else max(1,len(ix)//5))])
            selected.add(ix[-1])
    if not quick:
        selected.update(i for i in range(1,len(rows)) if rows[i]["growth"]>.9999 and abs(rows[i]["target"]-rows[i-1]["target"])>180)
    return sorted(selected)


def overlap_stats(pair_set,f_body,f_ground,x,y):
    if not pair_set:return [0,0,0]
    ids=np.asarray(list(pair_set))
    z1=x[f_body[ids[:,0]],2].mean(1)
    z2=y[f_ground[ids[:,1]],2].mean(1)
    return [int(len(ids)),int(np.sum(np.minimum(z1,z2)>105)),int(np.sum(np.maximum(z1,z2)<100))]


def separation(pairs,tri1,tri2,x,y):
    """Previous clearance of newly contacting triangle pairs (not a penetration depth)."""
    if not pairs:return [0.,0.,0,0],np.empty(0)
    i,j=np.asarray(list(pairs)).T
    a,b=x[tri1[i]],y[tri2[j]]
    def dot(u,v):
        return np.einsum("ij,ij->i",u,v)
    dist=np.full(len(i),np.inf)
    # All interior face projections, plus all endpoints against finite edges.
    for src,dst in ((a,b),(b,a)):
        o=dst[:,0];l=dst[:,1]-o;r=dst[:,2]-o
        d,e,g=dot(l,l),dot(l,r),dot(r,r)
        denom=d*g-e*e
        for point in src.transpose(1,0,2):
            p=point-o
            pl,pr=dot(p,l),dot(p,r)
            u=(g*pl-e*pr)/np.maximum(denom,1.e-15)
            v=(d*pr-e*pl)/np.maximum(denom,1.e-15)
            face=(u>=0)&(v>=0)&(u+v<=1)&(denom>1.e-15)
            delta=p-u[:,None]*l-v[:,None]*r
            dist=np.minimum(dist,np.where(face,dot(delta,delta),np.inf))
            for k in range(3):
                edge=dst[:,k]-dst[:,k-1]
                w=point-dst[:,k-1]
                u=np.clip(dot(w,edge)/np.maximum(dot(edge,edge),1.e-15),0,1)
                delta=w-u[:,None]*edge
                dist=np.minimum(dist,dot(delta,delta))
    for m in range(3):
        for n in range(3):
            s,t=a[:,m]-a[:,m-1],b[:,n]-b[:,n-1]
            diff=b[:,n-1]-a[:,m-1]
            cross=np.cross(s,t)
            norm=dot(cross,cross)
            u=dot(np.cross(diff,t),cross)
            v=dot(np.cross(diff,s),cross)
            interior=(u>0)&(v>0)&(u<norm)&(v<norm)&(norm>1.e-15)
            dist=np.minimum(dist,np.where(interior,dot(cross,diff)**2/np.maximum(norm,1.e-15),np.inf))
    dist=np.sqrt(dist)
    return [float(dist.max()),float(np.percentile(dist,99)),int((dist>.1).sum()),int((dist>.5).sum())],dist


def exposure(pairs,dist,u,v,x,y,skin,base,isolated):
    # A triangle contact can be fully buried. Shoot from the centre of the
    # intersection segment in 15 outward directions, stopping at the next surface.
    out=dict(tested=0,visible=0,largest_visible_prior_gap_cm=0.,unresolved=0,
             new_island_pairs=0,visible_new_island_pairs=0,largest_visible_new_island_gap_cm=0.)
    if not len(dist):return out
    candidates=np.argsort(-dist)
    distinct=np.array([pair in isolated for pair in pairs])
    out["new_island_pairs"]=int(distinct.sum())
    candidates=np.unique(np.concatenate((candidates[:16],candidates[dist[candidates]>.1],np.flatnonzero(distinct))))
    for k in candidates:
        i,j=pairs[k]
        a=[Vector(p) for p in x[u[i]]]
        b=[Vector(p) for p in y[v[j]]]
        cross=[]
        for src,dst in ((a,b),(b,a)):
            n=(dst[1]-dst[0]).cross(dst[2]-dst[0])
            for m in range(3):
                p,q=src[m],src[m-1]
                p0=(p-dst[0]).dot(n)
                p1=(q-dst[0]).dot(n)
                if p0*p1>0 or abs(p0-p1)<1.e-10:continue
                hit=p+(q-p)*(p0/(p0-p1))
                if all((dst[l]-dst[l-1]).cross(hit-dst[l-1]).dot(n)>=-1.e-5 for l in range(3)):
                    cross.append(hit)
        if len(cross)<2:
            out["unresolved"]+=1
            continue
        hit=sum(cross,Vector())/len(cross)
        out["tested"]+=1
        angle=math.atan2(hit.y,hit.x)
        exposed=False
        for side in (0.,-.55,.55,-1.12,1.12):
            for tilt in (.20,0.,.6):
                direction=Vector((math.cos(angle+side),math.sin(angle+side),tilt)).normalized()
                start=hit+.01*direction
                if skin.ray_cast(start,direction,500.)[0] is None and base.ray_cast(start,direction,500.)[0] is None:
                    exposed=True
                    break
            if exposed:break
        if exposed:
            out["visible"]+=1
            out["largest_visible_prior_gap_cm"]=max(float(dist[k]),out["largest_visible_prior_gap_cm"])
            if distinct[k]:
                out["visible_new_island_pairs"]+=1
                out["largest_visible_new_island_gap_cm"]=max(float(dist[k]),out["largest_visible_new_island_gap_cm"])
    return out


def islands(vertices,faces):
    # Weld duplicated UV/normal splits for classification only. Indices in
    # the tested BVHs and imported geometry are never changed.
    _,remap=np.unique(np.round(vertices[:,:3],4),axis=0,return_inverse=True)
    parent=list(range(len(vertices)))
    def find(i):
        while i!=parent[i]:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    for a,b,c in remap[faces].tolist():
        root=find(a)
        parent[find(b)]=root
        parent[find(c)]=root
    return np.array([find(i) for i in remap[faces[:,0]]])


def sweep(l,rl,keys):
    v,bf=read("body",l)
    v,bf=compact(v,bf[np.min(v[bf,2],axis=1)<267])
    roots,rf=read("roots",rl)
    body_parts=islands(v,bf)
    root_parts=islands(roots,rf)
    high=roots[rf,2].max(1)>32
    root_parts=root_parts[high]
    roots,rf=compact(roots[:,:3],rf[high])
    # The six hanging chains and waist reference are taken from the actual
    # stationary V10 tuck, including non-uniform bone scales and LOD weights.
    settled=skin(v,rest)
    neutral=(np.column_stack((settled,np.ones(len(v))))@np.linalg.inv(mat[rest,mid]))[:,:3]
    n=(v.shape[1]-3)//2
    rigid=np.isin(v[:,3:3+n].astype(int),[mid]+[i for i,b in enumerate(bones) if b.startswith("root_")])
    rigid=np.all(rigid | (v[:,3+n:]==0),axis=1)
    below=settled[:,2]<185.
    crown_tri=bf[(rigid&below)[bf].all(axis=1)]
    sx,sy=bf.tolist(),rf.tolist()
    ybase=bvh(roots,sy)
    report=[]
    for i in keys:
        row=rows[i]
        k=np.asarray(row["wpo"])
        p=skin(v,i)
        cur=unbend(p,row)
        ground=follow(roots,k)
        inv=np.linalg.inv(np.eye(3)+k[1:])
        straight=(p-k[0])@inv
        # Non-root bones retain their own authored eye/crown movement.
        # Below the waist, compare against the settled, rigid V10 posture.
        q=neutral@mat[i,mid,:3,:3]+mat[i,mid,3,:3]
        straight[rigid]=(q[rigid]-k[0])@inv
        original=set(bvh(straight,sx).overlap(ybase))
        body_bvh=bvh(cur,sx)
        ground_bvh=bvh(ground,sy)
        bent=set(body_bvh.overlap(ground_bvh))
        added=bent-original
        pair_list=sorted(added)
        clearance,dist=separation(pair_list,bf,rf,straight,roots)
        existing={(body_parts[m],root_parts[n]) for m,n in original}
        isolated={(m,n) for m,n in added if (body_parts[m],root_parts[n]) not in existing}
        exposed=exposure(pair_list,dist,bf,rf,cur,ground,body_bvh,ground_bvh,isolated)
        f1,n1=strain(straight,cur,crown_tri)
        f2,n2=strain(roots,ground,rf)
        delta=np.linalg.norm(cur-follow(straight,k),axis=1)
        report.append(dict(action=row["action"],frame=i,yaw=row["yaw"],neutral_pairs=len(original),posed_pairs=len(bent),
            new_pairs=overlap_stats(added,bf,rf,straight,roots),
            prior_clearance_max_p99_cm_over1mm_over5mm=clearance,exposure=exposed,
            lost_pairs=overlap_stats(original-bent,bf,rf,straight,roots),
            ground_stretch99=f2,body_stretch99=f1,ground_flips=n2,body_flips=n1,
            body_match_cm=float(delta[rigid].max()),
            root_interpolation_cm=bend_error(roots,k,rf),
            body_interpolation_cm=bend_error(straight,k,crown_tri)))
    return dict(body_lod=l,root_lod=rl,samples=report)


cross_lod="--cross-lod" in sys.argv
quick="--quick" in sys.argv or cross_lod
selected=choose(quick)
report=[]
levels=[(l,r) for l in range(4) for r in range(3)] if cross_lod else [(l,min(l,2)) for l in range(1 if quick else 4)]
for l,rl in levels:
    result=sweep(l,rl,selected)
    report.append(result)
    print(l,len(selected),result["samples"][0],flush=True)
    (OUT/("lod_pairs.json" if cross_lod else "probe.json" if quick else "contact.json")).write_text(json.dumps(report,indent=2),encoding="utf8")
