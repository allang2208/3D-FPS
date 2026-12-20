"""Loop-periodic, second-order motion for the original 32-bone armature."""
from math import sin,cos,tau,radians,sqrt
from mathutils import Vector,Euler,Quaternion
import export_chest_serpent_ue5_fbx as e
from detail_v8_anatomy import smooth

BODY=[f'body_{i:02}' for i in range(1,15)]+[f'tail_{i:02}' for i in range(1,7)]
SUB=480

def angles(x,y,z):
    return Euler(tuple(map(radians,(x,y,z))),'XYZ').to_quaternion()

def orient(a,name,parent,target):
    # Express a desired cumulative armature-space rotation in this particular bone's bind frame.
    bone=a.pose.bones[name]
    r=bone.bone.matrix_local.to_quaternion()
    local=(r.inverted() @ parent.inverted() @ target @ r).normalized()
    if local.w<0:local.negate()
    bone.rotation_quaternion=local

def spring(values,hz,zeta):
    # Warm the periodic solution for two cycles; integrate with a fixed substep.
    k=tau*hz
    x,v=values[0],0.
    for n in range(3):
        result=[]
        for y in values:
            v+=(k*k*(y-x)-2*zeta*k*v)/SUB
            x+=v/SUB
            result.append(x)
    return result

