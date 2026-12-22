"""BriarHood R5. Elbow hinge and weapon-space fist placement for the three shear attacks."""
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
from combat_r4 import *
from scipy.special import expit
from scipy.interpolate import CubicHermiteSpline

def turn(v,t):
    return R.from_rotvec(v*np.radians(t)[...,None]).as_matrix()

def planes(u,n):
    a=unit(u);c=unit(np.cross(a,n))
    return np.stack((a,np.cross(c,a),c),axis=-1)

def rms_axis(a,v):
    # Twist of relative rotation about a known bone axis.
    q=R.from_matrix(a).as_quat()
    return (2*np.arctan2(q[:,:3]@unit(v),q[:,3])+np.pi)%(2*np.pi)-np.pi

class Hinge:
    def __init__(self,rig,s,k):
        self.s=s;self.k=k
        self.u=rig.h['lowerarm'+k]-rig.h['upperarm'+k]
        self.f=rig.h['hand'+k]-rig.h['lowerarm'+k]
        self.a=np.linalg.norm(self.u);self.b=np.linalg.norm(self.f)
        self.n=unit(np.cross(self.u,self.f))
        self.refu=planes(self.u,self.n);self.reff=planes(self.f,self.n)
        self.arm=rig.h['hand'+k]-rig.d['centers'][int(s<0)]
        self.hand=rig.r0['lever'+k].T@rig.r0['hand'+k]
        self.bore=shaft(s)
        self.neutral=unit(rig.b['hand'+k][2]-rig.b['hand'+k][1])
    def map(self,shoulder,g,lever,t,sw):
        s=self.s
        Rw=turn(lever@self.bore,t*s)@lever@self.hand
        wrist=g+Rw@self.arm
        d=wrist-shoulder
        dist=np.linalg.norm(d,axis=1)
        axis=unit(d)
        along=(dist*dist+self.a**2-self.b**2)/(2*dist)
        height=np.sqrt(np.maximum(.001,self.a**2-along**2))
        outward=unit(perp(V(s,-1,-.48),axis))
        radial=outward*np.cos(np.radians(sw*s))[:,None]+np.cross(axis,outward)*np.sin(np.radians(sw*s))[:,None]
        el=shoulder+axis*along[:,None]+radial*height[:,None]
        u=el-shoulder;f=wrist-el
        n=unit(np.cross(u,f))
        ru=planes(u,n)@self.refu.T
        rf=planes(f,n)@self.reff.T
        return el,wrist,Rw,ru,rf
    def quantities(self,shoulder,g,lever,t,sw):
        el,w,H,U,F=self.map(shoulder,g,lever,t,sw)
        u=el-shoulder;f=w-el
        raw=F.transpose(0,2,1)@H
        tw=rms_axis(raw,self.f)
        up=rms_axis(U,self.u)
        return np.column_stack((u[:,0]*self.s,u[:,1],u[:,2],np.linalg.norm(w-shoulder,axis=1),
          np.degrees(vecangle(u,f)),np.degrees(tw),np.degrees(up),np.degrees(vecangle(f,H@self.f)),
          np.degrees(vecangle(f,H@self.neutral))))
    def solve(self,shoulder,g,lever,active):
        t,w=np.meshgrid(np.arange(-104.,39.,4),np.arange(-57.,80.,4))
        t=t.ravel();w=w.ravel()
        q=self.quantities(shoulder,g,lever,t,w)
        x,y,z,d,bend,roll,tw,wb,mb=q.T
        cost=(.72*wb**2+.17*mb**2+.038*roll**2+.115*tw**2
              +4.*np.maximum(0.,wb-34)**2+1.5*np.maximum(0.,abs(roll)-112)**2
              +.28*(x-18)**2+.19*(z-14)**2+1.38*(y+14)**2
              +6*np.maximum(0.,y+3.)**2+2.8*np.maximum(0.,bend-103.)**2
              +8.*np.maximum(0.,9.-x)**2+200*np.maximum(0,d-58.7)**2
              +.034*(t+34*active)**2+1.5*np.maximum(0.,abs(t)-73.)**2)
        weights=np.exp(-(cost-cost.min())/80);weights/=weights.sum()
        return np.array([t@weights,w@weights])
from beats_r5 import RANGES,IMPACTS,profile,poses
from reactions_r3 import lagged
from sleeve_r5 import refine

