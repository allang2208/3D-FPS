"""60 Hz local FK keys generated with a single rigid vessel target and two limb solvers."""
from grasp import *
from math import tau
import copy
grips=json.loads((W/'Author/Grasp.json').read_text())
def turn(a,b):
    aa=unit(a);bb=unit(b);k=np.cross(aa,bb)
    return Rotation.from_rotvec(unit(k)*math.atan2(np.linalg.norm(k),np.dot(aa,bb))).as_matrix()
def blend(a,b,u):return a@Rotation.from_rotvec(Rotation.from_matrix(a.T@b).as_rotvec()*u).as_matrix()
def norm(n):return np.linalg.norm(np.array(sk[n]['tail'])-head(n))
def ik(a,d,pole,h,k):
    v=d-a;r=np.linalg.norm(v);f=unit(v)
    u=unit(pole-f*np.dot(pole,f));s=(r*r+h*h-k*k)/(2*r)
    return a+s*f+np.sqrt(max(1.,h*h-s*s))*u
def fk_frame(n,d,side):return basis(unit(d),unit(side))@bonespace(n).T
def smooth(v):
    a=np.clip(v,0.,1.);return a*a*(3.-2*a)
def filters(count,move):
    t=(np.arange(count*8)+.0)/count/8*tau
    if move:a=np.array([np.sin(t),np.sin(2*t+.44),np.cos(t-.51)])
    else:a=np.array([np.sin(t-.4),np.cos(t+.8)+.19*np.cos(2*t+.35),np.cos(t-.7)])
    out=[]
    for hz in [4.,7.7,14.]:
        y=a[:,0].copy();v=y*0;res=np.zeros_like(a)
        for j,b in enumerate(np.tile(a,(1,5)).T):
            v+=((b-y)*hz*hz-2.14*hz*v)/480.;y+=v/480.
            res[:,j%a.shape[1]]=y
        out.append(res[:,::8])
    return np.array(out)
