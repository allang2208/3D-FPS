"""Fit hand orientation, palm and individual finger articulations to the actual font in local mm."""
from stone import *
from scipy.optimize import least_squares
from scipy.ndimage import maximum_filter,gaussian_filter,map_coordinates
base=Path(os.environ['DN_BASE'])
src=base/'Garment_R5'/'Author'
spec=json.loads((src/'Skeleton.json').read_text())
sk=spec['bones']; skin=np.load(src/'Skin.npz')
def unit(x):return x/np.maximum(1.e-10,np.linalg.norm(x,axis=-1,keepdims=True))
def xyz(rx=0.,ry=0.,rz=0.):return Rotation.from_euler('xyz',[rx,ry,rz],degrees=True).as_matrix()
def basis(y,z):
    y=unit(y);x=unit(np.cross(y,z))
    return np.stack([x,y,np.cross(x,y)],1)
def head(n):return np.array(sk[n]['head'],float)
def axis(n):return unit(np.array(sk[n]['tail'])-head(n))
def bonespace(n):return basis(axis(n),sk[n]['axis'])
def fit():
    v=np.load(base/'Garment_R4/Author/Body.npz')['pos']*1000
    d=np.load(W/'Author/Carving.npz')
    # Outer contact envelope of the sculpt. Include raised trim, stem and seam repair.
    q=d['v'][d['q']]
    env=np.zeros((332,720))
    for u in np.linspace(0.,1.,13):
        for t in np.linspace(0.,1.,9):
            x,y,z=((1-u)*(q[:,0]*(1-t)+t*q[:,1])+u*(q[:,3]*(1-t)+t*q[:,2])).T
            az=np.arctan2(x,-y)
            np.maximum.at(env,(np.clip(np.rint(z).astype(int),0,331),np.rint(az*360/pi).astype(int)%720),np.hypot(x,y))
    env=np.maximum(env,radius(np.arange(720)[None,:]*pi/360,width(np.arange(332)[:,None])))
    env=gaussian_filter(maximum_filter(env,(3,3)),(.93,.89))
    def distance(pts):
        x,y,z=pts.T;a=np.arctan2(x,-y)
        dist=np.hypot(x,y)-map_coordinates(env,[z,np.mod(a*360/pi,720)],order=1,mode='nearest')
        return np.maximum.reduce([dist,-z,z-328+chip(a)])
    record={}
    for s,side in [(1,'_l'),(-1,'_r')]:
        name='hand'+side;wrist=head(name);right=s<0
        ids=(s*v[:,0]>310)&(v[:,2]<971)
        pos=v[ids];mapping=skin['DN4_DressedBody|bones'][ids];vals=skin['DN4_DressedBody|weights'][ids]
        names=skin['names'].tolist()
        digits=['thumb','index','middle','ring','pinky']
        labels=[d+'_%02d'%j+side for d in digits for j in (1,2,3)]
        parent=[sk[k]['parent'] for k in labels]
        weights=np.stack([(vals*(mapping==names.index(n))).sum(1) for n in labels],axis=1)
        pad=[np.flatnonzero(weights[:,j]>.57) for j in range(15)]
        palm=np.flatnonzero((pos[:,2]<935)&(pos[:,2]>899)&(abs(pos[:,1])<30)&(s*pos[:,0]<379))
        pts=np.array([head(n) for n in labels]);tips=np.array([sk[n]['tail'] for n in labels])
        rest=np.array([bonespace(n) for n in labels]);pidx=np.arange(1,15,3)
        origin=[-171.,-88.,243.] if right else [105.,12.,-23.]
        f=unit([.85,-.45,.31] if right else [-.91,-.31,.34])
        radial=np.array([.42,.91,0.] if right else [0,0,-1.])
        orientation=np.stack([unit(radial-f*np.dot(radial,f)),unit(np.cross(-f,radial)),-f],axis=1)
        if right:
            target=np.array([[-121,-88,318],[-32,-175,317],[-13,-164,286],[-35,-165,254],[-62,-159,229]])
            curl=[3,8,11,12,13,13,12,11,11,10,10,8,8,8,9]
        else:
            target=np.array([[43,-81,29],[-88,-69,6],[-100,-34,6],[-90,-5,2],[-68,15,-7]])
            curl=[-7,3,10,-6,4,15,-4,6,13,-7,7,10,-7,7,10]
        default=np.r_[origin,[0.,0.,0.],curl,[0.]*5]
        sc=np.r_[[13,18,17],[14,14,14],[25,23,20]+[17,14,12]*4,[32.,9.,8.,8.,9.]]
        def transform(x):
            R=xyz(*x[3:6])@orientation
            rot=np.zeros((15,3))
            rot[:,0]=x[6:21];rot[::3,2]=x[21:]
            dr=rest@Rotation.from_euler('xyz',rot,degrees=True).as_matrix()@rest.transpose(0,2,1)
            m=np.zeros_like(dr);joints=np.zeros_like(pts)
            m[::3]=R@dr[::3];joints[::3]=(pts[::3]-wrist)@R.T+x[:3]
            for i in [1,2]:
                m[i::3]=m[i-1::3]@dr[i::3]
                joints[i::3]=joints[i-1::3]+np.einsum('ijk,ik->ij',m[i-1::3],pts[i::3]-pts[i-1::3])
            start=x[:3]-R@wrist
            off=joints-np.einsum('ijk,ik->ij',m,pts)
            position=pos@R.T+start
            position+=np.einsum('ijk,ik->ij',(weights@(m-R).reshape(15,9)).reshape(-1,3,3),pos)+weights@(off-start)
            ends=np.einsum('ijk,ik->ij',m,tips)+off
            return R,m,joints,ends,position
        def goal(x):
            R,m,joints,ends,skinpos=transform(x);dist=distance(skinpos)
            touch=np.array([np.min(dist[i]) for i in pad])
            # A thumb on the wall, four digits curled round the arc, opposite palm level under the base.
            aim=(ends[2::3]-target)/[16,15,14]
            gap=np.linalg.norm(ends[5::3]-ends[2:-1:3],axis=1)
            support=[0.]
            if not right:
                support=[.62*(np.min(dist[(skinpos[:,0]>u)&(skinpos[:,0]<u+20)&(abs(skinpos[:,1])<55)])-.24) for u in [-42,-22,-2,18,38]]
            return np.r_[support,(x-default)/sc,aim.ravel(),np.minimum(dist-.12,0.)*.53,
                     np.maximum(touch-.95,0.)*np.tile([.097,.26,.49],5),
                     (np.min(dist[palm])-.95)*.54,np.minimum(gap-20.,0.)*.49]
        result=least_squares(goal,default,bounds=(default-np.minimum(2.6*sc,np.r_[[52.]*6,[48.]*15,[55.]*5]),
                                      default+np.minimum(2.6*sc,np.r_[[52.]*6,[58.]*15,[55.]*5])),ftol=2.e-5,max_nfev=64,diff_step=.0001)
        R,m,joints,ends,skinpos=transform(result.x)
        record[side]=dict(position=result.x[:3].tolist(),rotation=R.tolist(),digits={n:r.tolist() for n,r in zip(labels,m)},parameters=result.x.tolist())
        print(name,'wrist',result.x[:3].round(2),'tips',ends[2::3].round().tolist(),flush=True)
    (W/'Author/Grasp.json').write_text(json.dumps(record,indent=2))
if __name__=='__main__':fit()
