"""Sculpt in cm on the accepted welded V9 source, without touching bind or grip tracks."""
from paths10 import *
sys.path.insert(0,str(ROL))
from rollout import M4Source
import numpy as np
from scipy.sparse import coo_matrix

def unit(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-9)
def ss(x):
    t=np.clip(x,0,1)
    return t*t*(3-2*t)
def bell(x,w):return np.exp(-np.square(x/w))
def geom(p,t):
    a,b,c=p[t].transpose(1,0,2)
    return np.cross(b-a,c-a)
def smoothmat(t,n):
    i=t.ravel();j=np.roll(t,-1,axis=1).ravel()
    m=coo_matrix((np.ones(len(i)),(i,j)),shape=(n,n)).tocsr()
    m+=m.T;m.data[:]=1.
    return m.multiply(1./np.maximum(m.sum(1),1.)).tocsr()
def normals(p,t,sgn):
    fn=geom(p,t)*sgn
    n=np.zeros_like(p)
    for v in t.T:np.add.at(n,v,fn)
    return unit(n)
def turn(n0,n1,v):
    k=np.cross(n0,n1)
    return unit(v+np.cross(k,v)+np.cross(k,np.cross(k,v))/np.maximum(1+(n0*n1).sum(-1,keepdims=True),1e-6))
def author():
    src=M4Source();m=src.m;J=m.joint;w=m.weld
    p=np.zeros((m.nw,3));p[w]=src.X9;t=w[m.T];adj=smoothmat(t,len(p))
    sign=np.sign((geom(p,t)*src.N9.mean(1)).sum())
    n=normals(p,t,sign); displacement=np.zeros_like(p)
    cfg=load(V9/'Work/geometry_report.json')['anatomy']['features']
    masks=m.old_masks()
    nails=np.zeros(len(p))
    for ids in t.T:np.maximum.at(nails,ids,masks[:,0])
    for s in 'lr':
        W=J('hand_'+s);fd=unit(W-J('lowerarm_'+s))
        radial=J('index_metacarpal_'+s)-J('pinky_metacarpal_'+s)
        radial=unit(radial-(radial@fd)*fd)
        dorsal=unit(np.cross(fd,radial))
        if dorsal@np.array(cfg['frame_'+s]['dorsal'])<0:dorsal*=-1
        x,y,z=((p-W)@np.array([fd,radial,dorsal]).T).T
        on=(np.linalg.norm(p-W,axis=1)<22)
        back=ss((n@dorsal+.08)/.8)
        # Soften the cuff-like step and split radial and ulnar styloids.
        d= .087*bell(x+1.55,1.58)-.046*bell(x+4.42,1.32)
        d+= .088*bell(x+1.05,.95)*bell(y+3.04,1.15)*bell(z-.64,1.5)
        d+= .061*bell(x+.35,.91)*bell(y-3.18,1.08)*bell(z-.15,1.24)
        d-= .059*bell(x-.9,1.39)*bell(y-2.45,1.)*back
        d+= .05*bell(x+7.6,4.4)*bell(y-1.7,1.12)*back
        d-= .043*bell(x+6.2,5.6)*bell(y+.92,1.65)*back
        # Thenar pad, first web, hypothenar pad. Fade before the gripping surface.
        d+=.044*bell(x-2.35,1.3)*bell(y-2.94,1.33)*bell(z+2.87,1.4)
        d+=.041*bell(x-2.83,1.55)*bell(y+3.1,1.51)*bell(z+2.2,1.54)
        d+=.029*bell(x-4.22,1.55)*bell(y-3.46,.97)*bell(z-.04,1.24)
        # Distinct knuckle arcs and extensor tendons, with intervening shallow valleys.
        for i,f in enumerate(['index','middle','ring','pinky']):
            root=J(f+'_01_'+s)
            a,b=(root-W)@fd,(root-W)@radial
            q=(y-(b*(.23+.77*x/a)+(.22-.12*i)*np.sin(x*.55)))
            d+=back*bell(x-5.1,2.74)*(.053*bell(q,.49)-.018*bell(q-.66,.50))
            d+=back*bell(x-a+.35,.81)*bell(y-b,.72)*[.088,.103,.081,.054][i]
        for f in ['index','middle','ring','pinky','thumb']:
            for j in [2,3]:
                b=J(f+'_0'+str(j)+'_'+s)
                center=np.linalg.norm(p-b,axis=1)
                # No enlargement of palm-facing pads or trigger contact.
                d+=.023*bell(center-1.05,.42)*back*ss((2.-center)/.65)
        d+=.014*nails*ss(x/4)
        displacement+=n*(d*on)[:,None]
    # Tangential rounding along faceted edges only, excluding thin web folds.
    lap=adj@p-p
    edge=np.linalg.norm(lap,axis=1)
    zone=np.minimum.reduce([np.linalg.norm(p-J('hand_'+s),axis=1) for s in 'lr'])<20.
    soften=unit(lap)*np.minimum(.028,edge*.12)[:,None]
    displacement+=soften*zone[:,None]
    for _ in range(2):displacement=.73*displacement+.27*(adj@displacement)
    # Paired thumb saddle dimples at the old atlas cut. Lift just the low point.
    for v in (10282,4746):
        assert abs(abs(p[v,0])-47.5644)<.02
        displacement[v]+=.026*n[v]
    # Keep small patch triangles facing out relative to their original surface.
    f0=unit(geom(p,t))
    for _ in range(16):
        x=p+displacement; new=normals(x,t,sign);fn=unit(geom(x,t))
        bad=((fn*f0).sum(1)<.92)|((sign*fn*new[t].mean(1)).sum(1)<.015)
        if not bad.any():break
        displacement[np.unique(t[bad])]*=.48
    x=p+displacement
    oldN=normals(p,t,sign);newN=normals(x,t,sign)
    corner=turn(oldN[t],newN[t],src.N9)
    # Retain authored nail rims. Soften the broad mannequin facets on wrist and digits.
    roll=zone[t][...,None]*(1-nails[t][...,None])*.22
    corner=unit(corner*(1-roll)+newN[t]*roll)
    fn=unit(geom(x,t))*sign
    dot=(fn*corner.mean(1)).sum(1)
    assert dot.min()>0,(dot.min(),(dot<=0).sum())
    dest=R/'Master';dest.mkdir(exist_ok=True)
    np.savez_compressed(dest/'sculpt.npz',rest=p,shape=x,delta=displacement,tri=t,normal=corner,uv=src.UV9,region=src.region)
    mag=np.linalg.norm(displacement,axis=1)*10
    report=dict(points=len(p),triangles=len(t),moved_over_01mm=int((mag>.1).sum()),max_mm=float(mag.max()),folds=int((dot<=0).sum()))
    print(report);save(dest/'sculpt.json',report)
if __name__=='__main__':author()
