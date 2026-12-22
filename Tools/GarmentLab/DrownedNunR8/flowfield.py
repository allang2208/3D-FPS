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
            if self.clip=='Votive':stream*=(1.-window(birth,6.,18.,157.,189.))*(1.-window(f,11.,22.,146.,170.))
            if self.clip=='Drive':stream*=1.-window(f,20.,30.,62.,82.)
            if self.clip=='Crescent':stream*=1.-window(f,34.,46.,98.,119.)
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
        # The cup nose sweeps across an angular interval while each departing cross section
        # continues its own ballistic travel. Curl the breaking edge into three torn ribbons.
        f=self.f
        def path(birth,v,ridge):
            m=sample(self.transform,birth)
            tau0=(f-birth)/60.;age=np.maximum(0,tau0)
            u=(birth-45.)/21.
            wave=sin(14*u+v*3.+ridge)+.56*sin(31*u-v*6.3-.19*f)+.29*sin(80*u+v*7.)
            speed=(2.16+v*1.19+.12*wave+.15*ridge)
            theta=-.834+1.72*u+.061*wave+.176*v
            origin=lip(m,.14+v*.135+.14*ridge)
            vel=radial(theta)*speed[...,None]+up*(.64+.88*v+.28*cos(3*u)+.32*ridge+.17*wave)[...,None]
            h=(age**2)*4.905
            p=origin+age[...,None]*vel-up*h[...,None]
            p[...,2]+=sat(age*11.)*(.031*wave+.061*sin(4.32*v+3.1*u+ridge)+.020*sin(71*u-2.7*v)+.011*sin(221*u+3.1*v+.3*f))
            p[...,2]=np.maximum(.011,p[...,2])
            return p,vel,tau0
        for j in range(3):
            b=np.linspace(0,1,111)[:,None]
            start=[45.,48.,50.][j];end=[67.,64.,66.][j]
            birth=lerp(start,min(end,max(start,float(f))),b)
            v=np.linspace(.0,1.,12 if j==0 else 5)[None,:]
            u=(birth-45.)/22.;ridge=[0.,.87,-.85][j]
            edge=(1.+.079*sin(57*u+j*1.2)+.098*sin(24*u+1.67*j)+.04*sin(145*u-.13*f))
            width=(.87 if not j else .22)*(np.maximum(sin(pi*b),0)**.57)*edge
            width*=ease(48.,54.,f)*ease(94.,72.,f)
            q=.5+.19*ridge+(v-.5)*width
            p,_,t=path(birth,q,ridge)
            self.grid(p,0)
            self.strand(p[:,-1], .006*width[:,0]*(.6+.36*sin(22*u[:,0]+j)))
            self.strand(p[:,0],.0022*width[:,0],2)
        # Feather the front of the sheet, extending its most energetic lobes into separate filaments.
        for j in range(16):
            phase=(j+.4)/16
            b=45.+phase*21.
            tt=np.linspace(0.,1.,18)
            births=b+tt*(.95+.63*sin(j*3.1))
            lift=np.sin(tt*pi)*.16
            v=.67+.17*sin(j*8.1)+tt*(.47+.13*cos(j*16))+lift
            p,vel,age=path(births,v,sin(j*23.))
            p[...,2]+=.054*sin(tt*3.1)*cos(j*11.)+tt*.154*sin(j*13.2)
            fade=window((f-b)/60.,.019,.095,.29,.486)*ease(94.,73.,f)
            self.strand(p,.0052*fade*(.34+sin(tt*pi)**.76)*(.79+.19*sin(tt*24)),1,5)
        rng=np.random.default_rng(9271)
        u,v,t,z,k,h=rng.random((6,590));b=44.+u*24.
        p,vel,age=path(b,v*1.64-.34,(t-.5)*2.)
        p+=vec((k-.5)*.59,(z-.5)*.57,(h-.44)*.78)*np.maximum(age,0)[:,None]
        self.drops(p,vel-up*(age*9.81)[:,None],(.0018+.0058*k**2)*window(age,.002,.034,.34,.53))
        self.burst((-.23,-.19),28,.078,42,208)
        for k in range(4):
            beta=-.91+k*.59
            self.burst((1.74*sin(beta),-1.74*cos(beta)),78+k*5,.137,44,105+k)

    def column(self,j,where,frame):
        # A narrow high-speed core, tapered breaking sheets, separate tendrils, droplet crown,
        # displaced foot and two scales of concentric waves. Each source gets its own seed.
        time=(self.f-frame)/60.;x,y,height=where
        rng=np.random.default_rng(889+j)
        self.wave((x,y),time+.183,.335,1.36,j,3)
        self.wave((x,y),time,.555,1.45,j,3)
        self.burst((x,y),frame,.23,87,j+9002)
        for layer in range(2):
            a=np.linspace(0,tau,42,endpoint=False)[None,:]
            q=np.linspace(0,1,32)[:,None]
            u=max(0.,time-layer*.029)
            age=u*.89
            power=window(time,-.11,.045,.44,.706)
            phase=a+j*2.1+q*2.-u*6.
            wave=sin(phase*5.+q*6.+j)+.44*cos(13*a+q*8.5-u*19)+.25*sin(17*a-u*9+q*27)
            v=height*(1.-.23*layer)*ease(-.02,.186,age)*ease(.603,.239,age)
            z=.011+q*v*(.86+.085*wave+.072*sin(a*10-u*7.)+.038*sin(a*22+q*11)+.019*sin(46*q+a*17))
            w=(.153+.023*j-.034*layer)*(1.-q*.72)
            w+=.112*(1.-q)**5+.027*q**6
            w=w*np.maximum(.22,1.+.27*wave+.14*cos(phase*23-q*8)+.10*sin(q*61+a*17+7*u))
            w*=power*(1.-.18*layer)
            offsets=vec(.046*sin(z*5+age*10+j),.041*cos(z*6.+j+age*7.),0.)*q[...,None]*power
            p=vec(x+w*sin(a),y-w*cos(a),z)+offsets
            p[-1,:,:]=[x,y,.012+.86*v]
            self.grid(p,0 if layer==0 else 3,True)
        r=np.linspace(0,1,20)
        for l in range(24):
            theta=l*tau/24+.29*j
            lag=rng.uniform(.0,.106);age=time-lag
            amp=window(age,0.,.13,.253,.544)
            rad=amp*(.079+.075*rng.random()+(.239*rng.random()+.035)*r**3)
            angle=theta+.68*r+.17*sin(7.2*r+age*12)
            wav=sin(8*r-10.*age+theta)+.38*sin(26*r-14*age+theta*4.1)
            peak=height*rng.uniform(.548,1.24)*ease(-.015,.17,age)*ease(.526,.22,age)
            z=.012+peak*r*(1.+.027*wav-.17*r**3)
            p=vec(x+rad*sin(angle),y-rad*cos(angle),z)
            self.strand(p,amp*(.0045+.014*pow(1.-r,2.))*(1.1+.57*wav),1 if l%3 else 2)
        # Aerosol lifted with the jet. It detaches over the expanding water front.
        theta,s,b,k0,k1=rng.random((5,320));theta*=tau
        t0=s*.271+.048;life=time-t0
        h0=(.57+.37*k0)*height*ease(.0,.181,t0)
        emit=vec(x,y,h0)+radial(theta)*(.039+.08*b)[:,None]
        speed=radial(theta)*(.14+1.13*k1)[:,None]+vec(0.,0.,.27+1.75*b)
        pos=emit+speed*life[:,None]-up*(4.905*life**2)[:,None]
        self.drops(pos,speed-up*(9.81*life)[:,None],(.0014+.0052*k0**3)*window(life,0.,.027,.176,.407))
        angle,b,k,r,e,h=rng.random((6,344))
        born=(b**2)*.197+.008;age=time-born
        velocity=radial(angle*tau)*(.28+1.06*k)[:,None]
        velocity[:,2]=np.sqrt(2.*9.81*height)*(.32+.61*e)
        p=vec(x,y,.019)+radial(angle*tau)*.096+velocity*age[:,None]-up*(4.905*age**2)[:,None]
        self.drops(p,velocity-up*(9.81*age)[:,None],(.00185+.0061*h**2)*window(age,.0,.007,.46,.72)*ease(.824,.501,time))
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
        for j,well in enumerate(self.spec['wells_m']):
            self.column(j,well,self.spec['contacts'][j][0])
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
    for clip in (sys.argv[1:] or settings):FX(clip).build()
