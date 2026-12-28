"""Fit corrective deltas against native skin weights and three intermediate poses.
Projection constrains only the neighbourhood of a fold. Contact outside the wrist stays fixed.
"""
import numpy as np
from scipy.spatial.transform import Rotation
from sculpt import geom,unit
def adjust(a,p,n,shapes,sides):
    sign=np.sign((geom(p,a.t)*n.mean(1)).sum())
    info={}
    for s in sides:
        def joint(b):return np.array(a.bones[b+'_'+s]['t'])
        hand=joint('hand')
        rows=np.flatnonzero((np.linalg.norm(p-hand,axis=1)<7.5)[a.t].all(axis=1))
        u,t=np.unique(a.t[rows],return_inverse=True)
        t=t.reshape(-1,3);x=p[u]-hand
        f=unit(joint('middle_01')-hand)
        r=joint('index_metacarpal')-joint('pinky_metacarpal')
        r=unit(r-(r@f)*f);z=np.cross(f,r)
        chain={a.bones['hand_'+s]['index']}
        for b in a.bones.values():
            if b['parent'] in chain:chain.add(b['index'])
        v=a.v[u];w=(v['w']*np.isin(v['bone'],list(chain))).sum(1)
        _,link=np.unique(a.p[u].round(4),axis=0,return_inverse=True)
        size=link.max()+1
        refarea=np.linalg.norm(geom(x,t),axis=1)
        for name,axis,ang in [('FlexA',r,40),('FlexB',r,-40),('Radial',z,20),('Ulnar',z,-35)]:
            key='JC_Wrist'+name+'_'+s.upper()
            if key not in shapes:continue
            d=shapes[key][u].copy()
            tests=[]
            for factor in (1.,.77,.52,.28):
                rot=Rotation.from_rotvec(axis*np.radians(ang*factor)).as_matrix()
                mat=np.eye(3)+w[:,None,None]*(rot-np.eye(3))
                normal=unit(np.einsum('ntij,ntj->nti',mat[t],n[rows]).mean(1))*sign
                tests.append((factor,mat,normal))
            delta=np.zeros((size,3))
            start=[];stop=[]
            for it in range(96):
                cnt=0
                for factor,mat,normal in tests:
                    current=np.einsum('nij,nj->ni',mat,x+(d+delta[link])*factor)
                    faces=geom(current,t)
                    proj=np.sum(faces*normal,axis=1)
                    bound=np.maximum(np.linalg.norm(faces,axis=1)*.075,refarea*.09)+1.e-5
                    pick=np.flatnonzero(proj<bound)
                    cnt+=len(pick)
                    if not it:start.append(int((proj<=0).sum()))
                    if not len(pick):continue
                    ids=t[pick];tri=current[ids];b=normal[pick]
                    grad=np.cross(tri[:,[1,2,0]]-tri[:,[2,0,1]],b[:,None])
                    grad=np.einsum('nkji,nkj->nki',mat[ids],grad)*factor
                    err=(bound[pick]-proj[pick])*1.32
                    step=grad*(err/(np.square(grad).sum((1,2))+1e-12))[:,None,None]
                    contrib=np.zeros_like(delta)
                    np.add.at(contrib,link[ids],step)
                    delta+=contrib/np.maximum(np.bincount(link[ids].ravel(),minlength=size)[:,None],1)
                    delta*=np.minimum(1.,.32/np.maximum(np.linalg.norm(delta,axis=1),1.e-9))[:,None]
                if not cnt:break
            for factor,mat,normal in tests:
                current=np.einsum('nij,nj->ni',mat,x+(d+delta[link])*factor)
                stop.append(int(((geom(current,t)*normal).sum(1)<0).sum()))
            shapes[key][u]+=delta[link]
            info[key]=[sum(start),sum(stop),float(np.linalg.norm(delta,axis=1).max())]
    return info
