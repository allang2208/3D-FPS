"""Pose contractor for the four Tideline studies. Work entirely in Kaitlin component space.
First pass emits articulated targets. Second pass uses the model's intermediate joint trajectories
and reapplies the exact, shared physical contacts on the actual dressed rig."""
import os,json,sys,hashlib
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from scipy.interpolate import CubicSpline,PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from directions import CASES,STEPS,KNOTS,NAMES,STYLES
from functools import lru_cache
dst=Path(os.environ['TIDE_SRC'])
garment=Path(os.environ['DN_WORK'])
rig=json.loads((garment/'Author/rig.json').read_bytes())['bones']
names=[r['name'] for r in rig]
index={s:i for i,s in enumerate(names)}
parent=[b['parent']for b in rig]
rest=np.array([q['tf'][:3]for q in rig])
ID=list(range(len(names)))
def readpose(f):
    rows=(dst/'Inputs'/('pose_%03d.csv'%f)).read_text(encoding='utf-8-sig').splitlines()
    tbl={s.split(',')[0]:list(map(float,s.split(',')[1:])) for s in rows[1:]}
    a=np.array([tbl[k] for k in names])
    rot=Rot.from_quat(a[:,:4]).as_matrix()
    return rot,np.einsum('ijk,ik->ij',rot,rest)+a[:,4:],np.array(rows[0].split(',')[1:],float)
R0,P0,case0=readpose(64)
Rwave,Pwave,_=readpose(120)
Rend,Pend,_=readpose(180)
def unit(x):return x/max(np.linalg.norm(x),1.e-9)
def smooth(x):x=np.clip(x,0.,1.);return x*x*(3.-2.*x)
def beat(t,a,b,c,d):return smooth((t-a)/(b-a))*(1.-smooth((t-c)/(d-c)))
def mat(x=0,y=0,z=0):return Rot.from_euler('xyz',[x,y,z],degrees=True).as_matrix()
def frac(R,t):return Rot.from_rotvec(Rot.from_matrix(R).as_rotvec()*t).as_matrix()
def turn(A,B):
    x,y=unit(A),unit(B);k=np.cross(x,y);d=x@y
    if d<-.99999:return Rot.from_rotvec(unit(np.cross(x,[.2,.1,.7]))*np.pi).as_matrix()
    vx=np.array([[0.,-k[2],k[1]],[k[2],0.,-k[0]],[-k[1],k[0],0.]])
    return np.eye(3)+vx+vx@vx/(1.+d)
def basis(f,s):
    f=unit(f);t=unit(np.cross(f,s));return np.stack([f,np.cross(t,f),t],axis=1)
@lru_cache(None)
def descendants(k):
    result=[]
    for i in ID:
        j=i
        while j>=0 and j!=k:j=parent[j]
        if j==k:result.append(i)
    return np.array(result)
@lru_cache(None)
def curve(i):
    a=np.asarray(CASES[i],float)
    return CubicSpline(a[:,0],a[:,1:],bc_type='clamped')
# Coordinates of the actual brass pin and its skin weights, not a guessed spine socket.
def fittings():
    d=json.loads((garment/'Game/Traveler.json').read_bytes());v=np.array(d['positions'])
    cursor=0;tips={}
    for k,n in d['sections']:
        if k=='Origami':
            ids=np.unique(d['triangles'][cursor:cursor+n]);pin=(v[ids].mean(0),d['weights'][int(ids[0])])
        if k=='Articulated_hands':
            ids=np.unique(d['triangles'][cursor:cursor+n]);tipbone=index['index_03_r']
            selected=[j for j in ids if any(a==tipbone and b>.27 for a,b in d['weights'][j])]
            if selected:
                end=rest[tipbone];axis=unit(end-rest[index['index_02_r']])
                points=v[selected];tips['index']=points[((points-end)@axis)>.92*np.max((points-end)@axis)].mean(0)
        cursor+=n
    return pin,tips.get('index',rest[index['index_03_r']]+2.05*unit(rest[index['index_03_r']]-rest[index['index_02_r']]))
