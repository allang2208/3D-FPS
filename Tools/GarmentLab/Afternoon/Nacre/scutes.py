"""Oriented overlapping leaves fitted to continuous torso and sleeve coordinates (centimetres)."""
from needle import *
from scipy.ndimage import gaussian_filter
from lamella import u,v,F,size,n,edge

def smoothstep(a,b,q):return smooth((q-a)/(b-a))
def bell(q):return np.exp(-q*q)
# Filter the support before sampling: neighbouring leaves use exactly the same reference surface.
class Torso:
    def __init__(self):
        self.height=np.arange(71.,130.,.36)
        self.arc=np.linspace(-np.pi,np.pi,175)
        r=np.stack([basis.coat.ring(z,self.arc,0.) for z in self.height])
        self.xy=gaussian_filter(r[:,:,:2],(1.87,1.22,0),mode='nearest')
    def at(self,phi,z,extra):
        phi,z=np.broadcast_arrays(phi,z)
        ij=[(z-self.height[0])/.36,(phi+np.pi)*174/tau]
        q=np.stack([map_coordinates(img,ij,order=1,mode='nearest') for img in self.xy.transpose(2,0,1)]+[z],-1)
        direction=np.stack([np.sin(phi),np.cos(phi),np.zeros_like(z)],-1)
        return q+direction*np.asarray(extra)[...,None],direction
def belt_height(x):return 103.98+.162*x+.51*np.sin(.18*x-.41)

