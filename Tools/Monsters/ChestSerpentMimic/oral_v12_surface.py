"""Physical-space mouth surface in cm. Shared by the sculpt and atlas baker."""
import numpy as np
from math import sin,cos,pi,exp,copysign
from oral_v10_field import smooth as ss

def smooth(a,b,x):
    u=min(1,max(0,(x-a)/(b-a)))
    return u*u*(3-2*u)
def weights(a,b,x):return x
def g(x):
    return exp(-x*x)

def profile(t,vals):
    # Local Hermite interpolation with zero derivatives at extrema.
    p=t*(len(vals)-1)
    j=min(int(p),len(vals)-2)
    a,b=vals[j:j+2]
    prev=vals[j-1] if j>0 else 2*a-b
    after=vals[j+2] if j+2<len(vals) else 2*b-a
    def slope(x,y):
        return 2*x*y/(x+y) if x*y>0 else 0.
    x=p-j
    return a+(b-a)*x*x*(3-2*x)+x*(1-x)*((1-x)*slope(a-prev,b-a)-x*slope(b-a,after-b))

def inlet(t,phi):
    # Angle starts at the left corner. Rim reaches further forward at the floor
    # and the roof so that the side fangs remain exposed in profile.
    a=phi-pi
    ct,st=cos(a),sin(a)
    curve=.64+.28*smooth(.18,.88,t)
    h=copysign(abs(ct)**curve,ct)
    k=copysign(abs(st)**curve,st)
    width=profile(t,[41.8,40.4,37.5,33.7,29.4,24.6,20,15.7,12.1,9.2,7.4])
    x=h*width-2.9*smooth(.23,.95,t)+.74*sin(6*t)*k
    # Sloped floor and vaulted palate, with the narrowest section below the sight line.
    roof=profile(t,[169.9,166.1,164.3,163.7,162.2,160.4,159.7,158.6,156,151.1,145.4])
    floor=profile(t,[134.5,138.6,139.6,140.5,141.5,142.3,143.8,145.9,146.8,144.4,139.5])
    mid=150.3+.65*sin(.17*x+5*t)+.032*x-7.95*smooth(.79,1,t)
    y=profile(t,[-87.1,-82,-77.3,-73,-68.1,-63,-58.2,-53.6,-49.9,-46.7,-44.4])
    y+=5.9*max(k,0)*(1-t)**2
    y+=26.6*abs(h)**7.5*(max(0,-y-44.4)/42.7)**1.43
    # The deep cross section turns toward the neck. Avoid the wood and the hard shelf.
    y+=.77*k*smooth(.72,1,t)
    z=mid+abs(k)*((roof if st>=0 else floor)-mid)
    flank=abs(h)
    # Cheek pillars are part of the wall mesh, not intersecting stalks.
    side=1 if h>=0 else -1
    arc=t+.036*side+.073*k*k+.018*sin(5*a)
    pillars=(2.72*g((arc-.32)/.079)+1.34*g((arc-.59)/.07))*flank**3
    fullness=(.42*sin(8*a+2.4*t)+.19*sin(13*a-3*t))*sin(pi*t)
    x-=side*(pillars+fullness*flank)
    if st>0:
        # Soft palate with a rounded overhang, shallow staggered lateral rugae.
        vault=1.53*g((t-.635-.053*sin(4*h))/.105)*g((h+.14)/.56)
        for station,xc,radius,bow,height in [
            (.215,-.45,.31,.078,.97),(.352,-.28,.37,.07,1.21),
            (.178,.34,.36,.053,.69),(.43,.42,.25,.086,1.15),
            (.565,-.6,.24,.11,.76),(.743,.39,.43,.06,.84)]:
            vault+=height*g((t-station-bow*(h-xc)**2)/.048)*g((h-xc)/radius)
        z-=k*(vault+fullness+.64*g((t-.59)/.16)*g((h+.33)/.22))
        z+=.48*sin(7*h+1.7)*k*smooth(.55,.9,t)
    else:
        # A paired, fleshy saddle rises continuously from the oral floor.
        # The central bed is lower than the two outer folds and disappears beneath the shaft.
        bed=4.15*g((x+.38)/10.6)*g((t-.484)/.252)
        for sign in (-1,1):
            track=sign*(6.44+2.14*sin(t*4.94)+.31*sign)
            bed+=(3.63+.32*sign)*g((x-track)/3.63)*g((t-.47-.032*sign)/.234)
            bed+=.89*g((x-track*1.61)/2.54)*g((t-.41)/.221)
        z+=(-k)*(bed+.38*fullness+.28*sin(7*t+.32*x)*sin(pi*t))
    # More jaw participation at the front. The lower half follows the tongue bed.
    lid=smooth(-.42,.46,k)
    lid*=1-.32*smooth(.57,1,t)
    return (x,y,z),weights('chest_lower','chest_lid',lid)


# Re-sample each half by length: the old angular spacing stretched the centre
# of the palate and pinched the shader between the cheek pillars.
ROWS,COLS=76,144
def half(upper):
    result=[]
    for i in range(ROWS+1):
        t=i/ROWS
        points=[]
        for phi in np.linspace(2*pi if upper else 0,pi,641):
            p,w=inlet(t,phi)
            points.append((*p,w))
        p=np.array(points)
        length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p[:,:3],axis=0),axis=1))]
        result.append(np.stack([np.interp(np.linspace(0,length[-1],COLS+1),length,c) for c in p.T],axis=-1))
    return np.asarray(result)

