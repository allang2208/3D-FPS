"""Attack deformation. Same surface, UVs, finger binds and original 73 joints.
Six slave bones fill out the fold and spread pronation along the glove sleeves."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components,dijkstra
from motion import *

def refine(data):
    from scipy.spatial.transform import Rotation as Rot
    keys=list(map(str,data['keys']));parents=list(map(str,data['parent']))
    head=list(data['heads']);tail=list(data['tails'])
    actions=[n for n in data if data[n].ndim==4 and data[n].shape[2:]==(3,4)]
    new={n:[] for n in actions}
    w=np.zeros((len(data['body']),len(keys)+6),'f')
    np.put_along_axis(w,data['joint'],data['weight'],axis=1)
    v,back=np.unique(data['body'].round(4),axis=0,return_inverse=True)
    f=back[data['tri']]
    e=np.unique(np.sort(np.vstack((f[:,[0,1]],f[:,[1,2]],f[:,[0,2]])),axis=1),axis=0)
    a,b=e.T
    g=coo_matrix((np.linalg.norm(v[a]-v[b],axis=1),(a,b)),shape=(len(v),len(v))).tocsr()
    g=g+g.T
    x,y,z=v.T
    low=(y<30.6)
    adj=g.multiply(low[None,:]).multiply(low[:,None]).tocsr();adj.eliminate_zeros()
    _,part=connected_components(adj,directed=False)
    for s,k in SIDES:
        upper=keys.index('upperarm'+k);fore=keys.index('lowerarm'+k)
        cuff=keys.index('lowerarm_twist'+k);glove=keys.index('hand'+k)
        E=head[fore];U=E-head[upper];F=head[glove]-E
        group=part==part[np.argmin(np.linalg.norm(v-E,axis=1))]
        dist=dijkstra(g,indices=np.flatnonzero(group&(y>24)),min_only=True)
        # The armpit joins the chest near y=31. Use geodesic extent, not X alone.
        side=group.astype(float)
        side=np.maximum(side,np.where(y>=29,smooth(11.,2.,dist)*smooth(23,33,x*s),0))
        side*=smooth(44,34,y)*smooth(-5,2,y)
        # Avoid a hard pinching seam where the sleeve merges with the torso.
        side*=1.-smooth(28,33,y)*smooth(32,24,x*s)
        u=unit(U);l=unit(F)
        delta=v-E
        along=delta@unit(u+l)
        # The turn in the sleeve is rounder than the two rigid shafts.
        mid=smooth(-9.,-1.,along)*(1-smooth(1.,9.,along))*.79
        fore_w=smooth(-9.,9.,along)
        lower_arm=(1-mid)*fore_w
        along_f=delta@l
        a1=smooth(1.,11.8,along_f)
        a2=smooth(9.8,21.,along_f)
        a3=smooth(18.8,29.,along_f)
        mix_w=side[back,None]
        # Keep hand and finger contacts intact all the way through the old cuff transition.
        old_wrist=w[:,glove].copy()
        amount=mix_w[:,0]*(1-old_wrist)
        w*=1.-mix_w
        w[:,glove]+=old_wrist*mix_w[:,0]
        w[:,upper]+=((1-mid)*(1-fore_w))[back]*amount
        w[:,fore]+=(lower_arm*(1-a1))[back]*amount
        w[:,cuff]+=(lower_arm*a1*a2*(1-a3))[back]*amount
        helplist=[('elbow_fold',0.,mid),('sleeve_roll',.33,lower_arm*a1*(1-a2)),('cuff_roll',.87,lower_arm*a1*a2*a3)]
        for label,t,weights in helplist:
            w[:,len(keys)]=weights[back]*amount
            if label=='cuff_roll':
                # The old distal twist influence in the hand transition must go
                # to the last stage as well, or the leather rotates back on itself.
                migrate=w[:,cuff]*smooth(22,29,along_f[back])
                w[:,len(keys)]+=migrate
                w[:,cuff]-=migrate
            keys.append(label+k);parents.append('upperarm'+k if t==0 else 'lowerarm'+k)
            head.append(E+t*F);tail.append(E+(t+.14)*F)
        for n in actions:
            m=data[n];seq=[]
            for frame in m:
                e=frame[fore,:,:3]@E+frame[fore,:,3]
                ru=frame[upper,:,:3];rf=frame[fore,:,:3]
                rmid=arc(ru,rf,.50)
                # Bend relief on the outside of the leather cuff.
                lift=unit(ru@u-rf@l)*smooth(.37,1.75,np.arccos(np.clip(ru@u@(rf@l),-1,1)))*1.9 if np.linalg.norm(ru@u-rf@l)>1.e-6 else zero
                rc=frame[cuff,:,:3]
                roll1=arc(rf,rc,.53)
                roll2=arc(rf,rc,1.43 if n.startswith('Attack') else 1.)
                seq.append(np.stack([np.column_stack((rmid,e+lift-rmid@E)),np.column_stack((roll1,e-roll1@E)),np.column_stack((roll2,e-roll2@E))]))
            new[n].append(np.stack(seq))
    j=np.argpartition(-w,3,axis=1)[:,:4]
    values=np.take_along_axis(w,j,axis=1)
    values[values<.0004]=0;values/=np.maximum(values.sum(1,keepdims=True),1.e-9)
    data.update(keys=np.array(keys),parent=np.array(parents),heads=np.array(head),tails=np.array(tail),joint=j,weight=values)
    for n in actions:data[n]=np.concatenate([data[n],*new[n]],axis=1)
