"""Drowned Nun R5. Rest locations in mm, Z up, character looks toward -Y.
Centreline stations come from the R4 A pose. Side and tip locations use each hand's
own mesh. All bind weights use four or fewer linear influences, also in Blender."""
from pathlib import Path
import json,os
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
W=Path(os.environ['DN_WORK']); A=W/'Author'; B=Path(os.environ['DN_BASE'])
src=np.load(W/'patterns.npz')
pieces=json.loads((W/'patterns.json').read_text())
BODY='DN4_DressedBody'
V=src[BODY]; E=src[BODY+'|edge']
def piece(start):return next(x['name'] for x in pieces if x['name'].startswith(start))
def smooth(a,b,x):
    u=np.clip((x-a)/(b-a),0.,1.)
    return u*u*(3.-2.*u)
def unit(p):return p/max(1.e-10,np.linalg.norm(p))
def segment(v,a,b):return ((v-a)@(b-a))/np.dot(b-a,b-a)
def mirror(p,s):return np.array(p,dtype=float)*[s,1,1]
bones={}; curl={}; twist={}; hands={}
def bone(name,parent,a,b,group='Body',roll=(0,-1,0)):
    bones[name]=dict(parent=parent,head=np.array(a).tolist(),tail=np.array(b).tolist(),axis=np.array(roll).tolist(),group=group)
    return name
def chain(names,parent,pts,group,axis=(0,-1,0)):
    for n,a,b in zip(names,pts,pts[1:]):parent=bone(n,parent,a,b,group,axis)
spine=['pelvis','spine_01','spine_02','spine_03','neck_01','head']
bone('root','',(0,0,0),(0,125,0),'Body',(0,0,1))
chain(spine,'root',[(0,39,957),(0,35,1080),(0,10,1246),(0,33,1412),(0,59,1585),(0,45,1680),(0,25,1882)],'Body')
legs=np.array([(93,35,957),(94,23,544),(107,42,96),(115,-84,34),(116,-157,20)],float)
arms=np.array([(31,49,1523),(164,56,1523),(257,64,1258),(367,5,974),(390,-5,883)],float)
sides={1:'_l',-1:'_r'}
# MCP/PIP/DIP and end, except thumb CMC/MCP/IP/end. Metacarpal roots below wrist.
stations={
 'thumb':[(356,-18,945),(346,-40,905),(344,-46,877),(344,-47,850)],
 'index':[(386,-37,884),(392,-48,839),(388,-51,808),(383,-52,784)],
 'middle':[(393,-15,883),(399,-20,829),(389,-21,796),(380,-21,764)],
 'ring':[(391,6,881),(395,6,837),(381,8,808),(369,10,781)],
 'pinky':[(389,26,880),(392,31,846),(383,34,826),(374,35,806)]}
palms={'index':(373,-19,959),'middle':(376,-6,961),'ring':(375,8,958),'pinky':(371,21,952)}
flex={'thumb':[38,49,58],'index':[70,93,59],'middle':[76,98,62],'ring':[80,98,65],'pinky':[81,95,68]}
def fit_hand(s):
    local=mirror(V,s)
    x,y,z=local.T
    u,v=E[(x[E]>310).all(1)&(z[E]<976).all(1)].T
    out={}
    for name,guide in stations.items():
        g=np.array(guide,float)
        # Intersect finger rings with transverse planes, dropping the far side of the web.
        # Reconstruct each local centre from opposing sides, not vertex density.
        for i in (1,2):
            hits=[]
            for h in g[i,2]+np.array([-3,0,3]):
                sel=(z[u]<h)!=(z[v]<h);a=u[sel];b=v[sel]
                f=(h-z[a])/(z[b]-z[a])
                q=local[a,:2]*(1.-f[:,None])+local[b,:2]*f[:,None]
                q=q[np.linalg.norm(q-g[i,:2],axis=1)<(14 if name=='thumb' else 13)]
                if len(q)>4:hits.append(.5*(q.min(0)+q.max(0)))
            if hits:g[i,:2]=np.median(hits,axis=0)
        d=np.linalg.norm(local[:,:2]-g[-1,:2],axis=1)
        tip=z[(d<12)&(z>g[-1,2]-10)].min()
        cap=local[(d<12)&(z<=tip+5)&(z>=tip)]
        g[-1]=[*((cap[:,:2].min(0)+cap[:,:2].max(0))*.5),tip]
        out[name]=g
    return out