def motion(move):
    count=120 if move else 240
    lag=filters(count,move)
    names=list(sk);keys=[];world=[];cupMatrices=[]
    for frame in range(count):
        t=frame*tau/count
        slow,mid,fast=lag[:,:,frame]
        if not move:
            air=sin(t-.50)-.19*sin(2*t-.87);listen=cos(t+.63)*.77+.23*cos(2*t+1.26)
            sway=sin(t-.95);lift=12.*air+4*cos(t*2-.84)
            pelvis=np.array([6.5*sway,2*cos(t),-31.+3.5*air])
            hip=xyz(-1.,-.55*listen,1.45*sway)
            back=xyz(4.3-1.15*air,-1.2*listen,-2.+2.8*listen)
            neck=xyz(6.-4*air,-7.+3.*listen,4.+3.8*sway)
            skull=xyz(10.8-5.4*air,-12.5+5.8*listen,3+8.7*sin(t-.97))
            cup=np.array([-6.+8.*sway,-337.+6*listen,1107.+lift])
            cr=xyz(.6+.58*air,.66*listen,-2.+1.85*sway)
        else:
            u=sin(t-.09);drop=cos(2*t-.93);sway=sin(t-.16)
            pelvis=np.array([38.*sway,-7.+6.*sin(2*t+.47),-53.-11.*drop])
            hip=xyz(-1.8+1.27*drop,2.66*u,-6.3*cos(t-.21))
            back=xyz(6.25+1.65*sin(2*t-.38),-2.5*u,4.7*cos(t-.34)-1)
            neck=xyz(8.+1.65*sin(2*t-1),-6.+1.83*sin(t-.63),2.6*cos(t-1.23))
            skull=xyz(7.1+2.47*sin(2*t-1.4),-10+2.65*sin(t-1.1),3.5+4.1*cos(t-1.36))
            cup=np.array([-6.+25.*sin(t-.36),-339.+8.*sin(2*t-.91),1084.-9.*cos(2*t-1.52)+2.7*cos(t)])
            cr=xyz(.5+.67*sin(2*t-1.52),.96*sin(t-.3),-1.75+2.81*cos(t-.73))
        cupMatrices.append(np.column_stack([cr,cup]))
        R={'root':np.eye(3),'pelvis':hip,'spine_01':blend(hip,back,.44),'spine_02':blend(hip,back,.75),
           'spine_03':back,'neck_01':neck,'head':skull}
        def pt(n):
            if n=='root':return head(n)
            if n=='pelvis':return head(n)+pelvis
            p=sk[n]['parent']
            return pt(p)+R.get(p,np.eye(3))@(head(n)-head(p))
        for s,side in [(1,'_l'),(-1,'_r')]:
            c,ua,la,ha=[n+side for n in ['clavicle','upperarm','lowerarm','hand']]
            gr=grips[side]
            wrist=cup+cr@gr['position']
            R[c]=back@xyz(0,s*(4.1+1.48*sway*s),-s*(13.+2.15*sway))
            shoulder=pt(ua)
            bias=.11*sway if move else .055*listen
            elbow=ik(shoulder,wrist,[s*.60+bias,.14,-.94],norm(ua),norm(la))
            U=elbow-shoulder; L=wrist-elbow
            R[ua]=fk_frame(ua,U,L)
            R[ha]=cr@gr['rotation']
            # Use the bent elbow's plane then distribute the axial component of supination.
            plane=fk_frame(la,L,-U)
            goal=turn(R[ha]@axis(la),L)@R[ha]
            R[la]=blend(plane,goal,.40)
            R['elbow_flex'+side]=blend(R[ua],R[la],.5)
            R['lowerarm_twist_01'+side]=blend(plane,goal,.64)
            R['lowerarm_twist_02'+side]=blend(plane,goal,.91)
            for n,m in gr['digits'].items():R[n]=cr@m
            # Bell sleeves drop along gravity instead of rotating upward along with the wrist.
            for j in range(1,4):
                l=(fast,mid,slow)[j-1]
                R['sleeve_%02d'%j+side]=xyz(5.+(-9*l[1]-s*9*l[2] if move else 3*l[1]),
                  s*3.+(6*l[0] if move else 2*l[0]),-s*14+(7 if move else 2.5)*l[2])
            # Constant ground-relative velocity on the stance interval, quintic return.
            ph=(t/tau+(.5 if s<0 else 0.))%1.
            if move:
                stance=.61; sw=np.clip((ph-stance)/(1-stance),0,1)
                swing=sw**3*(10+sw*(-15+6*sw))
                dy=841.*(ph-swing-stance*.5)
                dz=80.*sin(pi*sw)**2
                roll=21*smooth((ph-.445)/.197)*(1.-smooth((ph-.678)/.185))-9.2*(smooth((ph-.84)/.16)+1-smooth(ph/.127))
                ankle=np.array([s*(91.+10*cos(2*pi*sw)),40.+dy,96.+dz])
                tf=xyz(roll,0,5.4*s)
                pivot=np.array([0,-142,-94.]) if roll>0 else np.array([0,47,-90.])
                ankle[2]+=max(0.,(pivot-tf@pivot)[2])
            else:
                ankle=np.array([s*110.,40.-45.*s,96.])
                tf=xyz(0.,0.,s*7.2)
                roll=0
            thigh,calf,foot=['thigh'+side,'calf'+side,'foot'+side]
            start=pt(thigh);knee=ik(start,ankle,[.11*s,-1,.05],norm(thigh),norm(calf))
            R[thigh]=fk_frame(thigh,knee-start,[.1*s,-1.,.0])
            R[calf]=fk_frame(calf,ankle-knee,[.1*s,-1.,0.])
            R['knee_flex'+side]=blend(R[thigh],R[calf],.5);R[foot]=tf
            R['ball'+side]=xyz(roll-min(max(roll,0),18),0,s*5.4) if move else tf
            R['skirt_01'+side]=blend(R[thigh],R[calf],.72)@xyz((4.7*mid[2]*s) if move else .63*mid[2])
            R['skirt_02'+side]=blend(R['skirt_01'+side],np.eye(3),.52)@xyz(4.7+6.5*slow[2]*s if move else .84*slow[2])
        for n in ['train','veil','mantle']:
            for j in range(1,3 if n=='mantle' else 4):
                l=(fast,mid,slow)[j-1]
                factor=1. if move else .3
                if n=='train':
                    q=xyz((6.1+3*l[1]) if move else 2.5,2.8*l[0]*factor,4.*l[2]*factor)
                    if j==3:q=xyz(1.32 if move else .52,-.41,4.6*l[0]*factor)
                else:
                    q=xyz((9. if n=='veil' else 6.)+3.*l[1]*factor,-4*l[0]*factor,5.*l[2]*factor)
                R[n+'_%02d'%j]=q
        R['bail']=back@xyz(-5+mid[1]*2.,-6*mid[0],1)
        R['reliquary']=back@xyz(-5.+1.8*fast[1],-7.8*mid[0],-3*slow[2])
        for j in [1,2]:R['cord_0'+str(j)]=back@xyz(-2.+mid[1]*1.7,-5*mid[0],0)
        local=[];frameWorld=[]
        for n in names:
            p=sk[n]['parent'];pr=R.get(p,np.eye(3))
            if n not in R:R[n]=pr
            b=bonespace(n)
            local.append(b.T@pr.T@R[n]@b)
            frameWorld.append(np.column_stack([R[n],pt(n)-R[n]@head(n)]))
        keys.append((local,pelvis))
        world.append(frameWorld)
    label='Move' if move else 'Idle'
    np.savez(W/'Author'/(label+'.npz'),names=names,body=np.array([q[0] for q in keys]),offset=np.array([q[1] for q in keys]),cup=cupMatrices,transforms=world)
    print(label,count,'frames at 60fps',flush=True)
if __name__=='__main__':
    motion(False);motion(True)
