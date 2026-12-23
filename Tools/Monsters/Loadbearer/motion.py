"""60 Hz forward kinematics and closed-form four-contact solver, units are centimetres."""
import json,sys
from pathlib import Path
import numpy as np
from math import sin,cos,pi,sqrt
from scipy.spatial.transform import Rotation

base=Path(sys.argv[1])/'Master'
bind=json.loads((base/'bind.json').read_text())
# Keep hierarchy order independent of the vertex weight columns.
order=[]
def visit(n):
    if n not in order:
        if bind[n][0]: visit(bind[n][0])
        order.append(n)
for n in bind: visit(n)
A={n:np.array(v[1],float) for n,v in bind.items()}
B={n:np.array(v[2],float) for n,v in bind.items()}
data=np.load(base/'skin.npz')
W,V=data['W'],data['V']
P=np.c_[V,np.ones(len(V))]
# Linear blend skinning for floor and seam measurements, sampled on all source vertices.
from scipy.sparse import csr_matrix
skin=csr_matrix((W[:,:,None]*P[:,None,:]).reshape(len(P),-1))
def height(M):
    return skin@M[:,2,:].reshape(-1)
I=np.eye(4)
def rot(x=0,y=0,z=0):
    return Rotation.from_euler('xyz',[x,y,z],degrees=True).as_matrix()
def make(a,r,d=0):
    q=I.copy()
    q[:3,:3]=r
    q[:3,3]=a-r@a+d
    return q
def at(m,v): return m[:3,:3]@v+m[:3,3]
def unit(x): return x/max(np.linalg.norm(x),1e-8)
def aim(a,b):
    a,b=unit(a),unit(b)
    axis=np.cross(a,b)
    return Rotation.from_rotvec(unit(axis)*np.arctan2(np.linalg.norm(axis),a@b)).as_matrix()
def mix(t): t=min(1,max(0,t));return t*t*(3-2*t)
def curve(t,*knots):
    for (a,x),(b,y) in zip(knots,knots[1:]):
        if t<=b:return x+(y-x)*mix((t-a)/(b-a))
    return knots[-1][1]
def solve(m,high,low,end,target,orientation):
    a,b,c=A[high],A[low],A[end]
    l,h=np.linalg.norm(b-a),np.linalg.norm(c-b)
    start=at(m[bind[high][0]],a)
    direction=unit(target-start)
    pole=(b-a)-unit(c-a)*((b-a)@unit(c-a))
    if drag and high=='upperarm_r':pole=np.array([-.76,.96,-.32])
    pole=unit(pole-direction*(pole@direction))
    r=min(l+h-.18,np.linalg.norm(target-start))
    v=(l*l-h*h+r*r)/(2*r)
    joint=start+direction*v+pole*sqrt(max(0,l*l-v*v))
    reach=start+direction*r
    m[high]=make(a,aim(b-a,joint-start),start-a)
    m[low]=make(b,aim(c-b,reach-joint),joint-b)
    m[end]=make(c,orientation,reach-c)
    return np.linalg.norm(reach-target)

axe=None
drag='--drag' in sys.argv
if drag:
    from Drag.stance import Drag
    axe=Drag(base,bind,A)
elif '--axe' in sys.argv:
    from Axe.wield import Wield
    axe=Wield(base,bind,A)

