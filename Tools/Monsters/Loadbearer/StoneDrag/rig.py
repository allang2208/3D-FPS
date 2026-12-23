"""Right arm and tether geometry. Coordinates in cm, forward -Y, up +Z."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'StoneCast'))
from stone import *
from scipy.spatial import ConvexHull
V=np.load(b/'SM_LB_OathStone.npz')['V']
hull=V[ConvexHull(V).vertices];pin=V[V[:,2].argmax()];eyelet=np.array(mount['eye'])
cable=sum(mount['pitch_cm']);taut=cable-.12
up=unit(np.array([0.,-.990,-.14]))
def rest(theta):
    r=np.radians(theta)
    z=np.array([np.sin(r),np.cos(r),0])*np.sqrt(1-up[2]**2);z[2]=up[2]
    return triad(z,np.array([0.,0.,1.]))@triad(np.array([0.,0.,1.]),up).T
def support(r):return .12-(r[...,2,:]@hull.T).min(-1)+(r@eyelet)[...,2]
flat=support(rest(0.))
home=np.array([-151.,268.,flat])
yaw0=-39.
neutral=np.array([66.,8.,-9.,36.,-53.,2.,-6.,5.])
def apply(body,x):
    U=turn(x[:,:3])@q(R0,'upperarm_r')[0]
    D=U@turn((x[:,3]-bend)[:,None]*hinge)@turn(x[:,4,None]*unit(G))
    T=D@turn(x[:,5:])
    for k,r in zip(('upperarm_r','lowerarm_r','hand_r'),(U,D,T)):place(body,k,r)
    src=parts(np.repeat(idle[None],len(x),axis=0))
    for k in [s[:-1]+'r' for s in hand_keys]+['grip_r']:follow(body,k,src)
def idle_pose(key):
    src=np.load(b/('V24_Hold.npy' if key=='Hold' else 'V21_Stride.npy'))
    body=parts(src);n=len(src);t=np.linspace(0,2*np.pi,n)
    amp=1 if key=='Stride' else .3
    x=neutral+amp*np.sin(t)[:,None]*[1.7,-1.,1.,2.3,1.,0.,0.,0.]
    x+=amp*(1.-np.cos(t))[:,None]*[1.,.7,-1.,2.,-1.,0.,0.,0.]
    apply(body,x)
    return collect(body)
def arms(key):
    short=key=='StoneCheck'
    data=np.load(b/('V24_'+key+'.npz'))
    body=parts(data['poses'])
    X=np.load(b/('V24_close.npy' if short else 'V24_arm.npy'))
    # Right fist stays low as the weight falls. Draw the elbow back only
    # when the broad face has settled and the spare chain can be gathered.
    high=line([(0,*neutral),(9,62,9,-13,46,-46,1,-7,5),(17,48,18,-23,60,-19,2,-7,4),
        (26,21,33,-31,79,23,3,-3,2),(36,*X[36])])
    X=blend(high,X,ease(17,36))
    back=line([(76,*X[76]),
       (86,23 if not short else 36,64 if not short else 67,-1,62 if not short else 71,44,2,-8,-3),
       (94,17 if not short else 28,53 if not short else 56,-5,62 if not short else 73,34,2,-6,-3),
       (100,16 if not short else 26,48 if not short else 50,-10,62 if not short else 74,32,1,-7,-2),
       (107,25 if not short else 36,39 if not short else 42,-20,70,32,0,-6,0),
       (114,43,30,-30,66,18,-1,-6,2),
       (123,64,19,-35,51,-15,0,-6,4),
       (132,75,14,-24,32,-49,2,-6,4),
       (140,71,11,-15,31,-57,2,-6,5),(154,*neutral)])
    X=blend(X,back,ease(74,89))
    X+=pulse(0,13,17,29)[:,None]*[9.,15.,-4.,10.,18.,0.,0.,0.]
    X+=pulse(6,12,16,22)[:,None]*[0.,4.,0.,1.,0.,0.,0.,0.]
    apply(body,X)
    return body,data,X
if __name__=='__main__':
    for k in ['Hold','Stride']:
        pose=parts(idle_pose(k));print(k)
        for v in (loc(pose,'lowerarm_r'),loc(pose,'hand_r'),grip(pose)[0],chain_end(pose)):
            print(v[0].round(),v.min(0).round(),v.max(0).round())
    for key,offset,theta in [('StoneCast',416,120),('StoneCheck',306,99)]:
        body,data,x=arms(key)
        B=chain_end(body)
        r=rest(theta);pt=np.array([0.,-offset,0.])+r@(eyelet-pin);pt[2]=flat
        print(key,pt)
        for i in [0,8,16,22,27,32,36,72,78,82,86,90,94,97,100,103,106,109,112,116,120,124,129,134,141,148,156]:
            print(i,*B[i].round().astype(int),round(norm(B[i]-(home if i<40 else pt))))
