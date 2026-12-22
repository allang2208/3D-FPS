"""Animated topology for the chalice's exterior water, in metres. No camera-space sprites.
Sample the real lip, propagate free droplets under gravity, use connected surfaces for
the intact fan, impact crowns and the three supernatural ground sources."""
from pathlib import Path
import numpy as np,math,json,os,sys
from math import pi,tau
from numpy import sin,cos
w=Path(os.environ['DN_WORK']);A=w/'Author'
settings=json.loads((A/'Attacks.json').read_text(encoding='utf8'))['motion_table']
up=np.array([0.,0.,1.])
def unit(x):return x/np.maximum(1.e-10,np.linalg.norm(x,axis=-1,keepdims=True))
def vec(x,y,z):return np.stack(np.broadcast_arrays(x,y,z),-1)
def radial(ang):return vec(sin(ang),-cos(ang),0.)
def sat(t):return np.clip(t,0.,1.)
def ease(lo,hi,t):
    x=sat((t-lo)/(hi-lo));return x*x*(3.-2.*x)
def window(t,a,b,c,d):return ease(a,b,t)*ease(d,c,t)
def lerp(x,y,t):return x+(y-x)*t
def norm(x):return np.linalg.norm(x,axis=-1)
def sample(field,time):
    h=np.clip(time,0,len(field)-1.00001);i=np.floor(h).astype(int)
    return lerp(field[i],field[i+1],(h-i).reshape(h.shape+(1,)*(field.ndim-1)))
def point(m,x):return m[...,3]+np.einsum('...ij,...j->...i',m[...,:3],x)
def direction(m,x):return np.einsum('...ij,...j->...i',m[...,:3],x)
def lip(m,theta,z=.318):
    return point(m,radial(theta)*(.161/np.cos((theta+pi/8)%(pi/4)-pi/8))[...,None]+up*z)
