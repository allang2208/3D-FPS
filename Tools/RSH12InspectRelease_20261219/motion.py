"""Author a view-space support release for RSh-12 only. Distances in armature metres."""
import os,json,math,sys
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as Q
from scipy.interpolate import CubicSpline
T=Path(__file__).resolve().parent;P=T.parents[1];D=P/'Work'/T.name
prod=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
art=prod/'SourceAssets/Weapons'/T.name;batch=prod/T.name/'R1'
F=P/'SourceAssets/RSH12Foregrips20261004'
families=('vertical','prism','canted','angled')
R=dict(np.load(D/'rig.npz'));ns=R['names'].tolist();I=ns.index;J=R['pa']
rest=R['rest'].astype('d')
g,h,cl,u,l,ik=map(I,['WPN_root','hand_l','clavicle_l','upperarm_l','lowerarm_l','ik_hand_l'])
digits=('thumb','index','middle','ring','pinky')
fingers=[i for i,n in enumerate(ns) if n.endswith('_l') and n.startswith(digits)]
chain=[i for i,n in enumerate(ns) if n.endswith('_l') and n.startswith(digits+('hand','upperarm','lowerarm','clavicle','ik_hand'))]
def pos(x):return x[...,:3,3]
def rot(x):return x[...,:3,:3]
def unit(x):return x/np.maximum(1e-11,np.linalg.norm(x,axis=-1,keepdims=True))
def eye(q=np.eye(3),p=np.zeros(3)):
    b=np.broadcast_shapes(np.shape(q)[:-2],np.shape(p)[:-1])
    x=np.broadcast_to(np.eye(4),b+(4,4)).copy();x[...,:3,:3]=q;x[...,:3,3]=p
    return x
def s(a,b,t):
    q=np.clip((t-a)/(b-a),0,1)
    return q*q*q*(10+q*(-15+6*q))
def mix(x,y,t):return x+(y-x)*np.asarray(t)[...,None]
def inv(x):return np.linalg.inv(x)
def between(x,y):
    x=unit(x);y=unit(y);v=np.cross(x,y)
    return Q.from_rotvec(unit(v)*np.arctan2(np.linalg.norm(v,axis=-1),np.sum(x*y,axis=-1))[...,None]).as_matrix()
def turn(x,y,t):
    b=np.broadcast_shapes(x.shape[:-2],y.shape[:-2],np.shape(t))
    rv=Q.from_matrix(np.broadcast_to(y@np.swapaxes(x,-1,-2),b+(3,3)).reshape(-1,3,3)).as_rotvec().reshape(b+(3,))
    return Q.from_rotvec((rv*np.asarray(t)[...,None]).reshape(-1,3)).as_matrix().reshape(b+(3,3))@x
def local(x):return inv(x[...,J,:,:])@x
def clean(x):
    a=x.copy();a[...,:3,:3]=Q.from_matrix(rot(a).reshape(-1,3,3)).as_matrix().reshape(rot(a).shape)
    return a
def matmul(r,x):return (r@x[...,None])[...,0]
def load(f):
    d=np.load(D/(f+'.npz'));return d['idle'].astype('d'),d['p'].astype('d'),d['t'].astype('d')
