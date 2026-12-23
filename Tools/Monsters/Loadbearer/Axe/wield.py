"""Loadbearer V2. World-space right wrist targets and an independent release at death."""
from pathlib import Path
import numpy as np
import json
from scipy.spatial.transform import Rotation, Slerp
from scipy.interpolate import CubicSpline
from math import sin,cos,pi
def unit(v):return v/np.linalg.norm(v)
def ease(x):x=max(0,min(1,x));return x*x*(3-2*x)
def mat(R,t):
    m=np.eye(4);m[:3,:3]=R;m[:3,3]=t;return m
def spin(d):return Rotation.from_euler('xyz',d,degrees=True).as_matrix()

class Wield:
    def __init__(self,base,bind,A):
        self.base=base
        fit=json.loads((base/'grip.json').read_text())
        self.C=np.array(fit['center']);self.S=np.array(fit['shaft'])
        self.flex=dict(zip(fit['keys'],fit['euler']))
        self.A=A
        self.names=list(bind)
        self.axe=np.load(base/'axe.npz')['v']
        across=unit(np.cross(self.S,self.C-A['hand_r']))
        push=np.cross(across,self.S)
        self.bind_axes=np.stack([self.S,push,across],axis=1)
        # The pommel streamer belongs on the outside of the arm.
        edge=unit(-across-.18*push)
        self.rest=np.stack([edge,self.S,np.cross(edge,self.S)],axis=1)
        np.save(base/'rest.npy',self.rest)
        self.start=[-127,-92,133,-12,53,-5]
        # Wrist XYZ, heading, elevation, pronation. Narrow anticipation, committed sweep, heavy recovery.
        keys=[
            (0,self.start),
            (10,[-133,-86,124,-19,46,-7]),
            (23,[-169,-45,153,-56,48,10]),
            (36,[-186,-28,174,-77,43,14]),
            (43,[-185,-54,173,-67,37,16]),
            (50,[-151,-99,162,-41,25,18]),
            (56,[-111,-124,151,-14,14,13]),
            (61,[-82,-129,141,12,8,10]),
            (66,[-52,-133,129,39,6,6]),
            (72,[-31,-132,117,65,4,-1]),
            (78,[-33,-130,110,71,3,-4]),
            (86,[-61,-133,108,49,7,-6]),
            (98,[-115,-119,121,6,28,-10]),
            (110,[-137,-96,140,-17,52,-6]),
            (123,self.start)]
        self.path=CubicSpline([f for f,_ in keys],[p for _,p in keys],bc_type='clamped')
        self.torso=CubicSpline([0,12,31,41,55,66,76,88,108,123],[
            # lateral, longitudinal, height, pitch, roll, yaw, head pitch, head yaw, chain swing
            [0,0,-5,0,0,0,0,0,0],[-3,1,-12,1,-2,-6,2,4,2],
            [-6,4,-10,-3,-4,-24,-2,18,4],[-7,3,-9,-4,-4,-26,-4,21,6],
            [1,-7,-14,2,1,-4,3,3,8],[9,-10,-19,6,5,17,8,-11,-1],
            [12,-8,-22,8,6,24,12,-14,-10],[8,-5,-18,5,4,15,6,-9,-6],
            [-1,1,-6,-1,-1,-4,-3,2,6],[0,0,-5,0,0,0,0,0,0]],bc_type='clamped')
        self.release=None
    def target(self,action,t,imp):
        w=2*pi*t
        wrist=np.array(self.start,dtype=float)
        if action=='Idle':
            wrist+=[3*sin(w-.31),-4*cos(w-.51),3.4*sin(w-.64),2.3*sin(w-.86),2.1*cos(w-.57),2*sin(w+.63)]
        if action=='Move':
            wrist+=[6*sin(w-.4),-14*sin(w-.75),-4+5*cos(2*w-.7),5*sin(w-.95),-6+4*cos(w-.6),4*sin(w)]
        if action=='Hit':
            wrist+=np.array([-10,12,8,-14,7,7])*imp
        if action=='Push':
            wrist+=np.array([-16,20,13,-17,12,8])*imp+np.array([2,1,6,4,5,3])*sin(w)*sin(pi*t)
        if action=='Stun':
            wrist+=[7*sin(w-.35),9*sin(w+.43),-30+4*cos(2*w),-7+8*sin(w-.54),-29+4*cos(w-.32),-10+4*sin(w+.25)]
        if action=='Slash':wrist=self.path(t*123)
        if action=='Death':
            first=ease(t/.18); second=ease((t-.18)/.23)
            wrist+=np.array([-17,-3,-17,-9,-17,4])*first+np.array([-3,8,-56,-8,-12,7])*second
        yaw,up,twist=np.radians(wrist[3:])
        axis=np.array([sin(yaw)*cos(up),-cos(yaw)*cos(up),sin(up)])
        push=np.array([sin(yaw)*sin(up),-cos(yaw)*sin(up),-cos(up)])
        push=Rotation.from_rotvec(axis*twist).apply(push)
        R=np.stack([axis,push,np.cross(axis,push)],axis=1)@self.bind_axes.T
        # Preserve a ground margin for the tilted cutting edge and the tassel.
        if action!='Death' or t<=.18:
            bottom=((self.axe@self.rest.T+self.C-self.A['hand_r'])@R[2]).min()
            wrist[2]=max(wrist[2],-bottom+5.)
        return wrist[:3],R
    def fingers(self,m,action,t):
        amount=1.-ease((t-.15)/.13) if action=='Death' else 1.
        for j,(k,angles) in enumerate(self.flex.items()):
            R=spin(np.multiply(angles,amount))
            a=self.A[k]
            parent='hand_r' if j%3==0 else k[:-3]+str(j%3)+'_r'
            m[k]=m[parent]@mat(R,a-R@a)
        m['grip_r']=m['hand_r']@mat(np.eye(3),self.C-self.A['grip_r'])
    def fall(self,M,t):
        # The grip track takes over from fingers. Fall and slide in character space before Chaos starts.
        i=self.names.index('grip_r');a=self.A['grip_r']
        if t<=.16:
            self.release=M[i].copy()
            return
        q=(t-.16)/.34
        end=spin([0,0,155])@self.rest.T
        r=Slerp([0,1],Rotation.from_matrix([self.release[:3,:3],end]))([ease(q*1.24)])[0].as_matrix()
        p=self.release[:3,:3]@a+self.release[:3,3]
        target=np.array([-211.,-144.,0.])
        minimum=-(self.axe@self.rest.T@r[2]).min()+.8
        z=max(minimum,p[2]-490*((t-.16)*2.2)**2)
        if .64<q<1:z+=4.2*sin(pi*(q-.64)/.36)**2
        p+=(target-p)*(1.-(1-min(1,q))**2)
        p[2]=z
        M[i]=mat(r,p-r@a)
    def trajectory(self,arr,first=45,last=72,inner=20.):
        # Blade flow and haft samples are in actor coordinates. Evaluate exactly the same poses on server.
        frames=[]
        for tick in range(first,last+1):
            g=arr[tick,self.names.index('grip_r')]
            R=g[:3,:3]@self.rest
            C=g[:3,:3]@self.A['grip_r']+g[:3,3]
            # The leading edge is on -X; pick real cutting-edge points at three stations.
            anchors=[]
            for h in (77.,108.,143.):
                band=self.axe[abs(self.axe[:,1]-h)<5.]
                anchors.append(band[np.argmin(band[:,0])])
            points=np.array([[0,inner,0],[0,68,0],[0,108,0],*anchors])@R.T+C
            frames.append(points[:,[1,0,2]]*[-1,-1,1]-[0,0,124.15])
        text=['// Generated by Tools/Monsters/Loadbearer/Axe/wield.py. Actor-space cm at 60 Hz.',
              f'constexpr int32 FirstSample={first};', 'static const FVector Path[][6]={']
        for f in frames:
            text.append('    {'+', '.join('FVector(%.3f,%.3f,%.3f)'%tuple(pt) for pt in f)+'},')
        text.append('};')
        (self.base/'LoadbearerArc.inl').write_text('\n'.join(text)+'\n')
        (self.base/'arc.json').write_text(json.dumps(np.array(frames).round(3).tolist()))
