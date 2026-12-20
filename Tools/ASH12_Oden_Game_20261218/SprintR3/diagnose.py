"""Reconstruct the two UE evaluators, local shortest-path blend and existing hand-relative gun mount."""
import numpy as np,sys
from pathlib import Path
T=Path(__file__).resolve().parent
sys.path.insert(0,str(T.parent/'SupportR2'))
from study import *
from functools import lru_cache
root=OUT/'SprintR3'
names,ix,par,*_=load_skel_ref('OT')
C,U,E,H,L,G,Tip=[ix[n] for n in ('clavicle_r','upperarm_r','lowerarm_r','hand_r','hand_l','WPN_root','WPN_SOCKET_Muzzle')]
def blend(q,r,alpha):
    t=alpha[:,None,None]
    s=np.where((q*r).sum(-1,keepdims=True)<0.,-1.,1.)
    z=q+t*(s*r-q)
    return z/np.linalg.norm(z,axis=-1,keepdims=True)
def pose(q,p):
    x=m.mat(m.mats(q),p)
    for i,j in enumerate(par):
        if j>=0:x[:,i]=x[:,j]@x[:,i]
    return x
@lru_cache(maxsize=15)
def take(v,k):
    z=np.load(OUT/'Tracks'/v/(k+'.npz'))
    return z['rot'].astype(float),z['pos'].astype(float)*100
def read(v,k,t):
    q,p=take(v,k)
    f=np.clip(t*60,0,len(q)-1);x=np.floor(f).astype(int);y=np.minimum(x+1,len(q)-1)
    return blend(q[x],q[y],f-x),p[x]+(p[y]-p[x])*(f-x)[:,None,None]
def join(A,B,w,fix):
    aq,ap=A;bq,bp=B
    x=pose(aq,ap);y=pose(bq,bp)
    p=ap+(bp-ap)*w[:,None,None]
    z=pose(blend(aq,bq,w),p)
    mix=lambda x,y:m.mat(m.turn(x[:,:3,:3],y[:,:3,:3],w),x[:,:3,3]+(y[:,:3,3]-x[:,:3,3])*w[:,None])
    grip=mix(m.inv(x[:,H])@x[:,G],m.inv(y[:,H])@y[:,G])
    goal=mix(x[:,H],y[:,H])
    if fix:
        if fix==1:
            adj=goal@m.inv(z[:,H])
            z[:,[C,U,E]]=adj[:,None]@z[:,[C,U,E]]
        else:
            z[:,E]=mix(x[:,E],y[:,E]);z[:,U]=mix(x[:,U],y[:,U])
            z[:,E,:3,3]=goal[:,:3,3]-m.mv(z[:,E,:3,:3],p[:,H])
            z[:,U,:3,3]=z[:,E,:3,3]-m.mv(z[:,U,:3,:3],p[:,E])
        z[:,H]=goal
    z[:,G]=z[:,H]@grip
    z[:,Tip]=z[:,G]@(m.inv(x[:,G])@x[:,Tip])
    if fix:z[:,L]=z[:,G]@mix(m.inv(x[:,G])@x[:,L],m.inv(y[:,G])@y[:,L])
    return z
def evaluate(t,v,old,fix,phase=.185,rate=.82,delay=.75):
    if old:
        w=m.smooth(0.,.3,t)
        tr=read(v,'sprint_loop',delay*rate+t*.5*rate)
        b=read(v,'super_sprint_loop',phase+t*.72)
        return join(tr,b,w,0)
    a=read(v,'sprint_loop',delay*rate+rate*t)
    b=read(v,'super_sprint_in',t*1.08)
    q=read(v,'super_sprint_loop',np.maximum(0.,t-.425)*.72)
    x=join(a,b,m.smooth(0,.28,t),fix)
    y=join(b,q,m.smooth(.425,.60,t),fix)
    return np.where((t<.425)[:,None,None,None],x,y)
def angles(z,j):
    r=z[:,j,:3,:3];return np.degrees(R.from_matrix(r[1:]@r[:-1].transpose(0,2,1)).magnitude())
def report(s,z):
    hand=z[:,H,:3,3]
    wrist=(m.inv(z[:,E])@z[:,H])[:,:3,:3]
    wrist_delta=np.degrees(R.from_matrix(wrist@wrist[0].T).magnitude())
    print(s,'maxstep',np.round([m.norm(np.diff(z[:,j,:3,3],axis=0)).max() for j in [G,H,L,Tip]],2),'gun deg',round(angles(z,G).max(),2),'max shoulder',round((z[:,U,2,3]-.82*z[:,U,1,3]).max(),1),'wrist',int(wrist_delta.max()),'hand',hand.min(0).round(1),hand.max(0).round(1))
if __name__=='__main__':
    for v in ['OT','EX','RL']:
        for i in range(3):
            t=np.arange(73)/120;z=evaluate(t,v,i==0,i)
            report(v+str(i),z)
            if v=='OT' and i:
                print('arm',z[:36:5,U,:3,3].round(1).T,'elbow',z[:36:5,E,:3,3].round(1).T)
                print('departure',m.norm((m.inv(z[:,G])@z[:,L])[:,:3,3]-(m.inv(z[0,G])@z[0,L])[:3,3])[::4].round(2))
