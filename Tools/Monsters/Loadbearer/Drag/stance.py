"""Right rear dragging stance: solve from the edge of the actual axe, then back to the wrist."""
from Axe.wield import Wield,unit,mat
import numpy as np
from math import pi,sin,cos
from scipy.spatial.transform import Rotation
from scipy.interpolate import CubicSpline
from scipy.spatial import ConvexHull
import json

class Drag(Wield):
    def __init__(self,base,bind,A):
        super().__init__(base,bind,A)
        # One slow weight transfer, two distinct foot strikes, a delayed counter-swing at the head.
        self.gait=CubicSpline([0,.085,.22,.36,.48,.575,.71,.855,1],[
            # lateral, fore/aft, compression, spinal pitch, lateral bend, chest yaw, chin, look, chain
            [  2.,-3,-17, 6, 1,-12, -4, 9, 2],
            [ -5.,-5,-22, 8,-2,-15,  0,10, 5],
            [-11.,-2,-16, 4,-5,-18, -6,14, 8],
            [-12., 3,-10, 2,-6,-17,-12,12, 4],
            [ -4.,-2,-15, 5,-3,-10, -7, 6,-1],
            [  5.,-8,-24,10, 2, -5,  1, 2,-6],
            [ 13.,-6,-18, 7, 5, -3, -3, 1,-9],
            [ 11., 1,-11, 3, 5, -7,-10, 4,-5],
            [  2.,-3,-17, 6, 1,-12, -4, 9, 2]],axis=0,bc_type='periodic')
        self.contacts=[]
        # Export the lower support vertices in the attached static mesh basis (UE flips Y).
        points=self.axe[self.axe[:,1]>52]
        hull=ConvexHull(points)
        hullv=points[hull.vertices]
        self.support=hullv
        self.fixed=self.orientation(-158,11,25)
        v=self.axe@self.rest.T@self.fixed[1].T
        self.edge=int(np.argmin(v[:,2]))
        self.start_contact=np.array([-182.,193.,-.2])
        self.grip=self.start_contact-v[self.edge]
        basis=hullv@self.rest.T*[1,-1,1]
        lines=['// Drag/stance.py -- convex support of both blade edges in SM_LB_DoubleAxe local centimetres.',
               'static const FVector Blade[] = {']
        lines+=['    FVector(%.4f,%.4f,%.4f),'%tuple(q) for q in basis]
        (base/'LoadbearerBlade.inl').write_text('\n'.join(lines+['};','']))
    def orientation(self,heading,down,twist):
        az,el=np.radians([heading,-down])
        s=np.array([sin(az)*cos(el),-cos(az)*cos(el),sin(el)])
        palm=np.array([sin(az)*sin(el),-cos(az)*sin(el),-cos(el)])
        palm=Rotation.from_rotvec(s*np.radians(twist)).apply(palm)
        hand=np.stack([s,palm,np.cross(s,palm)],1)@self.bind_axes.T
        # Clock the oval haft within the wrap so its lower blade, not its broad face, takes the load.
        # Thumb toward the pommel. The cutting head trails past the little-finger edge.
        inward=np.stack([-s,palm,-np.cross(s,palm)],axis=1)@self.bind_axes.T
        return inward,Rotation.from_rotvec(s*np.radians(35.)).as_matrix()@hand
    def pose(self,action,t):
        w=2*pi*t
        if action=='Idle':
            breath=.76*sin(w-.6)+.24*sin(2*w-.5)
            torso=[1.5+3.4*sin(w),1.5*cos(w)-1,-9+3.5*breath,3.8-2.8*breath,
                   -1.1+1.15*sin(w-.6),-11+2.6*sin(w+.63),-6.5+4.7*sin(w-1.1),10+7*sin(w-.34),2.85*cos(w)]
            clav=(-10+1.25*sin(w),-12+1.6*breath)
            return torso,{},clav
        # Recovery has an early toe peel and a fast place, followed by a longer weight-bearing phase.
        targets={}
        for key,start,duty,mid,reach,lift in [
                ('foot_r',0.,.625,32,6,22),('foot_l',.5,.635,-27,6,24),('hand_l',.59,.675,-9,10,34)]:
            u=(t-start)%1.
            f=max(0.,(u-duty)/(1.-duty))
            pulse=sin(pi*f)**2
            sweep=f*f*f*(10.+f*(-15.+6.*f))
            lift_cm=lift*pulse*(1.+.21*cos(pi*f))
            advance=126*(u-.5*duty-sweep)
            lateral=reach*pulse*(-1 if key.endswith('_r') else 1)
            targets[key]=(np.array([lateral,mid+advance,lift_cm]),pulse)
        return self.gait(t),targets,(-9+3.3*sin(w-.8),-12+3.1*cos(w-.42))
    def target(self,action,t,imp):
        w=2*pi*t
        if action=='Idle':
            # A fixed patch under the blade, even while the shoulder heaves.
            hand,r=self.orientation(-158+.52*sin(w),11+.86*sin(w-.55),25+.65*sin(w+.23))
            grip=self.start_contact-r@self.rest@self.axe[self.edge]
        else:
            hand,r=self.orientation(-158+1.72*sin(w-.92),11+1.75*sin(2*w-.9)+1.65*cos(w+.7),25+2.4*sin(w-.4))
            grip=self.grip+[4.8*sin(w-1.18),2.9*cos(w-.47)+.83*sin(2*w-.3),0]
        world=self.axe@self.rest.T@r.T
        grip[2]=-.28-world[:,2].min()
        self.contact=grip+world[world[:,2].argmin()]
        self.weapon=r
        self.pivot=grip
        return grip-hand@(self.C-self.A['hand_r']),hand
    def fingers(self,m,action,t):
        # Distribute wrist pronation along the forearm instead of rolling the entire twist at the cuff.
        for k,key,gain in [('lowerarm_r','hand_r',.48),('upperarm_r','lowerarm_r',.31)]:
            parent=m[k];axis=unit(parent[:3,:3]@(self.A[key]-self.A[k]))
            q=Rotation.from_matrix(m[key][:3,:3]@parent[:3,:3].T).as_quat()
            angle=(2*np.arctan2(q[:3]@axis,q[3])+pi)%(2*pi)-pi
            angle=np.clip(angle,-2.63,2.63)
            R=Rotation.from_rotvec(axis*(angle*gain)).as_matrix()
            a=parent[:3,:3]@self.A[k]+parent[:3,3]
            m[k]=mat(R,a-R@a)@parent
        super().fingers(m,action,t)
        m['grip_r']=mat(self.weapon,self.pivot-self.weapon@self.A['grip_r'])
        self.contacts.append(self.contact.tolist())
    def flush(self,name):
        (self.base/(name+'_edge.json')).write_text(json.dumps(self.contacts))
        self.contacts.clear()