def create(f,fit=True):
    a,p,t=load(f);end=t[-1]
    a=clean(a);p[:,g]=clean(p[:,g])
    # One reversible reach distance, with a longer return and a real seat
    # before the end of the clip. The middle follows the body, never the barrel.
    x=np.minimum(t,(end-.075-t)*.82).clip(0,.72)
    fall=s(.10,.615,x);unroll=s(.13,.43,x);settle=s(.28,.65,x)
    free=s(.020,.222,x);leave=s(.058,.255,x)
    relax=s(.20,.51,x)
    trigger=inv(a[g])@a[h]
    angled=f=='angled';canted=f=='canted'
    # Open the fingers while leaving enough room between knuckles and the
    # rail. The canted grip has its long axis running outwards and down.
    if angled:
        offset=np.stack([.061*leave,.050*free,-.044*free-.047*leave],1)
    elif canted:
        offset=np.stack([.035*free+.089*leave,.019*leave,-.025*free-.050*leave],1)
    else:
        offset=np.stack([.021*free+.087*leave,.019*leave,-.012*free-.062*leave],1)
    tracked=p[:,g]@trigger
    departure=pos(tracked)+matmul(rot(p[:,g]),offset)
    # Relax into a low, slightly bent position well below the game frustum.
    # Dampen the last few centimetres along a short inward arc.
    home=np.array([.282 if angled else .236,-.242,-.568])
    wrist=mix(departure,home,fall)
    adjust=None
    if fit and (D/(f+'_offsets.npz')).exists():
        adj=np.load(D/(f+'_offsets.npz'))
        times=adj['time']
        sample=np.clip(x,0,times[-1])
        adjust=CubicSpline(times,adj['angles'],axis=0,bc_type='clamped')(sample)
        shift=CubicSpline(times,adj['shift'],axis=0,bc_type='clamped')(sample)
        wrist+=matmul(rot(p[:,g]),shift)
    arc=np.sin(np.pi*fall)
    wrist[:,0]+=.012*arc
    wrist[:,2]-=.023*arc
    wrist[:,1]+=.018*arc
    shoulder=mix(pos(a[u]),np.array([.214,.014,-.172]),s(.055,.54,x))
    shoulder+=np.column_stack([.013*arc,.003*arc,-.012*arc])
    # Keep the same bend branch from grip to rest. The original lower arm
    # is the pole at the seated end, then elbow leads out and follows down.
    # Parallel transport the signed bind-pose elbow plane; projecting a
    # moving pole onto a nearly straight arm can flip the elbow in one step.
    idle_axis=unit(pos(a[h])-pos(a[u]))
    v=pos(a[l])-pos(a[u])
    bend=unit(v-idle_axis*(v@idle_axis))
    A=np.linalg.norm(pos(a[u])-pos(a[l]));B=np.linalg.norm(pos(a[l])-pos(a[h]))
    aim=unit(wrist-shoulder)
    d=np.linalg.norm(wrist-shoulder,axis=1)
    # Shift the collar only if the fitted hand lies past the reach sphere.
    excess=np.maximum(0,d-A-B+.0006)
    shoulder+=aim*excess[:,None]
    d-=excess
    elbow_plane=matmul(between(idle_axis,aim),bend)
    loosen=np.deg2rad((0 if angled else -16)*s(.15,.61,x))
    elbow_plane=matmul(Q.from_rotvec(aim*loosen[:,None]).as_matrix(),elbow_plane)
    along=(A*A-B*B+d*d)/(2*d)
    elbow=shoulder+aim*along[:,None]+elbow_plane*np.sqrt(np.maximum(0,A*A-along*along))[:,None]
    p[:,cl]=a[cl];p[:,cl,:3,3]+=shoulder-pos(a[u])
    for stem,b0,b1,pt0,pt1 in [('upperarm',u,l,shoulder,elbow),('lowerarm',l,h,elbow,wrist)]:
        q=between(pos(a[b1])-pos(a[b0]),pt1-pt0)
        p[:,b0]=eye(q@rot(a[b0]),pt0)
        for suffix in ('01','02'):
            j=I(stem+'_twist_'+suffix+'_l')
            p[:,j]=eye(q@rot(a[j]),pt0+matmul(q,pos(a[j])-pos(a[b0])))
    # Continue forearm orientation through release. Ease the palm toward
    # the forearm axis rather than transferring the barrel's inspection roll.
    carried=q@rot(a[h])
    forward=unit(wrist-elbow)
    neutral=between(carried[:,:,0],forward)@carried
    neutral=turn(carried,neutral,.83*settle)
    p[:,h]=eye(turn(rot(tracked),neutral,unroll),wrist)
    if adjust is not None:
        p[:,h,:3,:3]=rot(p[:,h])@Q.from_rotvec(adjust[:,0]).as_matrix()
    p[:,ik]=p[:,h]
    al=local(a);rl=local(rest)
    for j in fingers:
        k=ns[j].split('_')[0];link=J[j]
        phase={'index':.010,'middle':.006,'ring':.002,'pinky':0.,'thumb':0.}[k]
        if k=='thumb':
            # Abduct at the base to clear the rear face before translating
            # sideways. Do not lever the end joint over the rail.
            open_amt=s(.0,.114,x)*(1-.76*relax)
            loc=rot(al[j])
            if ns[j]=='thumb_01_l':
                axis=np.array([-.02,.20,-1.]) if not angled else np.array([.0,-.45,-1.])
                swing=Q.from_rotvec(unit(axis)*math.radians(37. if not angled else 9.)*open_amt[:,None]).as_matrix()
                rr=rot(a[h]).T@swing@rot(a[h])@loc
            else:
                rr=turn(loc,rot(rl[j]),open_amt*.47)
        else:
            joint=ns[j].split('_')[1]
            if joint=='metacarpal':rr=rot(al[j])
            else:
                i=int(joint)-1
                start=phase+[.010,.002,.0][i]
                weight=s(start,.130+phase-.009*i,x)
                goal=[7.,14.,9.][i]+{'pinky':4,'ring':2,'middle':1,'index':0}[k]
                bent=rot(rl[j])@Q.from_euler('z',goal,degrees=True).as_matrix()
                relaxed=rot(rl[j])@Q.from_euler('z',goal+[11.,14.,8.][i],degrees=True).as_matrix()
                rr=turn(rot(al[j]),turn(bent,relaxed,relax),weight)
        if adjust is not None:
            rr=rr@Q.from_rotvec(adjust[:,1+fingers.index(j)]).as_matrix()
        p[:,j]=p[:,link]@eye(rr,pos(al[j]))
    return p,t
if __name__=='__main__':
    for fam in families:
        p,t=create(fam)
        np.savez(D/('take_'+fam+'.npz'),p=p,t=t)
        print(fam,'frames',len(t),'left hand',np.round(pos(p[[0,8,14,21,28,39,140,262,278,293],h])*100,1).tolist(),flush=True)