for s,side in sides.items():
    side_group='Arm '+side[-1].upper()
    a=mirror(arms,s); l=mirror(legs,s)
    chain([n+side for n in ['thigh','calf','foot','ball']],'pelvis',l,'Leg '+side[-1].upper())
    chain([n+side for n in ['clavicle','upperarm','lowerarm','hand']],'spine_03',a,side_group,(0,-1,0))
    # Segment helpers are siblings of the driven segment to keep the FK chain clean.
    for label,parent,source,h,t,amt,axis in [
        ('elbow_flex','upperarm','lowerarm',a[2],a[2]*.76+a[3]*.24,.5,'XYZ'),
        ('knee_flex','thigh','calf',l[1],l[1]*.8+l[2]*.2,.5,'XYZ'),
        ('lowerarm_twist_01','lowerarm','hand',a[2]*.55+a[3]*.45,a[2]*.34+a[3]*.66,.36,'Y'),
        ('lowerarm_twist_02','lowerarm','hand',a[2]*.19+a[3]*.81,a[3],.76,'Y')]:
        helper=bone(label+side,parent+side,h,t,'Volume')
        twist[helper]=dict(source=source+side,influence=amt,axis=axis)
    hands[s]=fit_hand(s)
    for name,g in hands[s].items():
        parent='hand'+side
        if name!='thumb':
            parent=bone(name+'_metacarpal'+side,parent,mirror(palms[name],s),mirror(g[0],s),'Palm '+side[-1].upper(),(-s,0,0))
        for j in range(3):
            # Positive local X closes either hand. Thumb sweeps across the palm.
            axis=mirror([(-.60,-.17,.12),(-.45,.92,-.05),(-.28,.98,0)][j],s) if name=='thumb' else mirror((-1.,{'index':.09,'middle':.035,'ring':-.05,'pinky':-.14}[name],0.),s)
            parent=bone(name+'_%02d'%(j+1)+side,parent,mirror(g[j],s),mirror(g[j+1],s),'Digits '+side[-1].upper(),axis)
            curl[parent]=dict(control='hand'+side,finger=name,limit=flex[name][j],segment=j+1,side=s)
    bone('grip'+side,'hand'+side,mirror((354,-5,885),s),mirror((354,34,887),s),'Sockets',(0,0,1))
# Accessory pivots follow the supporting layer. Gaps are intentional: offsets are local.
for s,side in sides.items():
    chain(['sleeve_%02d'%i+side for i in range(1,4)],'lowerarm'+side,
          mirror([(318,95,1100),(366,113,886),(407,131,642),(455,128,375)],s),'Drape')
    chain(['skirt_%02d'%i+side for i in range(1,3)],'thigh'+side,
          mirror([(95,22,550),(121,25,294),(150,27,42)],s),'Drape')
    twist['skirt_01'+side]=dict(source='calf'+side,influence=.64,axis='XYZ')
chain(['train_01','train_02','train_03'],'pelvis',[(0,136,955),(0,199,480),(-35,293,122),(-220,776,19)],'Drape')
chain(['mantle_01','mantle_02'],'spine_03',[(0,144,1542),(0,227,1303),(0,275,1010)],'Drape')
chain(['veil_01','veil_02','veil_03'],'spine_03',[(0,168,1575),(0,295,1370),(0,354,1104),(0,382,878)],'Drape')
dev=src[piece('Devotional')]
pivot=dev[:5].mean(0)
chain(['bail','reliquary'],'spine_03',[pivot,pivot+[0,-12.4,-22.9],pivot+[0,-22,-94]],'Accessories')
trim=src[piece('Turned edge')]
def comps(k):
    v=src[k];e=src[k+'|edge']
    n,group=connected_components(coo_matrix((np.ones(len(e)),e.T),shape=(len(v),)*2),directed=False)
    return sorted((np.flatnonzero(group==i) for i in range(n)),key=lambda t:t[0])
tie=comps(piece('Turned edge'))
for i,j in [(1,18),(2,22)]:
    bone('cord_0'+str(i),'spine_02',trim[tie[j][:4]].mean(0),trim[tie[j+1]].mean(0),'Accessories')
ids={n:i for i,n in enumerate(bones)}
def one(n):return np.eye(1,len(ids),ids[n])[0]
def mix(a,b,t):
    t=np.asarray(t)[...,None]
    return a+(b-a)*t
def bands(v,labels,centres,widths):
    w=one(labels[0])
    for n,c,b in zip(labels[1:],centres,widths):
        w=mix(w,one(n),smooth(c-b,c+b,v))
    return w
def limited(w):
    ix=np.argsort(-w,axis=1,kind='stable')[:,:4]
    x=np.take_along_axis(w,ix,1);x[x<.0002]=0
    return ix.astype('u2'),(x/x.sum(1,keepdims=True)).astype('f')
def torso(v):
    return bands(v[:,2],spine,[1075,1246,1417,1594,1673],[85,87,93,52,40])
def shoulder(v,side):
    x,y,z=v.T
    clav=smooth(47,146,x)*smooth(1373,1509,z)*smooth(1645,1575,z)
    return mix(torso(v),one('clavicle'+side),clav)
