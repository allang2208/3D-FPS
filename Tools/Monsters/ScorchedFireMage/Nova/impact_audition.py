"""Local 3D timing study from two unmodified Colab takes. No UE asset writes."""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation
from preview_colab import norm, read_take

# Raising take, striking take, strike source segment, body squash, staff plant X/Z.
STUDIES = [
    ('15.2','8.4', 54,66,69, .100, -.336,.44),
    ('15.4','9.4', 24,35,40, .121, -.325,.485),
    ('15.1','11.1',30,43,49,.174, -.316,.568),
    ('15.3','10.4',72,86,96,.147, -.355,.54)
]


def ease(t,lo,hi):
    a=np.clip((t-lo)/(hi-lo),0.,1.)
    return a*a*(3.-2.*a)


def mix(a,b,t):
    return (1.-t)*a+t*b


def solve(a,tip,pole,l1,l2):
    # Solve a two-link arm or leg in the plane suggested by the source elbow or knee.
    n=norm(tip-a)
    d=np.clip(np.linalg.norm(tip-a),abs(l1-l2)+.027,(l1+l2)*.994)
    m=(l1*l1-l2*l2+d*d)/(2*d)
    lateral=pole-a
    out=norm(lateral-n*(n@lateral))
    return a+n*m+out*np.sqrt(max(0.,l1*l1-m*m)),a+n*d