def foldmap(t,u,upper):
    # Variable-length rugae run obliquely, tapering into the surrounding mucosa.
    side=np.where(u<0,-1.,1.)
    q=abs(u)
    ridges=0
    shade=0
    def raise_fold(center,span,reach,curvature,thickness,height,slope):
        nonlocal ridges,shade
        x=(u-center)/span
        arc=reach+slope*x+curvature*x*x+.008*np.sin(5*x+center*11)
        d=(t-arc)/thickness
        roll=np.exp(-np.square(d))*np.exp(-x*x)
        sulcus=np.exp(-np.square((d-1.55)*1.32))*np.exp(-1.4*x*x)
        ridges+=height*(roll-.235*sulcus)
        shade+=sulcus*.82+.18*roll
    if upper:
        for item in [(-.22,.29,.163,.044,.028,.76,.025),(.36,.28,.20,.041,.034,.87,-.045),
            (-.45,.32,.286,.036,.030,.94,.05),(.12,.34,.351,.039,.034,1.1,-.036),
            (-.33,.25,.435,.05,.03,.78,.053),(.36,.25,.494,.032,.031,.82,-.046),
            (-.06,.39,.572,.042,.034,.83,.02),(-.39,.21,.666,.04,.035,.55,.054),
            (.17,.35,.75,.034,.034,.61,-.045)]:
            raise_fold(*item)
    else:
        for item in [(-.5,.18,.217,.035,.034,.50,-.047),(.52,.2,.246,.04,.031,.52,.045),
            (-.426,.165,.362,.051,.032,.67,-.062),(.44,.19,.395,.04,.034,.70,.058),
            (-.39,.18,.542,.036,.036,.63,-.083),(.35,.19,.591,.023,.032,.56,.091),
            (-.15,.25,.758,.032,.028,.46,-.051)]:
            raise_fold(*item)
    # Paired lateral lobes follow the curve but end short of the lumen centre.
    for j,(p,amplitude) in enumerate([(.247,.96),(.39,1.15),(.54,.78),(.704,.77)]):
        y=(q-.805)/.166
        offset=t-p-.027*side*np.sin(2.4+j)-.069*y*y-(.05 if upper else -.058)*y
        crest=np.exp(-np.square(offset/.038)-y*y)
        crease=np.exp(-np.square((offset-.057)/.027)-y*y)
        ridges+=amplitude*(crest-.18*crease)
        shade+=.8*crease
    # Small secondary unevenness crossing the primary fold direction.
    ridges+=(.115*np.sin(24*u+17*t+.54*np.cos(38*t))+.078*np.sin(35*t-13*u))*np.sin(np.pi*t)
    fade=(1-ss(.93,1,q))*ss(.055,.17,t)*(1-ss(.79,.95,t))
    return ridges*fade,np.minimum(1,shade*fade)

def build(upper):
    data=half(upper)
    p=data[:,:,:3]
    t=np.linspace(0,1,ROWS+1)[:,None]
    u=np.linspace(-1,1,COLS+1)[None,:]
    q=np.abs(u)
    if not upper:
        # Extend the complete lower rim round both rear molars. First row sits
        # inside the lower cuff, the second rises over it; the rim stays jaw-bound.
        knots=[0,.28,.477,.521,.551,.609,.725,.806,.84,.87,.91,.95,1]
        dx=[0,22,37.6,40.45,41.85,42.26,42.45,42.54,42.49,42.37,42.18,41.9,41.8]
        dy=[-89.5,-89.5,-89.25,-88.6,-86.4,-81.8,-72.45,-66.1,-63.5,-61.7,-60.8,-60.55,-60.5]
        dz=[132.8,132.75,132.57,132.79,133,133,133.1,133.38,133.54,134.8,139.1,144.3,150.3]
        rim=np.stack([np.sign(u)*np.interp(q,knots,dx),np.interp(q,knots,dy),np.interp(q,knots,dz)],axis=-1)
        fade=(1-ss(.86,1,q))
        xstretch=1-ss(.01,.46,t)
        # Sink into the teeth line for a genuine overlap, then turn back over a fleshy roll.
        edge=p[0:1].copy()
        p[:,:,:2]+=(rim[:,:,:2]-edge[:,:,:2])*xstretch[:,:,None]
        p[:,:,2]+=(rim[:,:,2]-edge[:,:,2])*(1-ss(.015,.228,t))
        p[:,:,2]+=fade*(3.48*ss(0,.053,t)*(1-ss(.053,.184,t))+
                      .43*np.exp(-((t-.07)/.037)**2)*np.sin(52*u+1.5*np.sin(19*u)))
        # No jaw opening displacement on the front or side cuff.
        data[:,:,3]*=1-fade*(1-ss(.03,.27,t))
    else:
        # The palate stays inside the tooth line.
        p[:,:,2]-=.31*np.exp(-((t-.11)/.075)**2)*(1-q*q)
    # Leave both joining columns coincident with the original commissures.
    for j,phi in [(0,0),(-1,pi)]:
        for i in range(ROWS+1):
            coords,lid=inlet(i/ROWS,phi)
            data[i,j]=(*coords,lid)
    ridges,shadow=foldmap(t,u,upper)
    # Displace into the oral space. Keep the projection monotone toward the throat.
    normal=np.zeros_like(p)
    normal[:,:,0]=-u**3
    normal[:,:,1]=-.24-.17*q
    normal[:,:,2]=(-1. if upper else 1.)*(1-q**3)
    normal/=np.linalg.norm(normal,axis=2,keepdims=True)
    p+=normal*ridges[:,:,None]
    return data,shadow

if __name__=='__main__':
    from pathlib import Path
    from make_chest_serpent_textures import TEX_DIR
    dest=TEX_DIR.parent/'V12_20261219'
    dest.mkdir(exist_ok=True,parents=True)
    a,b=build(False)
    c,d=build(True)
    np.savez(dest/'mouth_cm.npz',lower=a,upper=c,lower_shadow=b,upper_shadow=d)