pin,tip=fittings()
def analytic_ik(base,end,pole,a,b):
    axis=unit(end-base);dist=np.clip(np.linalg.norm(end-base),abs(a-b)+.05,a+b-.035)
    along=(dist**2+a*a-b*b)/(2*dist)
    norm=unit(pole-axis*(pole@axis))
    return base+axis*along+norm*np.sqrt(max(0.,a*a-along*along)),base+axis*dist
def limb_len(a,b):return np.linalg.norm(P0[index[b]]-P0[index[a]])
def actor(no,t,feedback=None):
    q=curve(no)(t);tr=q[:3].copy();yaw=q[3];cy,cp,roll=q[4:7];hy,hp,hr=q[7:10]
    diff=np.zeros((22,3)) if feedback is None else feedback[t]
    # Residuals are in cm, converted back from the SOMA axial convention.
    tr+=np.clip(diff[0]*.45,[-1.8,-1.8,-1.35],[1.8,1.8,1.35])
    cy+=np.clip((diff[16,1]-diff[17,1])*.76,-3.75,3.75)
    cp+=np.clip((diff[9,1]-diff[0,1])*.62,-2.9,2.9)
    R=R0.copy();P=P0.copy()
    def at(k):return P[index[k]]
    def rotate(k,Q):
        j=index[k];children=descendants(j)
        P[children]=P[j]+(P[children]-P[j])@Q.T;R[children]=Q@R[children]
    def orient(k,Q):rotate(k,Q@R[index[k]].T)
    def ik(knee,endname,origin,target,pole):
        j=index[origin];k=index[knee];e=index[endname]
        pivot,tip0=analytic_ik(P[j],target,pole,np.linalg.norm(P[j]-P[k]),np.linalg.norm(P[k]-P[e]))
        rotate(origin,turn(P[k]-P[j],pivot-P[j]))
        rotate(knee,turn(P[e]-P[k],tip0-P[k]))
    first,last,dx,dy,ang,high=STEPS[no]
    phase=np.clip((t-first)/(last-first),0.,1.);landing=smooth(phase)
    lift=np.sin(np.pi*phase)**2
    # Plant the right sole; toe-off and heel-first placement happen in the airborne interval only.
    foot_delta=landing*np.array([dx,dy,0.])+lift*np.array([2.,-2.,high])
    feet={'l':P0[index['foot_l']]+foot_delta,'r':P0[index['foot_r']]}
    rotate('pelvis',mat(0,0,yaw))
    offset=tr.copy()
    for side in ['r','l']:
        b='thigh_'+side;mid='calf_'+side;e='foot_'+side
        reach=limb_len(b,mid)+limb_len(mid,e)-.18
        vec=at(b)+offset-feet[side]
        depth=np.sqrt(max(reach*reach-vec[:2]@vec[:2],1.))
        offset[2]-=max(0.,vec[2]-depth)
    P[descendants(index['pelvis'])]+=offset
    for side,sgn in [('l',1.),('r',-1.)]:
        b='thigh_'+side;mid='calf_'+side;e='foot_'+side
        src=P0[index[mid]]-(P0[index[b]]+P0[index[e]])*.5
        knee=unit(src)+np.array([sgn*.18,1.,0.])*(.88*smooth(t/24.))
        if sgn>0:knee=mat(0,0,ang*landing*.72)@knee
        ik(mid,e,b,feet[side],knee)
        F=mat((-12.*np.cos(phase*np.pi))*lift if sgn>0 else 0,0,ang*landing if sgn>0 else 0)@R0[index[e]]
        orient(e,F)
    targetChest=mat(-cp,roll,cy)
    prev=mat(0,0,yaw)
    for k,wgt in [('spine_01',.07),('spine_02',.25),('spine_03',.47),('spine_04',.79),('spine_05',1.)]:
        nxt=frac(targetChest@mat(0,0,-yaw),wgt)@mat(0,0,yaw)
        rotate(k,nxt@prev.T);prev=nxt
    head=mat(hp,hr,hy)
    for k,u in [('neck_01',.34),('neck_02',.65),('head',1.)]:
        nxt=frac(head@targetChest.T,u)@targetChest
        rotate(k,nxt@prev.T);prev=nxt
    gesture=beat(t,1,23,94,141);pinHold=beat(t,30,40,45,55)
    shield=beat(t,77,89,96,109)
    rotate('clavicle_r',mat(-4*gesture,6*gesture+max(0.,q[12])*.22,-3*gesture))
    rotate('clavicle_l',mat(-2*gesture,-1.5*gesture,1.5*gesture))
    # As the right hand folds, the index pad is solved onto the head of the pin.
    pinP=sum((P[j]+R[j]@(pin[0]-rest[j]))*weight for j,weight in pin[1])
    right=at('upperarm_r')+q[10:13]
    start=smooth(t/15.)
    right=at('hand_r')*(1-start)+right*start
    hand=index['hand_r'];refForward=Pwave[index['middle_01_r']]-Pwave[hand]
    refSide=Pwave[index['index_01_r']]-Pwave[index['pinky_01_r']]
    srcHand=basis(refForward,refSide)
    # Smooth orientation through authored palm normals instead of aiming a wrist at a moving pole.
    Hj=hand_rotation(no,t,srcHand)
    pad=Hj@Rwave[hand].T@(Pwave[index['index_03_r']]+Rwave[index['index_03_r']]@(tip-rest[index['index_03_r']])-Pwave[hand])
    wrist=pinP+targetChest@np.array([0.,.76,0.])-pad
    right+=np.clip((diff[21]-diff[17])*.36,-3.4,3.4)
    right=right*(1-pinHold)+wrist*pinHold
    # Common upper beat of the veil pass stays just in front of the glass.
    pole=np.array([-1.1,-.7,-1.35])+np.clip((diff[19]-diff[17])*.024,-.16,.16)
    pole=pole*(1.-pinHold)+pinHold*np.array([-1.56,.12,-1.31])
    pre=(P0[index['lowerarm_r']]-.5*(P0[hand]+P0[index['upperarm_r']]))
    pole=unit(pre)*(1-start)+pole*start
    ik('lowerarm_r','hand_r','upperarm_r',right,pole)
    def relaxed(arm,wrist,knuckle,H):
        backward=unit(at(wrist)-at(arm))
        hand=unit(H@R0[index[wrist]].T@(P0[index[knuckle]]-P0[index[wrist]]))
        angle=np.arccos(np.clip(backward@hand,-1.,1.))
        maxangle=np.radians(50. if wrist=='hand_l' else 58.)
        if angle<=maxangle:return H
        return frac(turn(hand,backward),1.-maxangle/angle)@H
    corrected=relaxed('lowerarm_r','hand_r','middle_01_r',Hj)
    Hj=frac(corrected@Hj.T,1-pinHold)@Hj
    orient('hand_r',Hj)
    # Use the hand detail captured during the project's open-palm greeting.
    amount=beat(t,3,28,109,145)
    children=descendants(hand)[1:]
    oldQ=R[children].copy();newQ=Hj@Rwave[hand].T@Rwave[children]
    R[children]=Rot.from_rotvec(Rot.from_matrix(newQ@oldQ.transpose(0,2,1)).as_rotvec()*amount).as_matrix()@oldQ
    P[children]=(1-amount)*P[children]+amount*(P[hand]+(Pwave[children]-Pwave[hand])@(Hj@Rwave[hand].T).T)
    # Loaded side. Use the moving left D-ring rather than the origin of the mannequin.
    hip=index['pelvis']
    ring=P[hip]+R[hip]@(np.array([20.51,13.39,94.74])-rest[hip])
    brace=beat(t,5,39,88,117)
    release=smooth((t-89)/31.)
    delta=np.array([[-.3,1.4,.8],[1.1,1.4,-.6],[2.,0.,2.],[-.6,1.,.6]])[no]
    steady=ring+mat(0,0,yaw)@np.array([2.74,5.68,8.7])+delta
    resting=at('hand_l').copy()
    blend=np.array([[7.,21.,-35.],[5.,30.,-15.],[18.,23.,-22.],[-14.,31.,-8.]])[no]
    after=at('upperarm_l')+blend
    left=resting*(1.-brace)+steady*brace
    left=left*(1.-release)+after*release
    left+=np.clip((diff[20]-diff[16])*.15,-2.,2.)*(1.-brace)
    poleL=unit(P0[index['lowerarm_l']]-.5*(P0[index['hand_l']]+P0[index['upperarm_l']]))
    poseL=mat(0,0,yaw*.62)@np.array([1.,.38*brace-.31*(1.-brace),-.79])
    ik('lowerarm_l','hand_l','upperarm_l',left,(1.-start)*poleL+start*poseL)
    L0=R0[index['hand_l']]
    dleft=P0[index['middle_01_l']]-P0[index['hand_l']]
    ldir=mat(0,0,yaw)@unit(np.array([-.29,-.39,-.91]))
    finaldir=[[.1,.16,-1.],[.12,.9,.49],[.89,.42,-.3],[-.86,.46,.46]][no]
    ldir=unit(ldir*brace+unit(dleft)*(1.-brace))
    ldir=unit(ldir*(1.-release)+np.array(finaldir)*release)
    orient('hand_l',relaxed('lowerarm_l','hand_l','middle_01_l',turn(dleft,ldir)@L0))
    pad0=at('index_03_r')+R[index['index_03_r']]@(tip-rest[index['index_03_r']])
    return R,P,pinP,pad0
