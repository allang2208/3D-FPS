"""Corrective animation in display coordinates. Retains the V9 topology, UVs and wrist turns."""
from pathlib import Path
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.sparse import coo_matrix,diags
from scipy.interpolate import CubicSpline,PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from field import Surface
out=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).resolve().parent.name
prev=out.parent/'DE50XViewStudy_R2_20261216'
anim=np.load(prev/'motion.npz')
bind=np.load(out/'bind.npz',allow_pickle=True)
W=bind['weights'].tolist()
F=anim['faces']
pos=anim['pos'];rot=anim['rot'];off=anim['off']
right=anim['sideR']
R=np.where(right)[0];L=np.where(~right)[0]
surface=Surface()
sides={}
def ease(a,b,x):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)
def interval(f,a,b,c,d):return ease(a,b,f)*ease(d,c,f)
def local(f):return (pos[f]-off[f])@rot[f]
def g(key):
    return np.array([sum(v for k,v in w.items() if k.startswith(key)) for w in W])
def rotation(x,y,z):return Rotation.from_euler('xyz',[x,y,z],degrees=True).as_matrix()
def adjacency():
    i,j=F.ravel(),F[:,[1,2,0]].ravel()
    a=coo_matrix((np.ones(len(i)),(i,j)),shape=(len(W),len(W))).tocsr()
    a=a+a.T;a.data[:]=1
    for name,idx in [('r',R),('l',L)]:
        d=a[idx,:][:,idx];denom=np.maximum(np.asarray(d.sum(axis=1)).ravel(),1)
        sides[name]=diags(1/denom)@d
adjacency()
def smooth(d,tag,n,m=.64):
    for _ in range(n):d+=m*(sides[tag]@d-d)
    return d
def influence(tag,*labels):
    return smooth(np.clip(g(labels)[R if tag=='r' else L],0,1)[:,None],tag,6)
def correct(p,tag,shape,n=7,bias=.035):
    result=p.copy()
    for step in range(n):
        d=shape.sample(result,False)
        use=d<bias
        if not use.any():break
        v,g=shape.sample(result[use])
        update=np.zeros_like(result)
        update[use]=(bias-v)[:,None]*g
        if step<n-1:
            spread=smooth(update.copy(),tag,5 if step<n-3 else 2)
            update=.39*update+.78*spread
        result+=update
    return result
# The right hand is expressed in the same space as the rigid illustration.
# Spread the adjustment over the hand instead of pulling individual surface points.
def strength_r(*keys):return influence('r',*keys)
def strength_l(*keys):return influence('l',*keys)
origin=local(156)[R]
def base_adjustment(p):
    x,y,z=p.T
    d=np.zeros_like(p)
    gate=(ease(19.,27.,y)*ease(37.9,33.65,y))
    d[:,1]-=gate*(.90+.33*ease(-18,-12,z))
    d[:,0]+=.23*gate
    # The web needs a continuous turn onto the two sides of the exterior.
    a=ease(29.4,33.1,y)*ease(38,35.4,y)*ease(-4.,-.75,x)*ease(5.2,1.9,x)*ease(-18.,-13.,z)
    lateral=ease(-1.9,1.6,x)
    d[:,1]-=a*(1-lateral*.64)*1.45
    d[:,0]+=a*(2.42*lateral-.18)
    d+=strength_r('index_01')*[.42,0,0]
    d+=strength_r('thumb_01')*[-.62,.64,.04]
    d+=strength_r('thumb_02')*[.87,.87,.19]
    d+=strength_r('thumb_03')*[.85,.16,.36]
    d+=strength_r('middle_02')*[.05,-.17,-.06]
    d+=strength_r('middle_03')*[.075,.50,.04]
    d+=strength_r('ring_02')*[-.22,-.14,.16]
    d+=strength_r('ring_03')*[-.06,.32,.29]
    d+=strength_r('pinky_01')*[-.26,.17,.08]
    d+=strength_r('pinky_02')*[-.50,1.06,-.09]
    d+=strength_r('pinky_03')*[-.04,.7,-.035]
    return smooth(d,'r',9)
def neutral():
    q=origin+base_adjustment(origin)
    # Continue the short-range correction into adjacent rings without rippling at the nail borders.
    guide=np.zeros_like(q)
    for i in range(10):
        pts=q+guide
        d=surface.sample(pts,False)
        use=d<.065
        dd,n=surface.sample(pts[use])
        push=np.zeros_like(q)
        push[use]=n*(.07-dd)[:,None]
        guide+=smooth(push,'r',7)
        guide=smooth(guide,'r',2)
    q=correct(q+guide,'r',surface,n=10,bias=.065)
    return q-origin
offset=neutral()
# Point tracking is done on the evaluated hand. Use a smooth rigid correction to retain finger volumes.
Rhand=local(76)[R]
def right_pose(p,f):
    target=p+offset
    return correct(target,'r',surface,n=5,bias=.043)
def softbox(x,half,rad):
    q=abs(x)-(np.array(half)-rad)
    v=q.clip(min=0)
    length=np.linalg.norm(v,axis=1)
    i=np.arange(len(x));j=q.argmax(axis=1)
    d=length+np.minimum(q[i,j],0)-rad
    v[length<.00001]=0
    v[i[length<.00001],j[length<.00001]]=1
    v*=np.sign(x);v/=np.maximum(np.linalg.norm(v,axis=1)[:,None],1e-7)
    return d,v