def make(root, variant):
    intro,drive,prep,fast,stop,dip,x,z=STUDIES[variant]
    a,_,ma=read_take(root,intro)
    b,_,mb=read_take(root,drive)
    if len(a)<80 or len(b)<=stop+8: raise ValueError('Incomplete source sequence')
    # A single continuous timeline. Preserve the distinct source arcs. Slow
    # the held part only, then use the fastest part of each generated strike.
    t=np.arange(355)/60.
    lift=PchipInterpolator([0,.85,1.35,3.92,4.66,5.9],[0,21,31,62,73,84])(t)
    rush=PchipInterpolator([0,4.19,4.64,4.91,5.,5.16,5.9],
                            [0,max(0,prep-10),prep,fast,stop,stop+5,min(len(b)-1,stop+16)])(t)
    aa=PchipInterpolator(np.arange(len(a)),gaussian_filter1d(a,.65,axis=0),axis=0)(lift)
    bb=PchipInterpolator(np.arange(len(b)),gaussian_filter1d(b,.56,axis=0),axis=0)(rush)
    lengths=lambda i,j: np.median(np.linalg.norm(a[:,i]-a[:,j],axis=-1))
    out=[]
    foot=a[0].copy()
    for ankle,toe in [(7,10),(8,11)]:
        foot[[ankle,toe],1]-=foot[toe,1]-.03
    for i,sec in enumerate(t):
        f,g=aa[i],bb[i]
        load=ease(sec,4.13,4.63)
        drive_w=ease(sec,4.64,5.)
        rebound=ease(sec,5.18,5.89)
        sink=ease(sec,4.71,5.035)+.105*np.sin(np.pi*ease(sec,4.985,5.17))
        rise=ease(sec,.05,1.04)
        weight=load*(1-rebound)
        # Blend orientations on individual segments rather than shortening limbs.
        h=mix(f-f[0],g-g[0],weight)
        hip=f[0].copy()
        hip[[0,2]]=mix(foot[0,[0,2]],hip[[0,2]],.62)
        hip[1]=min(hip[1],.936)
        hip+=np.array([.016,-dip,.067])*sink*(1-rebound)
        hip=mix(hip,foot[0],rebound)
        # Limit hip height by the more extended of the planted legs. Do not
        # pull a heel into the air to compensate for a longer donor stance.
        for leg in (0,1):
            off=foot[1+leg]-foot[0]
            delta=hip+off-foot[7+leg]
            reach=.993*(lengths(1+leg,4+leg)+lengths(4+leg,7+leg))
            cap=foot[7+leg,1]-off[1]+np.sqrt(max(.001,reach**2-delta[0]**2-delta[2]**2))
            hip[1]=min(hip[1],cap)
        q=h.copy()
        q[0]=hip
        for j in (0,1):
            sign=1 if j==0 else -1
            q[1+j]=hip+foot[1+j]-foot[0]
            ankle=7+j
            pole=q[1+j]+np.array([.15*sign,-.33,.31])+.32*(f[4+j]-f[1+j])
            q[4+j],q[ankle]=solve(q[1+j],foot[ankle],pole,lengths(1+j,4+j),lengths(4+j,ankle))
            q[10+j]=q[ankle]+foot[10+j]-foot[ankle]
        # Preserve the generated shoulder lead, with the deepest floor strike
        # shortened so the fist can stop at a long staff grip instead.
        spine=mix(f-f[0],g-g[0],weight*(.60 if variant==2 else .88))
        lean=(8,13,6,8)[variant]*sink*(1-rebound)
        bend=Rotation.from_euler('x',lean,degrees=True)
        for k,parent in ((3,0),(6,3),(9,6),(12,9),(15,12),(13,9),(14,9),(16,13),(17,14)):
            direction=norm(mix(spine[k]-spine[parent],foot[k]-foot[parent],rebound))
            q[k]=q[parent]+bend.apply(direction)*lengths(parent,k)
        # Free arm uses the Colab counter-movement. Resist shoulders folding
        # into the ribcage by sending the elbow around the outside of the coat.
        lag=ease(sec,4.21,4.76)*(1-ease(sec,5.25,5.89))
        free=mix(f[20]-f[16],g[20]-g[16],lag)
        elbow=mix(f[18]-f[16],g[18]-g[16],lag)
        if variant in (0,1):
            # Retain the open-palm lead until the downswing. A arrests at the
            # ribs, B retracts farther and drives the elbow behind the torso.
            ready=ease(sec,3.68,4.63)
            pull=ease(sec,4.77,5.045)
            cue=ready*(1-ease(sec,5.16,5.78))
            ready_wrist=mix(np.array([.36,-.022,.426]),np.array([.17,-.31,-.06]),pull)
            ready_elbow=mix(np.array([.275,-.09,.12]),np.array([.19,-.148,-.24]),pull)
            if variant==1:
                ready_wrist=mix(np.array([.21,.04,.53]),np.array([.31,-.16,-.30]),pull)
                ready_elbow=mix(np.array([.23,.02,.195]),np.array([.13,-.01,-.33]),pull)
            free=mix(free,ready_wrist,cue*.84)
            elbow=mix(elbow,ready_elbow,cue*.84)
        free[0]=max(free[0],.13+.14*drive_w*(1-rebound))
        free=mix(free,foot[20]-foot[16],rebound)
        elbow=mix(elbow,foot[18]-foot[16],rebound)
        elbow[0]=max(.13,elbow[0])
        q[18],q[20]=solve(q[16],q[16]+free,q[16]+elbow+np.array([.10,-.04,-.08]),lengths(16,18),lengths(18,20))

        # Map the wrist drop onto the range between high hold and planted grip.
        hi=max(b[prep:fast+1,21,1])
        lo=b[stop,21,1]
        down=np.clip((hi-g[21,1])/max(.25,hi-lo),0,1)*ease(sec,4.66,4.85)
        if sec>=5: down=1.
        down=max(down,ease(sec,4.94,5.))
        hand=f[21].copy()
        hand[0]=min(-.255,hand[0])
        hand[2]=np.clip(hand[2],.16,.39)
        hand[1]=max(1.086,hand[1]+rise*(.11 if variant!=2 else .23))
        hand[1]+=.045*ease(sec,4.24,4.69)
        wrist=mix(hand,np.array([x,1.081,z]),down)
        wrist[2]+=.095*np.sin(down*np.pi)
        wrist[0]-=.047*np.sin(down*np.pi)
        wrist=mix(wrist,np.array([-.34,1.16,.295]),rebound)
        pole=q[17]+mix(np.array([-.295,-.08,-.21]),np.array([-.25,-.29,-.17]),rise)
        pole+=.27*(h[19]-h[17])
        q[19],q[21]=solve(q[17],wrist,pole,lengths(17,19),lengths(19,21))
        out.append(q)
    return np.array(out),60.,dict(raise_source=ma,slam_source=mb,
        preview_only=True,contact_frame=300,seconds=5.,foot_lock=True,staff_constraint=True)