class Power(Combat):
    def motion(self,name):
        q,feet,controller=poses(name,self)
        lag=lagged(q,22,False)
        n=len(q)
        seq=[]
        recoil=controller[:,6]
        catch=lagged(recoil,38,False)-recoil
        for j,(bodyrow,b,g) in enumerate(zip(q,feet,controller)):
            m=self.pose(name,j,bodyrow,b,lag[j])
            drive=window(j,0,10,n-12,n-1)
            if name=='AttackRush':
                phase=profile(j)*48/264;ii=int(phase)%48
                flow=window(j,26,42,93,111)
                running=self.blend(self.d['Run'][ii],self.d['Run'][ii+1],phase-int(phase))
                m=self.blend(m,running,flow)
            # Raise the shoulders in the wind-up, protract them through contact
            # and let the grip settle after the trunk. The blade plane has its own clock.
            amount=smooth(37,50,g[2]);lift=smooth(-39,-20,g[1])
            for s,k in SIDES:
                cv='clavicle'+k;old=self.r(m,cv)
                turn_in=Y(-s*(2.5+8.2*amount)*drive)
                shrug=Z(s*drive*(lift*5.5-2.2*amount-.10*catch[j]))
                new=old@turn_in@shrug
                sh=self.point(m,cv)+new@(self.h['upperarm'+k]-self.h[cv])
                self.set(m,cv,new,self.point(m,cv))
                for base in ['bough','upperarm']:
                    pt=self.point(m,cv)+new@(self.h[base+k]-self.h[cv])
                    self.set(m,base+k,new@old.T@self.r(m,base+k),pt)
            ctr=.5*(self.point(m,'upperarm_l')+self.point(m,'upperarm_r'))+g[:3]
            # Give the forearm room to descend under its shoulder in the wide grip.
            ctr[1]-=drive*(2.2+3.2*smooth(52,78,g[4])*(1.-smooth(0.,11.,g[6])))
            if name=='AttackRush':ctr[2]-=drive*1.0
            self.prop_frame(m,orient(g[3:6]),g[6],ctr)
            seq.append(m)
        seq=np.stack(seq)
        ramp=window(np.arange(n),0,12,n-15,n-1)
        for i,(s,k) in enumerate(SIDES):
            geom=Hinge(self,s,k)
            params=[]
            for j,m in enumerate(seq):
                A=self.point(m,'upperarm'+k);G=self.point(m,'socket'+k);lever=self.r(m,'lever'+k)
                params.append(geom.solve(A,G,lever,ramp[j]))
            params=np.asarray(params)
            params[:,0]=gaussian_filter1d(params[:,0],1.35,mode='nearest')
            params[:,1]=gaussian_filter1d(params[:,1],1.7,mode='nearest')
            for j,m in enumerate(seq):
                A=self.point(m,'upperarm'+k);G=self.point(m,'socket'+k);lever=self.r(m,'lever'+k)
                t,sw=params[j]
                t*=ramp[j]
                el,w,H,U,F=geom.map(A,G,lever,np.array([t]),np.array([sw]))
                el,w,H,U,F=[v[0] for v in [el,w,H,U,F]]
                if ramp[j]<1:
                    oldpole=self.p0['lowerarm'+k]-self.p0['upperarm'+k]
                    el=solve2(A,w,geom.a,geom.b,mix(oldpole,el-A,ramp[j]))
                    normal=unit(np.cross(el-A,w-el))
                    U=planes(el-A,normal)@geom.refu.T
                    F=planes(w-el,normal)@geom.reff.T
                # Preserve only flexion at the elbow. Roll begins below the elbow.
                # Leave the final fraction of the grip rotation to the glove cuff.
                axis=unit(w-el)
                rho=rms_axis((F.T@H)[None],geom.f)[0]
                rmid=R.from_rotvec(axis*.64*rho).as_matrix()@F
                self.set(m,'upperarm'+k,U,A);self.set(m,'lowerarm'+k,F,el)
                self.set(m,'lowerarm_twist'+k,rmid,(el+w)*.5)
                self.set(m,'hand'+k,H,w)
                for finger,(r,d) in self.grasp[i].items():
                    m[self.idx(finger)]=np.column_stack((H@r,m[self.idx('hand'+k),:,3]+H@d))
        # Handoff to the exact reference pose at rest, not a different idle keyed on top.
        for j in range(6):
            mixin=smooth(0,5,j)
            seq[j]=self.blend(self.idle,seq[j],mixin)
            seq[-1-j]=self.blend(self.idle,seq[-1-j],mixin)
        self.chains(name,seq)
        seq[0]=self.idle;seq[-1]=self.idle
        if name=='AttackRush':seq[:,:,2,3]+=profile(np.arange(n))[:,None]
        return seq

def bake(source,target):
    d=dict(np.load(source/'Master/BriarHood.npz'))
    rig=Power(d)
    for name in RANGES:
        d[name]=rig.motion(name)
        print('Authored',name,len(d[name]),flush=True)
    refine(d)
    np.savez(target,**d)
if __name__=='__main__':bake(*map(Path,sys.argv[1:3]))