def frame(action,t):
    w=2*pi*t
    x=y=roll=yaw=pitch=nod=turn=sway=impact=fall=0.
    step={}; dz=-5.
    if action=='Idle':
        breath=sin(w-.38)+.15*sin(2*w+.25)
        x=1.75*sin(w);y=1.65*cos(w);dz+=2.35*breath
        pitch=-1.35*breath;roll=.72*sin(w-.6);yaw=1.4*sin(w+.4)
        nod=3.1*sin(w-.95);turn=6*sin(w-.62);sway=1.6*cos(w)
    if action=='Move':
        x=5.4*sin(w-.45);y=1.8*sin(2*w);dz=-13+3.0*cos(2*w+.22)
        pitch=1.6*cos(2*w-.25);roll=2.1*sin(w);yaw=3.5*cos(w-.21)
        nod=4.3*sin(2*w-.49);turn=-2.6*cos(w);sway=5.8*sin(w-.74)
        # 84 cm stride, 56% support. Blend around toe-off while the pad lifts.
        for key,offset in [('hand_l',.08),('foot_r',.18),('hand_r',.58),('foot_l',.68)]:
            u=(t+offset)%1
            a=max(0,(u-.56)/.44)
            lift=sin(pi*a)**2
            step[key]=np.array([(2 if key.endswith('l') else -2)*lift,84*(u-.28-mix(a)),(22 if 'hand' in key else 17)*lift]),lift
    if action=='Hit':
        impact=curve(t,(0,0),(.18,1),(.49,-.27),(.72,.09),(1,0))
        x=-5*impact;y=7*impact;dz-=6*impact;roll=-3*impact;yaw=-6*impact;pitch=-3*impact
        nod=-14*impact;turn=-9*impact;sway=6*sin(2*w)*(1-t)
    if action=='Stun':
        x=7.6*sin(w);y=3.2*sin(2*w);dz=-17+3.3*cos(2*w+.4)
        pitch=5+2.1*sin(2*w);yaw=4*sin(w-.43);roll=3*sin(w)
        nod=15+9*sin(2*w-1.32);turn=15*sin(w-.85);sway=5*sin(w-1)
    if action=='Push':
        impact=curve(t,(0,0),(.16,1),(.32,.81),(.63,-.31),(.81,.08),(1,0))
        y=12*impact;dz-=11*impact+7*sin(pi*t)**2;roll=2.8*impact;yaw=4*impact;pitch=-5.2*impact
        nod=-16*impact;turn=4*impact;sway=10*sin(w-.4)*sin(pi*t)
        for key,offset in [('hand_l',.06),('foot_r',.14),('hand_r',.29),('foot_l',.39)]:
            a=max(0,min(1,(t-offset)/.44));lift=sin(pi*a)**2
            step[key]=np.array([0,14*lift,17*lift]),lift
    if action=='Death':
        impact=curve(t,(0,0),(.11,1),(.3,-.45),(.48,.31),(.69,0))
        fall=curve(t,(0,0),(.23,.08),(.46,.3),(.69,.67),(.79,1),(.85,.965),(1,1))
        dz=-5-43*mix((t-.08)/.44)
        x=-41*fall;y=7*impact-13*fall
        pitch=-3*impact+12*fall;yaw=-4*impact-9*fall;roll=-7*fall
        nod=-14*impact+24*fall;turn=19*fall;sway=7*sin(w)*sin(pi*t)
        for key,off in [('hand_r',.25),('hand_l',.43)]:
            amount=mix((t-off)/.21)
            step[key]=np.array([(-16 if key=='hand_r' else 20)*amount,-31*amount,15*amount]),amount
    clav=(0,0)
    if drag:
        (x,y,dz,pitch,roll,yaw,nod,turn,sway),step,clav=axe.pose(action,t)
        held=axe.target(action,t,impact)
    elif axe:
        # Cuff side carries the support force, keeping the left hand on its stance.
        if action=='Slash':
            x,y,dz,pitch,roll,yaw,nod,turn,sway=axe.torso(t*123)
        elif action!='Death':
            x+=3.2;roll+=.85
        held=axe.target(action,t,impact)
    # Compute maximum permissible hip height from all active chains before solving. No bone scaling.
    m={'root':I,'pelvis':make(A['pelvis'],rot(.25*pitch,roll*.48,-yaw*.45),[x,y,dz])}
    for k,angles in [('spine',(.44*pitch,.28*roll,.65*yaw)),('chest',(.31*pitch,.24*roll,.80*yaw)),
                     ('neck',(.46*nod,-.3*roll,.4*turn)),('head',(.54*nod,-.45*roll,.6*turn)),
                     ('clavicle_l',(0,0,0)),('clavicle_r',(0,clav[0],clav[1]))]:
        m[k]=m[bind[k][0]]@make(A[k],rot(*angles))
    spec=[]
    drop=0
    for s in ['l','r']:
        for arm in (True,False):
            k,j,e=[a+'_'+s for a in (('upperarm','lowerarm','hand') if arm else ('thigh','calf','foot'))]
            if axe and e=='hand_r':
                spec.append((k,j,e,*held))
                continue
            off,lift=step.get(e,(np.zeros(3),0))
            target=A[e]+off
            start=at(m[bind[k][0]],A[k])
            limit=np.linalg.norm(A[j]-A[k])+np.linalg.norm(A[e]-A[j])-.7
            drop=max(drop,start[2]-target[2]-sqrt(max(0,limit**2-np.linalg.norm((start-target)[:2])**2)))
            spec.append((k,j,e,target,rot((-10 if arm else 6)*lift,0,0)))
    for k,q in m.items():
        if k!='root':q[2,3]-=drop
    error=max(solve(m,*row) for row in spec)
    m['apron_01']=m['pelvis']@make(A['apron_01'],rot(sway*.42,-roll*.65,-yaw*.4))
    # Fold the free end forward as the pelvis drops.
    bend=max(0,-dz-1)
    m['apron_01']=m['apron_01']@make(A['apron_01'],rot(-min(16,bend*.84)))
    m['apron_02']=m['apron_01']@make(A['apron_02'],rot(.28*sway-min(49,12+1.57*bend),-.42*roll,.31*turn))
    # Hang the chain from the cuff. The last link trails over the floor rather than following wrist flexion.
    for i in range(1,6):
        k=f'chain_0{i}'
        start=at(m[bind[k][0]],A[k])
        line=B[k]-A[k]
        target=rot(sway*i*.23,-roll*i*.27,.4*yaw)@line
        if i==5:
            start[2]=max(10,start[2])
            target[2]=6-start[2]
        elif i>=3 and start[2]+target[2]<B[k][2]:
            target[2]=B[k][2]-start[2]
            target[:2]=unit(line[:2])*sqrt(max(0,np.dot(line,line)-target[2]**2))
        m[k]=make(A[k],aim(line,target),start-A[k])
    if axe:axe.fingers(m,action,t)
    for k in order:
        if k in m: continue
        q=m[bind[k][0]]
        if k.split('_')[0] in ['index','middle','ring','pinky','thumb']:
            lift=step.get('hand_'+k[-1],(None,0))[1]
            curl=lift*(6+int(k[-3])*2.1)
            q=q@make(A[k],rot(curl,0,0) if 'thumb' not in k else rot(0,curl*(1 if k[-1]=='l' else -1),0))
        m[k]=q
    M=np.stack([m[k] for k in bind])
    if action=='Death':
        # Buckling, right shoulder lands first, then weight rolls onto the slab.
        roll_over=curve(t,(0,0),(.34,0),(.57,-28),(.78,-96),(.85,-90),(.94,-93),(1,-93))
        M[1:]=make(at(m['pelvis'],A['pelvis']),rot(0,roll_over,0))@M[1:]
        M[1:,2,3]-=height(M).min()
        if axe:axe.fall(M,t)
    return M,error,drop

reports={}
clips={'Idle':240,'Move':96,'Hit':30,'Stun':144,'Push':51,'Death':132}
if drag: clips={'Idle':252,'Move':108}
elif axe:clips['Slash']=123
for action,frames in clips.items():
    poses,err,drop=zip(*(frame(action,f/frames) for f in range(frames+1)))
    arr=np.stack(poses)
    if action=='Slash':axe.trajectory(arr)
    if drag:axe.flush(action)
    np.save(base/(action+'.npy'),arr)
    z=np.array([height(o).min() for o in arr])
    stats=dict(frames=frames+1,seconds=frames/60,max_ik_cm=max(err),floor_range_cm=[z.min(),z.max()],max_drop_cm=max(drop),
               max_seam=float(np.abs(arr[-1]-arr[0]).max()),peak_translation_step_cm=np.linalg.norm(np.diff(arr[:,:,:3,3],axis=0),axis=2).max())
    reports[action]=stats
    print(action,stats)
    if action in ('Idle','Move','Stun'):assert stats['max_seam']<.001
(base.parent/'Receipts/motion.json').write_text(json.dumps(reports,indent=2))