@lru_cache(None)
def rotations(no):
    rows=np.asarray(CASES[no],float)
    j=index['hand_r'];s=basis(Pwave[index['middle_01_r']]-Pwave[j],Pwave[index['index_01_r']]-Pwave[index['pinky_01_r']])
    # Parallel transport the hand along its arc. Specify roll only where the
    # choreography calls for it, so the palm never flips to follow a pole.
    sample=np.arange(144); vec=rows[:,14:17].copy()
    anchor=R0[j]@Rwave[j].T@s
    vec[0]=anchor[:,0]
    vec[rows[:,0]==42]=unit(np.array([1.,.275,.405]))
    direction=CubicSpline(rows[:,0],vec,bc_type='clamped')(sample)
    direction/=np.linalg.norm(direction,axis=1,keepdims=True)
    orient=[anchor]
    for f in range(1,len(sample)):
        orient.append(turn(direction[f-1],direction[f])@orient[-1])
    keys=[0,42,92,143]
    bank=[.0]
    for f,side in zip(keys[1:],([-.18,.09,1.],[-.22,.08,1.],[.12,.89,.42])):
        local=orient[f].T@np.array(side)
        delta=np.arctan2(local[2],local[1])
        bank.append(delta)
    roll=CubicSpline(keys,np.unwrap(bank),bc_type='clamped')(sample)
    return np.array(orient)@Rot.from_rotvec(np.stack([roll,roll*0,roll*0],1)).as_matrix()@s.T@Rwave[j]
def hand_rotation(no,t,_s):return rotations(no)[t]
def anchors():
    for no,knots in enumerate(KNOTS):
        poses=[actor(no,t)for t in knots]
        np.savez_compressed(dst/'Guides'/f'g{no}.npz',keys=knots,positions=np.array([p[1] for p in poses]),names=names,
          directions=curve(no)(knots),foot=np.array(STEPS[no]))
        print(no,NAMES[no],np.linalg.norm(poses[2][2]-poses[2][3]),flush=True)
if __name__=='__main__':anchors()
