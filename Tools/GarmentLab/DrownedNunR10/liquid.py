"""Water lances: body-attached suction, three detached masses and a reusable local projectile."""
from flowfield import *
launch=json.loads((A/'ReleaseEvents.json').read_text())['events']
def axes(d):
    right=unit(np.cross(up,d));z=unit(np.cross(d,right))
    return np.stack([right,-d,z],axis=1)
def local_model(fx,phase,length,scale,at,basis,progress,fade):
    # Shape the finite slug from the nose back. The tail takes time to clear the vessel.
    # Once clear it has no remaining connection to the hand or its recoil.
    def world(p):
        q=p.copy()
        y=p[...,1]
        a=sat((progress-y)/.12)
        q[...,0]*=a*fade;q[...,2]*=a*fade
        q[...,1]=np.minimum(y,progress)
        return at+q@basis.T
    def spine(t):
        return vec(.0095*sin(12*t-phase)*t, length*t,.014*sin(16*t+phase)*t*t)
    def width(t):
        return scale*np.interp(t,[0,.037,.087,.142,.212,.29,.39,.65,.85,.953,1.],
           [.0001,.026,.056,.079,.083,.065,.050,.028,.015,.006,.0001])
    for layer,res,num in [(0,64,24),(1,38,12)]:
        t=np.linspace(0,1,res)[:,None]
        a=-np.linspace(0.,tau,num,endpoint=False)[None,:]
        ring=a+7.*t+phase*.59
        if layer==0:
            r=width(t)*(1.+.087*cos(4*ring)+.045*sin(7*a+41*t-phase)+.04*cos(63*t+3*a+phase))
        else:r=width(t)*.62
        p=spine(t)+vec(cos(a)*r,0.,sin(a)*r)
        fx.grid(world(p),0 if layer==0 else 4,True)
    # Thin detached curling skins around the core leave the point and tail legible.
    for k in range(5):
        t=np.linspace(.035+.013*k,.96-.064*(k%3),39)[:,None]
        u=np.linspace(-1,1,6)[None,:]
        envelope=np.maximum(0,sin((t-t[0])/(t[-1]-t[0])*pi))
        angle=k*tau/5+phase*.62-8.1*t+u*.42*envelope+.19*sin(t*16.+k)
        r=width(t)*(.98+.12*cos(t*46.+k+phase))
        r=r+(.059-.032*t)*envelope*(.57+.22*cos(t*17+k+phase)+.19*u+.06*sin(66*t+2.*k))
        p=spine(t)+vec(r*cos(angle),0.,r*sin(angle))
        fx.grid(world(p),3 if k%2 else 0)
        edge=p[:,-1];mask=ease(0.,.07,progress-edge[:,1])
        fx.strand(world(edge),(.0023+.004*sin(t[:,0]*19+k)**2)*envelope[:,0]*mask*fade,1,4)
    # Four ragged wake tendrils move with the traveling crest.
    for k in range(4):
        t=np.linspace(.18,.985,29)
        a=phase*(.71 if k%2 else .68)+k*pi*.5-6.*t
        r=(width(t)+t*(.052+.023*sin(26*t+k+phase)))*scale
        p=spine(t)+vec(r*cos(a),0.,r*sin(a))
        rw=ease(.0,.11,progress-p[:,1])*fade
        fx.strand(world(p),(.008*(1.-t)+.0027)*rw*(.86+.31*sin(k*7.+t*26.-phase)),1,4)