def arm_w(v,side,kind='body'):
    x,y,z=v.T
    a=segment(v,arms[1],arms[2]);b=segment(v,arms[2],arms[3])
    t=.5*(a-1+b)
    w=bands(t,[n+side for n in ('upperarm','elbow_flex','lowerarm')],[-.082,.082],[.165,.165])
    w=mix(shoulder(v,side),w,smooth(-.21,.305,a+.0023*(x-157)))
    rate=.54 if kind=='Sleeve' else 1.
    bend=bands(b,['lowerarm'+side,'lowerarm_twist_01'+side,'lowerarm_twist_02'+side],[.32,.66],[.24,.23])
    w=mix(w,bend,rate*smooth(.10,.32,b))
    if kind=='Sleeve':
        drape=bands(-z,['sleeve_01'+side,'sleeve_02'+side,'sleeve_03'+side],[-886,-642],[116,124])
        t=smooth(1124,915,z+np.clip((76-y)*1.08,-70,100))
        return mix(w,drape,t)
    wrist=(v-arms[3])@unit(unit(arms[3]-arms[2])+unit(arms[4]-arms[3]))
    return mix(w,one('hand'+side),smooth(-38,30,wrist)*(.35 if kind=='Cuff' else 1.))
def leg_w(v,side):
    k=(v-legs[1])@unit(legs[2]-legs[0])
    w=bands(k,[n+side for n in ('thigh','knee_flex','calf')],[-31,31],[65,65])
    w=mix(w,one('foot'+side),smooth(-45,42,(v-legs[2])@unit(unit(legs[2]-legs[1])+unit(legs[3]-legs[2]))))
    return mix(w,one('ball'+side),smooth(-23,23,(v-legs[3])@unit(legs[4]-legs[3])))
def hand_w(v,edges,s,base):
    """Solve connected finger islands below the web, blend only in palm & commissures."""
    side=sides[s];x,y,z=v.T
    m=hands[s]; d=[];fw=[]
    for n,g in m.items():
        e=[]; f=[]
        for i in range(3):
            a,b=g[i:i+2];u=segment(v,a,b)
            e.append(np.linalg.norm(v-(a+np.clip(u,0,1)[:,None]*(b-a)),axis=1))
            direction=unit(b-a) if not i else unit(unit(b-a)+unit(a-g[i-1]))
            f.append((v-a)@direction)
        # Extend into the palm along the metacarpal fan. Keep thumb opposition separate.
        a=palms.get(n,(362,-5,967));b=g[0]
        e.append(np.linalg.norm(v-(a+np.clip(segment(v,a,b),0,1)[:,None]*(b-a)),axis=1))
        d.append(np.min(e,axis=0))
        thumb=n=='thumb'
        w=one('hand'+side) if thumb else mix(one('hand'+side),one(n+'_metacarpal'+side),.88*smooth(961,903,z))
        for j,h in enumerate([31,14,12] if thumb else [21,12.7,10.5]):
            w=mix(w,one(n+'_%02d'%(j+1)+side),smooth(-h,h,f[j]))
        fw.append(w)
    d=np.stack(d,axis=1)
    # Harmonic relaxation on actual edges only. Each finger below the split is a hard boundary.
    scale=np.interp(z,[861,878,902,954],[2,6.5,11,17])
    dist=d*d;score=np.exp(-(dist-dist.min(1)[:,None])/(2*scale[:,None]**2))
    score[:,0]*=1.-smooth(351,379,x)*smooth(957,906,z)
    score[:,0]+=1.e-14
    score/=score.sum(1,keepdims=True)
    fixed=(z<864)|((z<900)&(x<360)&(y<-29))
    score[fixed]=np.eye(5)[np.argmin(d[fixed],axis=1)]
    i,j=edges.T
    g=coo_matrix((1/np.maximum(.7,np.linalg.norm(v[i]-v[j],axis=1)),(i,j)),shape=(len(v),)*2).tocsr()
    g=g+g.T
    scale=np.maximum(1.e-6,np.asarray(g.sum(1)))
    c=(~fixed)[:,None]*.64
    a=score.copy()
    for _ in range(9):score=(1-c)*a+c*(g@score/scale)
    score/=score.sum(1,keepdims=True)
    result=np.einsum('nk,kni->ni',score,np.array(fw))
    return mix(base,result,smooth(964,931,z))
def skin_body(v,edges):
    x,y,z=v.T;w=torso(v)
    for s,side in sides.items():
        local=mirror(v,s);ax=x*s
        th=(ax>=0)&(z<1025)&(ax<225)
        w[th]=mix(w[th],leg_w(local[th],side),smooth(1025,867,z[th]+.13*(ax[th]-94)))
        ar=(ax>np.interp(z,[1020,1210,1390,1480,1560,1620],[265,189,144,136,120,112]))&(z<1610)
        w[ar]=arm_w(local[ar],side)
        h=(ax>300)&(z<1014)
        ix=np.full(len(v),-1);ix[h]=np.arange(h.sum())
        w[h]=hand_w(local[h],ix[edges[h[edges].all(1)]],s,w[h])
    return w