def set_scales(ranks=None):
    hull=Torso()
    rng=np.random.default_rng(7545)
    def leaf(label,field,row,c,col,tile,group,wt=None):
        # Each tip changes length, curvature and lateral drift. The rim returns to a buried heel.
        sign=np.sign(c)
        phase=rng.uniform(-1,1)
        keel=.014*phase
        power=rng.uniform(1.28,1.77)
        f=(np.sqrt(u*u+.006)**power-.006**(.5*power))/(1.006**(.5*power)-.006**(.5*power))
        tip=1.-f
        drop=(1.191+(.701+.107*phase+.076*np.cos(col*2.13+row))*tip+.053*u*phase)*v
        width=(.506+.009*np.cos((v-.55)*3.4))*(1-.039*smoothstep(.79,1.,v))
        s=c+width*u+(keel+.012*sign)*drop
        # Roll the outside corner into the lining, with no rectangular step at the end of a rank.
        outer=smoothstep(.23,.99,sign*u) if abs(c)==col and col else 0.
        drop+=outer*(1.-v)*.255
        s-=outer*sign*(.024+.21*(1-v)**2)
        q,D=field(s,row+drop)
        if wt is None:
            p,_=field(np.full(3,c),row+np.array([.07,.72,1.21]))
            w=basis.coat.wt(p)
            wt=mix(mix(w[0],w[1],.61),w[2],.235)
        rib=bell((u-.052*np.sin(4*v+phase))/.189)
        lift=.334*drop+(.117*tip+.073*rib)*(.62+.38*v)+edge*1.14
        lift+=.034*np.sin(3.2*u+phase)*np.sin(v*np.pi)-.098*outer*(1-v)
        if group=='shoulder':lift*=.72
        if group=='hinge':lift*=.495
        if group=='wrap':lift*=.865
        if group=='hip':lift*=.91
        P=q+D*lift[:,None]
        tex=(np.array([tile%4,tile//4])+np.stack([.5+.45*u,.05+.9*v],axis=1))*.25
        i=size//2+n//2
        facing=np.dot(np.cross(P[i+1]-P[i-1],P[i+n]-P[i-n]),D[i])
        sheet(P,wt,tex,F if facing>0 else F[:,::-1],3,label)
    if ranks:
        ranks(hull,leaf)
        return hull
    def breast(s,y):
        sweep=.052*np.tanh(s*.81)*y
        phi=.198*(s+sweep)*(1+.034*np.sin(.78*y)-.068*smoothstep(3,7.4,y))
        x=14.1*np.sin(phi)
        bias=smoothstep(2,8.7,y)
        z=125.48-2.135*y+1.06*np.abs(phi)**1.49+.45*np.sin(phi*2.97+.12*y)
        z+=1.18*np.sin(1.73*phi)**2*bell((y-3.2)/2.24)
        # A shallow central point becomes diagonal over the waist fastening.
        z+=bias*(.173*x+.24-.65*np.exp(-((x+3.4)/5.3)**2))+.12*np.sin(1.98*s+y*.89)
        clearance=.59+.26*bell((z-117.3)/3.1)
        return hull.at(phi,z,clearance)
    # Backing terminates above the free tips and is inset from the curved outer edges.
    s,y=np.meshgrid(np.linspace(-4.43,4.43,50),np.linspace(-.1,7.64,23))
    liner,D=breast(s,y)
    liner-=D*.277
    surface('Indented_binding',liner,basis.coat.wt(liner),'Ink')
    for row,count in enumerate((11,10,11,10,11,10,9,8)):
        half=(count-1)*.5
        for j in range(count):
            leaf('Scale_breast_%02d'%row,breast,row,j-half,half,(j*7+11*row)%16,'breast')
    # Long diagonal tassets fan out from either side of the open coat. Both heads start under the belt.
    for sign,side in [(-1,'r'),(1,'l')]:
        def hip(c,y):
            down=smoothstep(0.,7.7,y)
            a=.534+.172*c+.033*y-.046*np.sin(.62*y)
            phi=sign*a
            x=14.44*np.sin(phi)
            z=belt_height(x)-.58-2.52*y-down*(.88*np.sin(c*.82)+.93*sign)
            z+=.121*np.sin(2.16*c+1.35*y)
            return hull.at(phi,z,.47+.59*smoothstep(.0,1.68,y))
        for row,count in enumerate((6,5,6,5,4,3,2)):
            half=(count-1)*.5
            for j in range(count):
                leaf('Scale_flank_'+side,hip,row,j-half,half,(j*5+row*11+sign)%16,'hip')
        p,w,N=M.all_layers['Sleeve_'+side]
        centre=10 if sign==1 else 30
        support=np.pad(p[:,:-1],((0,0),(10,10),(0,0)),mode='wrap')
        normals=np.pad(N[:,:-1],((0,0),(10,10),(0,0)),mode='wrap')
        def shoulder(s,y):
            # Wrap toward the biceps. Keep the lowest row clear of the elbow.
            k=centre+sign*(s*2.83-1.93+.118*y)
            i=10.23+.88*sign+1.65*y+.77*np.cos(s*.78+.43)-.21*s
            def interp(img):
                return np.stack([map_coordinates(chan,[i,k+10],order=1,mode='nearest')
                                 for chan in img.transpose(2,0,1)],axis=-1)
            normal=unit(interp(normals))
            return interp(support)+.202*normal,normal
        for row,count in enumerate((7,8,7,6,5)):
            half=(count-1)*.5
            for j in range(count):
                c=j-half
                i=round(10.23+.88*sign+1.69*row+.86*np.cos(c*.78+.43)-.24*c)
                k=round(centre+sign*(c*2.83-1.93+.118*row))%40
                wt=mix(w[i,k],w[i+2,k],.58)
                leaf('Shell_mantle_'+side,shoulder,row,c,half,(5*j+7*row+sign)%16,'shoulder',wt)
        # Skived cloth turn over the elbow. Edges travel with the same sleeve stations.
        I,J=np.meshgrid(np.linspace(20.75,22.34,7),np.arange(41),indexing='ij')
        q,bind,D=pad('Sleeve_'+side,I,J,.14+.15*np.sin((I-20.75)*np.pi/1.59))
        surface('Indigo_turn',q,bind,'Ink')
        for b in (1,-2):thin_tube('Sleeve_welt',q[b]+D[b]*.038,.054,bind[b],'Leather',5)
    return hull