class Volley(FX):
    def bolt(self,event):
        f=self.f;j=event['index'];k=event['frame']
        age=(f-k)/60.;d=np.asarray(event['direction']);origin=np.asarray(event['origin_m'])
        B=axes(d);speed=event['speed_mps'];length=event['length_m'];distance=max(0.,age*speed)
        scale=1. if j!=3 else 1.17
        phase=j*1.99+age*13.
        fade=ease(12.6,11.6,distance)
        at=origin+d*distance
        local_model(self,phase,length,scale,at,B,distance,fade)
        rng=np.random.default_rng(250+j)
        # Beads are shed from the boundary layer, fall and slow relative to the projectile.
        q,theta,c,m,g,b=rng.random((6,145))
        theta*=tau
        born=q*.424
        life=np.maximum(0.,age-born)
        along=born*speed+life*(.61+.29*m)*speed-.07
        side=vec(cos(theta),0.,sin(theta))@B.T
        speed_d=d*(.61+.29*m[:,None])*speed+side*(.46+g*1.13)[:,None]
        p=origin+d*along[:,None]+side*(.043+life*(.46+g*1.13))[:,None]-up*(4.905*life**2)[:,None]
        self.drops(p,speed_d-up*(9.81*life)[:,None],(.0013+.0079*c**2)*window(age-born,0.,.01,.159,.33))
        # Small colliding jets peel up from the three existing notches and press together.
        m=self.transform[f];ctr=point(m,np.array([0.,-.055,.323]))
        pulse=window(age,-.205,-.069,.023,.097)
        for i,a in enumerate([-.628,.209,1.065]):
            start=lip(m,np.array(a));u=np.linspace(0.,1.,26)
            curl=vec(cos(a+2.84*u),.28*u,sin(a+2.84*u))@B.T
            p=lerp(start,ctr+d*.091,u[:,None])+sin(u*pi)[:,None]*(up*.063+curl*.035)
            rad=(.005+.017*u+.003*cos(21*u+phase))*pulse
            self.strand(p,rad,3,7)
        # A compressing fluid seed precedes each shot. The opening expands and tears into a spray crown.
        alpha=np.linspace(0,tau,66,endpoint=False)[None,:]
        q=np.linspace(0.,1.,12)[:,None]
        envelope=window(age,-.163,-.039,.0,.104)
        radial0=np.sin(q*pi)*envelope*(.058+.013*sin(alpha*3+q*6+phase))
        seed=vec(radial0*cos(alpha),-.16*q*envelope,radial0*sin(alpha))@B.T+ctr
        self.grid(seed,4,True)
        u=window(age,-.01,.024,.048,.106)
        center=lerp(ctr,origin,ease(-.087,.0,age))+d*min(.145,max(0.,age)*1.72)
        lobes=.57+.27*sin(7*alpha+phase*.31)+.11*sin(14*alpha-31*age)+.05*cos(23*alpha)
        r=.046+.072*q+.022*np.sin(q*pi)+.033*sin(7*alpha+.4*phase)*q
        long0=(.068+.105*lobes)*q+.026*sin(alpha*10+43*age)*q
        crown=vec(cos(alpha)*r,-long0,sin(alpha)*r)*u
        self.grid(crown@B.T+center,0,True)
        self.strand(np.vstack([crown[-1],crown[-1,:1]])@B.T+center,.0029*u,1,5)
        for i in range(9):
            az=i*tau/9+.27*j
            dt=(i%4)*.005
            x=np.linspace(0,1,14)
            pressure=window(age,-.014+dt,.025+dt,.064+dt,.143+dt)
            extent=pressure*x
            rad1=(.037+x*(.123+.044*cos(i*7.)))*pressure
            path=vec(rad1*cos(az+x*.21),-extent*(.21+.1*sin(3.2*i)),rad1*sin(az+x*.21))
            self.strand(center+path@B.T,(.0027+.0052*sin(x*pi))*pressure,1,5)
        # Break up the collar with an independently timed fan of physical drops.
        h,v,dt,sz,l=rng.random((5,121));angle=h*tau
        start=dt*.058;life=age-start
        out=vec(cos(angle),0.,sin(angle))@B.T
        vel=out*(.39+1.04*v)[:,None]+d*(1.64+3.43*l)[:,None]+up*.27
        p=origin+.07*out+vel*life[:,None]-up*(4.905*life**2)[:,None]
        self.drops(p,vel-up*9.81*life[:,None],(.0013+.006*sz**2)*window(life,0.,.023,.103,.26))
    def build(self):
        self.depth=np.maximum(self.depth,38.*window(np.arange(self.count+1),3.,11.,143.,161.))
        for f in range(self.count+1):
            self.f=f;self.parts=[];self.U=0
            self.basic()
            self.burst((.153,-.202),24,.087,49,715)
            for event in launch:self.bolt(event)
            self.V.append(np.concatenate(self.parts,axis=0).astype('f'))
        np.savez_compressed(A/'FX_Volley.npz',v=np.array(self.V),f=np.vstack(self.F).astype('i'),mat=np.array(self.M,dtype='i'))
        print('Salvo water',len(self.V),'samples',len(self.V[0]),'vertices',flush=True)
def prototype():
    n=FX('Volley');n.parts=[]
    local_model(n,.32,1.72,1.,np.zeros(3),np.eye(3),1.72,1.)
    np.savez_compressed(A/'Lance.npz',v=np.concatenate(n.parts).astype('f'),f=np.vstack(n.F).astype('i'),mat=np.array(n.M,dtype='i'))
if __name__=='__main__':
    prototype();Volley('Volley').build()