class Motion:
    def __init__(self,moving):
        self.walk=moving
        self.duration=4.5 if moving else 6.
        self.steps=round(self.duration*SUB)
        # Unequal samples (onset, extension, flutter duration, recovery, reach, aim, oscillations).
        self.tastes=([
            (.13,.125,.267,.174,1.,-1.,2),
            (.96,.092,.131,.134,.74,.7,1),
            (2.06,.144,.316,.182,.94,1.,2),
            (3.59,.129,.193,.185,.87,-.46,1)
        ] if moving else [
            (.55,.144,.312,.22,.96,.83,2),
            (1.42,.107,.15,.162,.77,-1.,1),
            (3.86,.164,.383,.202,1.,-.65,3)
        ])
        raw=[self.signals(i/SUB) for i in range(self.steps)]
        self.curves=[spring(v,h,z) for v,(h,z) in zip(zip(*raw),[
            (3.2,.89),(2.7,.79),(2.45,.81),(4.0,.65),
            (9,.86),(9,.78),(11,.65),(10,.73)])]

    def signals(self,time):
        phase=tau*time/self.duration
        b=phase*(3 if self.walk else 2)
        amount=direction=flutter=twist=0.
        for start,up,hold,down,reach,aim,count in self.tastes:
            t=time-start
            if t<=0 or t>=up+hold+down:continue
            raised=smooth(0,up,t)*(1-smooth(up+hold,up+hold+down,t))
            rapid=smooth(.45*up,up,t)*(1-smooth(up+hold,up+hold+.6*down,t))
            sub=tau*count*(t-up)/hold
            amount=reach*raised*(1-.041*rapid*(1-cos(sub)))
            direction=aim*amount
            flutter=rapid*sin(sub)
            twist=rapid*sin(.5*sub+.5)*aim
        if self.walk:
            # Phase lead at the base of the neck, followed by the heavy coffer.
            sway=sin(-b-1.09+.11*sin(phase))*(1+.089*cos(phase-.25))
            yaw=6.2*sin(-b-1.75)+1.25*sin(phase+.45)+1.65*direction
            pitch=2.85*sin(2*b-.64)+1.45*cos(b-.5)+.55*sin(phase)-1.15*amount
            lid=-4.6-1.85*sin(2*b-.83)+1.15*sin(b)-3.4*amount
        else:
            sway=.42*sin(b)+.17*sin(phase+.4)
            yaw=4.3*sin(phase+.12)+2.25*sin(2*phase-.6)+2.5*direction
            pitch=1.85*sin(b)+.48*cos(3*phase)-1.45*amount
            lid=-2.15-2.32*sin(b-.3)-4.35*amount
        return sway,yaw,pitch,lid,amount,direction,flutter,twist

    def sample(self,i,lag=0):
        return self.curves[i][(self.idx-round(lag*SUB))%self.steps]

    def spine(self,a,u):
        arc=0
        pts=[a.data.bones[BODY[0]].head_local.copy()]
        for name in BODY:
            bone=a.data.bones[name]
            dz=bone.tail_local.z-bone.head_local.z
            length=sqrt(bone.length**2-dz**2)
            arc+=length
            if self.walk:
                # Three strides at the same 345 cm wavelength as the existing gameplay clock.
                q=tau*(arc/345-3*u)
                mod=tau*(u-arc/1035)
                amp=(24+6*smooth(160,326,arc))*smooth(0,94,arc)
                x=amp*(1+.074*cos(mod))*sin(q+.1*sin(mod)+.05*sin(2*q))
                x+=2.35*smooth(236,345,arc)*sin(2*q-.85)
                dx=x-pts[-1].x
            else:
                # Keep the coiled silhouette, ripple the tip without pivoting the entire tail.
                end=bone.tail_local
                x=end.x+(3+7*smooth(210,340,arc))*smooth(0,158,arc)*sin(tau*(arc/401-2*u))
                dx=x-pts[-1].x
            dy=sqrt(max(.01,length*length-dx*dx))
            pts.append(Vector((x,pts[-1].y+dy,bone.tail_local.z)))
        e.solve_chain_world_targets(a,BODY,pts,[Vector((0,0,1))]*20)

    def neck(self,a,u):
        parent=Quaternion((1.,0.,0.,0.))
        t=tau*u*(3 if self.walk else 2)
        # The five different bone rolls require bind-space conversion, not identical Euler keys.
        for i,(bank,steer,lift,lag) in enumerate([
            (5.4,.13,.60,-.065),(8.25,.32,.88,-.034),
            (6.4,.57,.82,.0),(2.2,.78,.65,.023),(-2.4,.89,.85,.047),
            (-3.65,1.,1.,.066)
        ]):
            lean=bank*self.sample(0,lag)
            pitch=lift*self.sample(2,lag)
            if i<4:pitch+=(1.9 if self.walk else 1.05)*sin(2*t-i*.69)
            target=angles(pitch,lean,steer*self.sample(1,lag))
            orient(a,f'neck_{i+1:02}' if i<5 else 'chest_lower',parent,target)
            parent=target
        # Lid has its own inertia about the physical hinge, with no jaw translation.
        orient(a,'chest_lid',Quaternion((1.,0.,0.,0.)),angles(self.sample(3,.035),0,0))

    def taste(self,a):
        s=self.sample
        reach=min(1.,max(0.,s(4)))
        direction=s(5)
        tongue=a.pose.bones['tongue_01']
        # Tuck behind the teeth, keeping the base under the fixed sublingual bed.
        sc=.52+.48*reach
        tongue.scale=Vector((sc,sc,sc))
        delta=Vector((0,6.2*(1-reach)-1.8*reach,4.4*(1-reach)))
        tongue.location=tongue.bone.matrix_local.to_quaternion().inverted() @ delta
        parent=Quaternion((1.,0.,0.,0.))
        for j,(lead,arc,turn,roll) in enumerate([
            (0.,.3,1.45,.35),(.011,2.2,3.,1.7),(.024,8.2,6.5,4.5),(.039,19.,9.,10.)
        ]):
            flutter=s(6,lead)
            curl=arc*flutter
            if j>=2: curl+=(-4.4 if j==2 else 6.2)*reach
            target=angles(curl,roll*s(7,lead),turn*(direction+.38*s(7,lead)))
            orient(a,f'tongue_{j+1:02}',parent,target)
            parent=target

    def pose(self,a,u):
        e.reset_pose(a)
        self.idx=round(u*self.steps)%self.steps
        self.spine(a,u)
        self.neck(a,u)
        self.taste(a)