class Token:
    def sample(self,p,gradient=True):
        d,n=softbox(p,[1.42,2.07,4.36],.29)
        tilt=rotation(12,0,0)
        x,y=softbox((p-[0,.865,-3.87])@tilt,[1.414,2.871,.234],.17)
        m=x<d;d[m]=x[m];n[m]=(y@tilt.T)[m]
        for a,b,r in [([0,0,3.7],[1.47,2.105,.44],.18)]:
            x,y=softbox(p-a,b,r)
            m=x<d;d[m]=x[m];n[m]=y[m]
        if gradient:return d,n
        return d
token=Token()
# Artistic hand frame chosen from the V9 pose library. Preserve a single local surface frame during the carry.
rest_turn=rotation(-14.,2.,0.)
bind_c=np.array([-1.55,34.32,-27.94])
source_hand=(local(456)[L]-bind_c)@rest_turn
palm_weight=strength_l('hand_','thumb','index','pinky','middle','ring')
def closed():
    p=source_hand.copy()
    p+=np.array([.41,-.93,1.99])
    p+=strength_l('index_02','index_03')*[.31,.2,-.11]
    p+=strength_l('middle_02','middle_03')*[-.32,.44,-.18]
    p+=strength_l('ring_02','ring_03')*[.3,1.43,.22]
    p+=strength_l('pinky_02','pinky_03')*[.70,.7,-.12]
    p+=strength_l('thumb_02','thumb_03')*[-.32,-.18,-.77]
    def hold(q):
        for k in range(7):
            d,n=token.sample(q)
            delta=np.zeros_like(p);mask=(d<.6)&(palm_weight.ravel()>.5)
            delta[mask]=n[mask]*(.035-d[mask])[:,None]*.72
            q+=smooth(delta,'l',7)
        return correct(q,'l',token,9,.04)
    return hold(p)
closed_hand=closed()
# Closed, cosmetic exchange mesh. Its origin and the V9 hand share a moving coordinate frame.
end=np.array([-.11,34.56,-16.57])
timeline=np.array([
    [432,-24,12,-51, 17,-11,24],
    [441,-13,24,-42,  7,-6,19],
    [447,-7.8,31,-35,-2,-3,11],
    [453,-3.84,34.89,-29.13,-8,1,6],
    [457,-1.85,34.55,-27.58,-12,3,1],
    [462,-.56,32.96,-26.43,-13,1,-2],
    [465,-.17,32.58,-25.98,-12,0,0],
    [468,-.12,32.49,-26.22,-12,0,0],
    [470,-.11,32.95,-24.16,-12,0,0],
    [473,-.11,34.29,-17.86,-12,0,0],
    [475,*end,-12,0,0],
    [488,*end,-12,0,0]],float)
move=PchipInterpolator(timeline[:,0],timeline[:,1:],axis=0)
def controller(f):
    record=move(np.clip(f,432,488))
    return record[:3],rotation(*record[3:])
left_ref=local(76)[L]
# Ease the secondary silhouette clear of the model before the supporting pose returns.
palmmask=ease(-21.,-10.7,source_hand[:,2])[:,None]
support=np.zeros_like(left_ref)
support+=np.array([-.36,.34,-.72])
support+=strength_l('thumb_02','thumb_03')*[-1.74,.76,.4]
support+=strength_l('index_03','middle_03')*[.08,.51,-.18]
support+=strength_l('thumb_01')*[-.32,.24,.14]
support+=strength_l('index','middle','ring','pinky')*[.76,3.87,-1.0]
support+=strength_l('index_01','middle_01','pinky_01','ring_01')*[-.32,-1.15,0]
support=smooth(support,'l',9)*palmmask
def left_pose(p,f,anchor,orient):
    carry=interval(f,438,448,473,486)
    if carry>0:
        # Blend only in a wrist-aligned frame. The elbow remains on the source path.
        held=closed_hand@orient.T+anchor
        if f>467:
            floating=(held-anchor)@orient
            floating[:,2]-=ease(468,475,f)*5.92
            floating[:,0]-=.38*ease(471,476,f)
            held=floating@orient.T+anchor
        p=p+(held-p)*palmmask*carry
    a=interval(f,2,23,97,107)+interval(f,347,359,390,399)+interval(f,479,494,552,560)
    if a>0:p=p+a*support
    p+=interval(f,471,474,481,487)*palmmask*np.array([-.69,-.28,-.22])
    # Sweep clear of the other hand during release, then settle back onto the idle pose.
    p+=interval(f,476,482,487,495)*palmmask*np.array([-1.44,.37,-2.21])
    if 441<=f<=474:
        orig=(p-anchor)@orient
        adj=correct(orig,'l',token,n=6,bias=.04)
        p+=(adj-orig)@orient.T
    if f<126 or f>328:
        p=correct(p,'l',surface,n=7,bias=.056)
    return p
def animate():
    output=np.empty_like(pos)
    centers=[];turns=[]
    for f in range(len(pos)):
        p=local(f)
        a,m=controller(f)
        centers.append(a);turns.append(m)
        p[R]=right_pose(p[R],f)
        p[L]=left_pose(p[L],f,a,m)
        output[f]=(p@rot[f].T+off[f]).astype('f')
    np.savez(out/'motion.npz',pos=output,rot=rot,off=off,cam=anim['cam'],faces=F,uv=anim['uv'],sideR=right,carried=np.array(centers),turn=np.array(turns))
    print('Authored',len(output),'poses')
if __name__=='__main__':animate()