class FX:
    def __init__(self,clip):
        self.clip=clip;self.spec=settings[clip];self.count=self.spec['length']
        d=np.load(A/(clip+'.npz'))
        self.transform=d['cup'].copy();self.transform[:,:,3]*=.001
        self.depth=d['water'][:,0];self.V=[];self.F=[];self.M=[];self.U=0
    def add(self,p,face,mat):
        v=p.reshape(-1,3)
        if not self.V:
            self.F.append(face+self.U);self.M.extend([mat]*len(face))
        self.U+=len(v);self.parts.append(v)
    def grid(self,p,mat=0,wrap=False):
        n,k=p.shape[:2]
        l=np.arange(n-1)[:,None]*k+np.arange(k if wrap else k-1)
        r=l//k*k+(l+1)%k
        faces=np.stack([l,r,r+k,l+k],-1).reshape(-1,4)
        self.add(p,faces,mat)
    def strand(self,p,rad,mat=1,segments=5):
        # Parallel frames along a curved string of water.
        t=unit(np.gradient(p,axis=0))
        seed=unit(np.cross(t,[.266,.971,.187]));b=np.cross(t,seed)
        angle=np.arange(segments)[None,:,None]*(tau/segments)
        q=seed[:,None]*np.cos(angle)+b[:,None]*np.sin(angle)
        self.grid(p[:,None]+np.broadcast_to(rad,(len(p),))[:,None,None]*q,mat,True)
    def drops(self,p,vel,size,mat=1):
        # Elongated, closed polyhedra. The long axis follows each particle's flight.
        speed=norm(vel);t=unit(vel);a=unit(np.cross(t,[.171,.311,.827]));b=np.cross(t,a)
        r=size*ease(.007,.042,p[:,2]);x=r[:,None]
        long=t*(x*(1.17+.41*np.minimum(speed,6.))[:,None])


        # Use two rings to avoid non-planar folded quads on the bead silhouette.
        rings=np.stack([x*a,x*b,-x*a,-x*b],axis=1)
        v=np.concatenate([p[:,None]-long[:,None]*.68+.56*rings,p[:,None]+long[:,None]*.47+.9*rings],1)
        k=np.array([[0,3,2,1],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]])
        self.add(v,(k[None]+np.arange(len(p))[:,None,None]*8).reshape(-1,4),mat)
    def wave(self,ctr,age,amp=.36,force=1.,seeds=0.,rings=2):
        phase=np.linspace(0,tau,81)
        for j in range(rings):
            u=age-j*.108
            mag=window(u,0.,.087,.191,1.02)*force
            r=.036+amp*max(u,0.)**.82*(1.38-.115*j)
            d=r+.005*sin(9*phase-u*2.+seeds)+.005*cos(15*phase+u*8.)
            pos=radial(phase)*d[:,None]+[*ctr,.01242]
            self.strand(pos,.00145*mag*(1.25+.32*sin(7*phase+2*u)+.18*cos(26*phase)),2,4)
    def burst(self,ctr,at,amp,count,seed):
        f=self.f;u=(f-at)/60.;self.wave(ctr,u,amp*2.8,1.25)
        g=np.random.default_rng(seed)
        a,b,c,h,z=g.random((5,count))
        age=u-.056*b
        vel=radial(tau*a)*(.2+amp*5.2*h)[:,None]+up*(np.sqrt(amp*18.)*(.46+.74*c))[:,None]
        p=np.array([*ctr,.014])+vel*age[:,None]-up*4.905*(age**2)[:,None]
        self.drops(p,vel-up*9.81*age[:,None],(.0014+.0043*z)*window(age,0.,.016,.34,.64))
    def basic(self):
        # Three deep cuts in the rim. Recede as the cup empties, break up under acceleration.
        f=self.f
        for j,a in enumerate(np.deg2rad([-36.,12.,61.])):
            t=np.linspace(0,.61,84);birth=f-60.*t
            m=sample(self.transform,birth)
            p=lip(m,np.full_like(t,a))
            v=direction(m,radial(a))
            launch=(.071*(1-np.exp(-t*47))) if j==0 else .039*(1-np.exp(-t*29))
            p+=v*(launch+.061*t)[:,None]-up*(4.905*t**2)[:,None]
            p[:,0]+=.003*sin(51*t-f*.45+j)*t;p[:,1]+=.002*cos(37*t-f*.39)*t
            stream=1.-ease(6.,24.,sample(self.depth[:,None],birth)[:,0])
            if self.clip=='Votive':stream*=(1.-window(birth,6.,18.,199.,226.))*(1.-window(f,11.,22.,188.,218.))
            if self.clip=='Drive':stream*=1.-window(f,20.,30.,62.,82.)
            if self.clip=='Crescent':stream*=1.-window(f,32.,41.,108.,133.)
            spread=norm(np.gradient(p,axis=0))
            stream*=1.-ease(.022,.046,spread-9.81*t*.0074)
            rad=(.00142+.0039*np.exp(-t*22.)+.00061*cos(36*t-.57*f+j)+.00054*sin(t*102-f*.71)**4)*stream
            self.strand(p,rad)
            hit=int(np.argmin(abs(p[:,2]-.012)))
            self.wave(p[hit,:2],(f/60.+j*.21)%.81,.11,.72*stream[hit],j,2)
    def drive(self):
        f=self.f;rng=np.random.default_rng(1708)
        # Short hydraulic crown caused by stopping the rim, skewed by the forward contact.
        u=np.linspace(0,1,13)[:,None];a=np.linspace(-1.46,1.46,84)[None,:]
        age=(f-33.)/60.;r=max(0.,age)
        out=window(age,0,.064,.159,.286)
        m=sample(self.transform,35.+np.clip(u,0,1)*2.)
        origin=lip(m,a)
        dir0=vec(np.sin(a)*1.53,-1.42-.57*np.cos(a),1.07*np.cos(a)+.71)
        variation=(.89+.08*sin(13.*a+4.*u)+.04*cos(31.*a-12.*u)+.036*sin(61.*a+u*8.))
        dist=r*(.56+.52*u)*variation
        p=origin+dist[...,None]*dir0-up*(4.905*dist**2)[...,None]
        p+=up*(.04*sat(age*8.)*sin(u*4.+a*7.)+.019*cos(a*44+u*7)*u)[...,None]
        p=lerp(p[-1:],p,out)
        p=lerp(p[:,41:42],p,math.sqrt(out))
        self.grid(p,0);self.strand(p[-1],out*.0047*(.4+.6*sin(a[0]*11)**2))
        a,v,q,k,l,h=rng.random((6,325));a=a*3.6-1.8
        born=32.4+q*9.
        angle=np.clip(a,-1.42,1.42)
        src=lip(sample(self.transform,born),angle)
        beta=(f-born)/60.
        vel=vec(np.sin(a)*(.48+v*1.22),-.89-1.36*l,np.cos(a)*(1.3+1.72*k)-.74+h)
        pos=src+beta[:,None]*vel-up*(4.905*beta**2)[:,None]
        self.drops(pos,vel-up*(beta*9.81)[:,None],(.0016+.005*h*h)*window(beta,0,.02,.26,.456))
        self.burst((.14,-.446),30,.115,48,214)
        self.burst((.08,-1.81),65,.081,47,106)

    def sweep(self):
        # Each strip starts on the actual moving rim and spreads to a common annular
        # front. Later portions catch up with the leading edge before the crest breaks.
        f=float(self.f)
        left,right=np.radians(self.spec['sector_deg'])
        far=self.spec['max_radius_m']
        def arc(b,v,layer=0.,nav=0.):
            s=np.clip((b-44.)/26.,0,1)
            h=(f-b)/60.
            t=sat((f-b)/(87.-b))
            q=1.-(1.-t)**1.16
            tail=ease(87.,104.,f)
            m=sample(self.transform,b)
            emit=lip(m,.08+v*.47+layer*.13)
            rr=norm(emit[...,:2])
            a0=np.arctan2(emit[...,0],-emit[...,1])
            target=left+(right-left)*s
            # The twisting rim hands off to a radial wave. Constrain the two end lobes.
            th=lerp(a0,target,ease(0.,.49,t))
            tex=sin(33*s-f*.17+v*3.8)+.51*sin(74*s+6*v+f*.189)+.19*cos(192*s+v*7.1-f*.26)
            spread=ease(0.,.16,t)*ease(108.,89.,f)
            th+=spread*(.011*tex+.026*layer+.013*v)*sin(pi*s)
            width=(.52+.52*sat(sin(pi*s))**.38)*spread
            radius=lerp(rr,far-.26,q)+width*(.54*v+.047*tex+.158*layer)+tail*.12
            # An arched cross-section and rolled lip. The edge falls into the pool in order.
            middle=1.13+.11*cos(pi*s+.6)-.18*q
            lift=width*(.147*cos(v*4.62-.16)-.232*v+.064*tex+.165*layer+.036*cos(124*s+4*v+f*.53))
            z=lerp(emit[...,2],middle,ease(.0,.42,t))+lift
            z+=spread*(.105*sin(11*s+.127*f)+.13*cos(4.9*s-1.4))*sin(pi*s)
            z-=1.95*sat((f-80-6*s)/(24.-3*s))**2
            z=np.maximum(-.018,z)
            return radial(th)*radius[...,None]+up*z[...,None],width,th
        for idx,(layer,strength) in enumerate([(0.,1.06),(-.91,.38),(.85,.31)]):
            u=np.linspace(0.,1.,182)[:,None]
            born=44.+(np.clip(f,44.,70.)-44.)*u
            v=np.linspace(-.5,.5,15 if idx==0 else 6)[None,:]
            taper=ease(44.,49.,f)*ease(104.,92.,f)*np.maximum(sin(pi*u),0)**.32
            edge=taper*(.98+.14*sin(u*71+layer)+.075*sin(u*148+.4*f))
            path,W,az=arc(born,v*strength*edge,layer)
            self.grid(path,3 if idx==0 else 0)
            self.strand(path[:,-1],.0093*edge[:,0]*(1.+.36*sin(40*u[:,0]+idx)),1)
            self.strand(path[:,0],.0036*edge[:,0],2)
        rng=np.random.default_rng(412)
        for j in range(31):
            q=np.linspace(0.,1.,16)
            fraction=(j+.36)/31.
            b0=44.+fraction*26.
            b=b0+q*rng.uniform(.19,.79)
            v=.26+.235*q
            p,w,theta=arc(b,v,.32*sin(j*16.))
            p[...,2]+=q*(.138*sin(j*4.)+.128*sin(q*3.1))
            fade=window(f,b0,b0+7.,85.,98.)
            self.strand(p,.007*fade*(.36+sin(q*pi)**.68)*(.74+.21*sin(q*21.)),1,5)
        # Detached beads along both sides of the breaking water front.
        s,v,z,h,rand,y=rng.random((6,972));b=44.+26.*s
        shed=b+(.15+rand*1.43)*(85.-b)*.42
        time=np.maximum(0.,(f-shed)/60.)
        p,w,theta=arc(b,1.17*(v-.43),z-.52)
        spray=radial(theta)*(.22+1.4*h)[:,None]+vec((z-.52)*.66,.2*(rand-.3),(-.38+y*2.56))
        p+=spray*time[:,None]-up*(4.905*time**2)[:,None]
        size=(.0036+.010*h**3)*window(f,shed-3.,shed+2.,94.,106.)*ease(.54,.34,time)
        self.drops(p,spray-up*9.81*time[:,None]+radial(theta)*3.,size)
        # Wind-torn whitewater runs down the rolled front rather than a straight solid edge.
        s,v,t,h,q=rng.random((5,560));b=44.+26.*s
        pos,_,theta=arc(b,.56+.22*v,.22*sin(b*2.78))
        jitter=(.03+.16*v)*sin(q*3.14)
        pos+=radial(theta)*jitter[:,None]+up*((h-.3)*.42+.068*sin(s*167+f*.47))[:,None]
        self.drops(pos,radial(theta)*2.7+up*(1.6*sin(17*s+f*.55))[:,None],
                   (.0022+.006*q)*window(f,b+1.,b+6.,90.,102.))
        self.burst((-.23,-.19),28,.078,42,208)
        # Water ring collapses across the whole front, no independent magic projectiles.
        for i in range(10):
            ang=left+(right-left)*(i+.5)/10.
            self.burst(((far-.15)*sin(ang),-(far-.15)*cos(ang)),93+i*.49,.155,33,117+i)
    def swell(self):
        # One height field for every station. Overlap the feet and form a rounded lifting
        # front. A smaller, steep central mound grows out of the common moving bed.
        f=float(self.f);data=np.asarray(self.spec['wells_m'])
        distances=-data[:,1];H=data[:,2];R=np.array(self.spec['radius_m'])
        stamps=np.array(self.spec['station_frames'],float);age=f-stamps
        phase=ease(-1.,14.,age)*ease(56.,18.,age)
        scale=ease(-5.,12.,age)*ease(58.,29.,age)
        radius=R*(.51+.49*scale)
        # Distortion is defined in attached wave coordinates so it moves up the sides.
        def height(x,y,fine=True):
            x,y=np.broadcast_arrays(x,y)
            carrier=np.zeros_like(x);head=np.zeros_like(x)
            for j in range(len(H)):
                if not (-6<age[j]<58):continue
                gy=(y-distances[j])/radius[j]
                gx=x/radius[j]
                a=age[j]
                bias=.024*sin(2.9*gy+.071*a+j)+.031*cos(3.8*gx-.09*a)
                d=gx**2+((gy-.054*sin(.078*a))/.792)**2
                d=np.maximum(0.,d*(1.+bias))
                # P-norm combines adjacent heads without narrow independent stems.
                hump=(np.maximum(0.,1.-d))**.76
                shoulder=np.exp(-1.52*d)
                envelope=(.79*hump+.21*shoulder)*phase[j]*H[j]
                head+=envelope**4
                carrier+=.118*H[j]*window(a,-6.,9.,28.,57.)*np.exp(-1.12*d)*ease(1.59,1.,d)
            top=head**.25
            surface=top*.884+carrier*.805
            if fine:
                upper=surface/(np.interp(y,distances,H)+.01)
                noise=sin(17.*x+2.6*y+.25*f+8.*upper)+.43*sin(32.*y+.31*f+19.*x-16.*upper)
                noise+=.51*cos(46.*x-18.*y-.24*f+upper*24.)+.22*sin(84.*x+47.*y-24.*upper+.54*f)
                surface*=1.+.041*noise+.013*sin(74*x+30*y+f*.37)*cos(19*x-y*29+f*.25)
            return surface
        y=np.linspace(.53,8.58,288)[:,None]
        x=np.linspace(-1.35,1.35,78)[None,:]*np.interp(y,distances,R)
        fluid=height(x,y)
        edge=sat(fluid/.085)
        swirl=(sin(y*13.-f*.145+fluid*12.)+.36*sin(y*31+fluid*23+f*.26))
        X=x+swirl*edge*.018+fluid*.017*sin(y*3.+.1*f)
        Y=-y-edge*.020*cos(x*26.+f*.18+y*7.)
        self.grid(vec(X,Y,fluid-.005),0)
        # Moving shoulders of white broken water and cold translucent sheets.
        rnd=np.random.default_rng(859)
        for j,(d,rad,h,at) in enumerate(zip(distances,R,H,stamps)):
            a=age[j]
            on=window(a,-1.,11.,22.,47.)
            self.wave((0.,-d),(a+5.)/60.,rad*1.54,1.26,1.6*j,3)
            phi=np.linspace(-pi,pi,68)[None,:];t=np.linspace(0.,1.,9)[:,None]
            r=rad*(.12+.45*ease(1.,32.,a))
            mag=1.+.082*sin(7*phi+t*2.-a*.24)+.045*cos(14*phi-a*.3)
            base_r=r*mag*(.72+.38*t)
            dx=base_r*cos(phi)
            dy=d+.78*base_r*sin(phi)
            c=height(dx,dy)
            peaks=sat(.41+.26*sin(9*phi-.071*a)+.262*cos(13*phi+j)+.18*cos(16*phi+t*2.))
            top=c-.014+on*t*h*peaks*.13+.009*sin(phi*15.+a*.27)
            ribbon=vec(dx, -dy,top)
            ribbon[...,2]=lerp(-.05,ribbon[...,2],ease(0.,.24,on))
            self.grid(ribbon,0)
            self.strand(ribbon[-1],on*.005*(.34+h)*(.08+peaks[-1]),2)
            # Brim filaments starting from the actual displaced skin. Wider and higher downstream.
            for k in range(7):
                u=np.linspace(0.,1.,17)
                theta=2*pi*(k+.29*j)/7+.31*sin(u*3.+j)
                r0=rad*(.19+.36*ease(4.,31.,a))
                r1=r0+u*rad*(.28+.11*cos(3.*k+j))
                xp=r1*cos(theta);yp=d+r1*sin(theta)*.81
                hp=height(xp,yp,False)
                z=hp+on*h*(.004+.194*sin(u*pi*.94)+.011*sin(u*19-f*.18))*u
                self.strand(vec(xp,-yp,z),.005*on*(.66+h*.4)*(.06+sin(u*pi)**.7),1,4)
            # Spilling plumes lift from the summit and break into radial flecks.
            ea,eb,ec,ed,ee=rnd.random((5,226))
            phase0=ea*tau
            born=at+7.+eb*16.;time=(f-born)/60.;life=np.clip(time,0.,.47)
            top_fraction=window(born,at-1,at+14,at+18,at+56)
            origin=vec(.165*rad*sin(phase0),-d+.165*rad*cos(phase0),h*(.865+.118*ed)*top_fraction)
            vel=vec(sin(phase0),cos(phase0),0.)*(rad*(1.+3.2*ee))[:,None]+up*(np.sqrt(h)*(.8+1.12*ec))[:,None]
            p=origin+life[:,None]*vel-up*(4.905*life**2)[:,None]
            self.drops(p,vel-up*(9.81*life)[:,None],(.0025+.009*ed**2)*window(time,.0,.024,.25,.485)*(.93+.29*rad))
            # Ballistic spray is emitted by the convex surface, not by the pool floor.
            angle,fr,bd,v,s,k=rnd.random((6,223));angle*=tau
            birth=at+5.+bd*19.;dt=(f-birth)/60.
            lateral=(.14+.57*fr)*rad
            root=vec(lateral*cos(angle),-d-lateral*sin(angle)*.81,.02+h*(1.0-.6*fr**1.6)*ease(-2.,12.,birth-at))
            speed=vec(cos(angle),-sin(angle),0.)*(rad*(.43+1.21*v))[:,None]+up*(np.sqrt(2*9.81*h)*(.09+.31*k))[:,None]
            pos=root+dt[:,None]*speed-up*(4.905*dt**2)[:,None]
            self.drops(pos,speed-up*(9.81*dt)[:,None],(.0034+.011*s*s)*(.86+.46*rad)*window(dt,0.,.028,.30,.54))
            self.burst((0.,-d),at,.115+.105*rad,23,831+j)
            # Traveling lace where the broad water foot folds into the receiving pool.
            for side in (-1.,1.):
                q=np.linspace(-.84,.84,44)
                xx=side*radius[j]*(.97+.075*sin(13*q+f*.33)+.043*cos(52*q-f*.3))*np.sqrt(1.-q*q)
                yy=d+.8*radius[j]*q
                hh=height(xx,yy,False)
                point0=vec(xx,-yy,np.minimum(.065,hh)-.004+.021*sin(29*q+f*.16))
                self.strand(point0,(.003+.007*rad)*on*(.67+.62*sin(12*q+a*.34)),1,4)
            # Short, staggered jets broke free from the base on contact with the film.
            angle,b,t0,scatter,strength=rnd.random((5,86));angle*=tau
            u=(a-7.-18.*t0)/60.
            sidevec=vec(cos(angle),.816*sin(angle),0.)
            points=vec(0.,-d,.02)+sidevec*(rad*(.94+.15*b))[:,None]
            jet=sidevec*(.47+scatter*.76)[:,None]+up*(.45+1.17*b)[:,None]
            loc=points+jet*u[:,None]-up*(4.905*u**2)[:,None]
            self.drops(loc,jet-up*(9.81*u)[:,None],(.0032+.0081*strength)*window(u,0.,.016,.17,.32))
    def prayer(self):
        f=self.f;m=self.transform[f]
        # The three notches gather the pool before the downstroke.
        rng=np.random.default_rng(88)
        for j,ang in enumerate([-.628,.209,1.065]):
            src=lip(m,np.array(ang));start=np.array([(-.5,.06,.57)[j],(-.49,-.95,-.47)[j],.013])
            amt=window(f,13+j*3,44+j*3,79,96)
            self.wave(start[:2],(f/60.+j*.15)%.79,.285,1.6*amt,j,3)
            rise=ease(16+j*3,48+j*3,f)
            q=np.linspace(0,1,85)
            h=rise*q
            center=lerp(start,src,h[:,None])+np.array([-.04,-.117,.018])*sin(h[:,None]*pi)+radial(8.1*h-f*.11+j)*(.048*sin(pi*h))[:,None]
            theta=h*6.4+j*2.03-f*.147
            for k in range(3):
                a=theta+k*2.09
                w=(.56+.44*sin(q*pi))*(.77+.252*cos(21*q-f*.58)+.201*sin(57*q-f*.65)+.132*sin(139*q-f*.87))
                sigma=.061*np.sin(pi*h)**.63*(1.+.31*cos(h*16-f*.33))
                p=center+radial(a)*(sigma*amt)[:,None]
                self.strand(p,amt*w*(.017 if k==0 else .0063),3 if k==0 else 1)
            b,t,s,k=rng.random((4,80))
            h=np.mod(b+f*(.014+.007*k),1.)*rise
            p=lerp(start,src,h[:,None])+np.array([-.04,-.117,.018])*sin(h[:,None]*pi)
            p+=radial(t*tau+h*7.-f*.16)*((.019+s*.117)*np.sin(pi*h))[:,None]
            self.drops(p,vec(s,k,3.+s),(.002+.004*k)*amt*sat(sin(pi*h)*3.))
        # A driven bolt of water connects the vessel with the first pool source.
        v=self.spec['wells_m'][0]
        g=window(f,101,109,115,124)
        for i in range(7):
            q=np.linspace(0,1,37);spread=.014*i
            start=lip(m,np.array(-.64+.207*i))
            dst=vec(v[0]+spread*sin(i*4),v[1]+spread*cos(i*4),.012)
            t=q*ease(101,114,f)
            p=lerp(start,dst,t[:,None])+vec(.027*sin(6*t+i),-.066,.09)*sin(pi*t)[:,None]
            self.strand(p,g*(.012+.008*sin(6*i+20*q-.43*f))*(1.-.89*q**9),1 if i%2 else 3)
        self.burst((.181,-.336),107,.168,78,818)
        self.swell()
    def build(self):
        for f in range(0,self.count+1,3):
            self.f=f;self.parts=[];self.U=0
            self.basic()
            if self.clip=='Drive':self.drive()
            elif self.clip=='Crescent':self.sweep()
            else:self.prayer()
            self.V.append(np.concatenate(self.parts,axis=0).astype('f'))
        print(self.clip,'water',len(self.V),'shapes',len(self.V[0]),'vertices',flush=True)
        np.savez_compressed(A/('FX_'+self.clip+'.npz'),v=np.array(self.V),f=np.vstack(self.F).astype('i'),mat=np.array(self.M,dtype='i'))
if __name__=='__main__':
    for clip in (sys.argv[1:] or ('Crescent','Votive')):FX(clip).build()
