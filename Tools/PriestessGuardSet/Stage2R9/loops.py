"""Downsample the two regular trim profiles as rings, not as unrelated triangles.
Indices stay on the original metal, with the real side walls and corresponding loop normals.
"""
import numpy as np
import re
from scipy.spatial import cKDTree

def sample_rows(p,closed,tol,minimum):
    keep=list(range(len(p)))
    if len(keep)<=minimum:return keep
    # Remove the least bent row while constraining chord deviation on every rail.
    error=np.zeros(len(p))
    while len(keep)>minimum:
        indices=np.array(keep)
        prev=np.roll(indices,1)
        after=np.roll(indices,-1)
        q=p[indices]
        seg=p[after]-p[prev]
        diff=q-p[prev]
        t=np.clip((diff*seg).sum(-1)/np.maximum(1.e-10,(seg*seg).sum(-1)),0.,1.)
        cost=np.linalg.norm(diff-t[...,None]*seg,axis=2).max(axis=1)
        cost+=error[indices]
        if not closed:cost[0]=cost[-1]=np.inf
        best=np.argmin(cost)
        if cost[best]>tol:break
        error[prev[best]]=max(error[prev[best]],.36*cost[best])
        error[after[best]]=max(error[after[best]],.36*cost[best])
        del keep[best]
    return keep

def subgrid(t,m,n,uv,dst):
    # The surviving non-degenerate cells keep their winding and material ids.
    mapped=dst[t]
    valid=(mapped[:,0]!=mapped[:,1])&(mapped[:,1]!=mapped[:,2])&(mapped[:,2]!=mapped[:,0])
    ids=np.flatnonzero(valid)
    wedge=(ids[:,None]*3+np.arange(3))
    old=t[ids].ravel()
    new=mapped[ids].ravel()
    select=wedge.ravel()
    flat_n=n.reshape(-1,3)
    flat_u=uv.reshape(-1,2)
    corners={}
    for k,j in enumerate(t.ravel()):corners.setdefault(j,[]).append(k)
    # Use the wedge on the corresponding side of each UV seam or sharp edge.
    for j in np.flatnonzero(old!=new):
        k=select[j]
        def score(h):
            a,b=flat_u[h]-flat_u[k]
            return float(flat_n[h]@flat_n[k])-.075*min(a*a+b*b,2.)-3*(m[h//3]!=m[k//3])
        select[j]=max(corners[new[j]],key=score)
    return np.column_stack([ids,select.reshape(-1,3)]).astype('i')

def trim(n,p,t,m,nrm,uv,lod):
    count=len(p)
    wire=n.startswith('Helm_Shaft')
    chain=n.startswith('ChainLink_')
    band=re.search('Trim|Band|Roll|Lip|Recess|Gasket',n) and not re.search('Rivet|Buckle|Stud|Keeper|Boss',n)
    if wire:
        if (count-2)%6:return None
        k=(count-2)//6
        g=p[:-2].reshape(k,6,3)
        sel=sample_rows(g,False,(.088,.21,.54)[lod],(11,7,4)[lod])
        across=[0,2,4]
        target=np.arange(count)
        # End-centre vertices stay in place. Vane outlines carry the silhouette.
        red=cKDTree(g[sel].mean(1)).query(g.mean(1))[1]
        target[:-2]=(np.asarray(sel)[red,None]*6+np.repeat(across,2)).ravel()
    elif chain:
        if count!=40 or len(t)!=80:return None
        k=10
        g=p.reshape(k,4,3)
        sel=sample_rows(g,True,(.12,.28,.40)[lod],(8,6,5)[lod])
        red=cKDTree(g[sel].mean(1)).query(g.mean(1))[1]
        target=(np.asarray(sel)[red,None]*4+np.arange(4)).ravel()
    elif band:
        if count%8 or len(t) not in (2*count,2*count-4) or max(t[0])!=5:return None
        k=count//8
        if k<4:return None
        closed=len(t)==2*count
        outer=p[:4*k].reshape(k,4,3)
        inner=p[4*k:].reshape(k,4,3)
        # Both perimeters and their return are retained. The two inner
        # intermediate loop cuts lie against the parent plate.
        g=np.concatenate([outer,inner],axis=1)
        sel=sample_rows(g,closed,(.036,.099,.25)[lod],(12 if closed else 3))
        indices=np.arange(k)
        delta=np.abs(indices[:,None]-np.array(sel)[None])
        if closed:delta=np.minimum(delta,k-delta)
        red=np.array(sel)[delta.argmin(1)]
        src=red[:,None]*4
        top=([0,1,2,3] if lod==0 and ('BowlBand' in n or 'CuffBand' in n or 'ChinFlange' in n)
             else [0,1,1,3] if lod<2 else [0,0,3,3])
        target=np.r_[(src+top).ravel(),(src+[0,0,3,3]+4*k).ravel()]
    else:return None
    return subgrid(t,m,nrm,uv,target)

def omit(name,level):
    if not level:return False
    if level==1:return bool(re.search('Helm_Shaft|_SocketRivets|Buckle_Pin|_Punch|_Gasket|CuffGasket|CuffLip|CrownRivets|_Flute_|_Keeper|WristRecess',name))
    return bool(re.search('Rivet|_Stud|Buckle_(Bar|Pin)|_Keeper|_Gasket|CuffGasket|_Boss|_Punch|_Flute_|WristRecess|Helm_Shaft|NapeRoll|_Edge-?[01]|_CrownTrim|_Lame[012]Roll|SideRivet|_Hinge[01]|_SocketRivet|Arm_UpperStrap|_CuffLip|_CuisseTrim|Knee_(UpperTrim|LowerTrim|Rim|WingTrim|HingeTrim|WingLowerTrim)|Greave_.*Trim|_CalfStrap.*Buckle|_BeadRing|_PivotRing|_PivotPin|_StopRoll|_LowerTrim|Fauld_Trim|Tasset_.*Trim|Sabaton_TopTrim|Elbow_.*(Trim|Rolled)|Pend_(Rib|Prong|CrownStuds)',name))
