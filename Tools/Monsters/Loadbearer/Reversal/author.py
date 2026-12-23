"""Stone double sweep. Skeleton curves only. Chaos never reads a pose for the load."""
import numpy as np,sys,json
from pathlib import Path
from scipy.spatial.transform import Rotation as R,Slerp
from scipy.interpolate import PchipInterpolator as Pchip
root=Path(sys.argv[1]);b=root/'Master'
spec=json.loads((b/'bind.json').read_text());names=list(spec)
at={k:np.array(v[1]) for k,v in spec.items()}
parent={k:v[0] for k,v in spec.items()}
source=np.load(b/'Sweep33.npz')['poses']
old=dict(zip(names,source.swapaxes(0,1)))
keys=np.arange(len(source))
hands=np.load(b/'hands.npz');basis=np.load(b/'layout.npz')['handBasis']
def loc(m,k):return m[k][:,:3,:3]@at[k]+m[k][:,:3,3]
def q(k):return old[k][:,:3,:3]
def tr(a):return a.transpose(0,2,1)
def sample(r,t):return Slerp(keys,R.from_matrix(r))(t).as_matrix()
def turn(d):return R.from_euler('xyz',d,degrees=True).as_matrix()
def matrix(k,r,p):
    o=np.tile(np.eye(4),(len(r),1,1));o[:,:3,:3]=r;o[:,:3,3]=p-r@at[k];return o
def phase(points,f):
    k=np.array(points,float)
    return Pchip(k[:,0],k[:,1],extrapolate=False)(f).clip(0,156)
def compose(name,tracks):
    n=len(tracks['pelvis']);f=np.arange(n);result={}
    reverse=name=='StoneReturn'
    def build(k):
        if k in result:return
        p=parent[k]
        if not p:
            result[k]=np.repeat(old[k][:1],n,axis=0);return
        build(p)
        t=tracks.get(k,tracks['pelvis'])
        if k=='pelvis':
            xyz=Pchip(keys,loc(old,k),axis=0)(t)
        else:xyz=loc(result,p)+result[p][:,:3,:3]@(at[k]-at[p])
        r=sample(q(k),t)
        if reverse:
            # The hips unwind first. Keep the loaded humerus in clavicle
            # space; carry the hinge, wrist and closed fingers as one chain.
            if k.startswith(('upperarm','lowerarm','hand','chain','grip','thumb','index','middle','ring','pinky','apron','stele','crown')):
                r=result[p][:,:3,:3]@sample(tr(q(p))@q(k),t)
            if k in ('clavicle_r','clavicle_l','chest','spine','neck','head'):
                u=Pchip([0,7,16,25,35,52,70,99],[0,-.45,.1,.95,1.,.42,.08,0])(f)
                angles={'clavicle_r':[-9,8,-9],'clavicle_l':[6,-5,-9],
                        'chest':[-4,5,-7],'spine':[-3,3,-4],'neck':[4,-2,4],'head':[1,0,2]}
                r=turn(u[:,None]*angles[k])@r
        result[k]=matrix(k,r,xyz)
    for k in names:build(k)
    poses=np.stack([result[k] for k in names],1)
    if reverse:poses[0]=opening[82]
    else:poses[0]=source[0]
    poses[-1]=source[0]
    grip=poses[:,names.index('hand_r')]
    center=grip[:,:3,:3]@hands['right_center']+grip[:,:3,3]
    gripR=grip[:,:3,:3]@basis
    pin=center+40*gripR[:,:,2]
    print(name,'frame, forward, lateral, z',np.c_[f,-pin[:,1],-pin[:,0],pin[:,2]][::5].round().astype(int)[:19])
    np.savez_compressed(b/(name+'.npz'),poses=poses,shift=np.zeros((n,3)),gripP=center,gripR=gripR)
    return poses
# Primary stays committed through f22. A steep attack segment, a recoil
# and a slow loading of the other side precede the conditional cut.
main=phase([(0,0),(12,12),(22,22),(32,35),(39,46),(43,52),(48,62),(53,72),(59,82),
            (65,88),(69,90.5),(76,92),(82,93),(88,96),(103,113),(124,136),(145,156)],np.arange(146))
opening=compose('StoneSweep',{k:main for k in names})
# A new recovery and independently phased reversal on the same grip.
f=np.arange(100)
def countertrack(d):
    return phase([(0,93),(6,87),(11+d,81),(20+d,68),(29+d,48),(37+d,39),
                  (47+d,33),(58+d,30),(73,21),(87,8),(99,0)],f)
tracks={}
for k in names:
    if k in ['pelvis','root'] or k.startswith(('thigh','calf','foot','ball','apron')):delay=-3
    elif k in ['spine','neck','head']:delay=-1
    elif k in ['chest','clavicle_l'] or k.endswith('_l'):delay=0
    elif k=='clavicle_r':delay=2
    elif k=='upperarm_r':delay=3
    else:delay=4
    tracks[k]=countertrack(delay)
returning=compose('StoneReturn',tracks)
(root/'Receipts/motion.json').write_text(json.dumps(dict(
 StoneSweep=dict(fps=60,frames=len(main),seconds=(len(main)-1)/60,decision=82,open=37,close=68),
 StoneReturn=dict(fps=60,frames=len(f),seconds=(len(f)-1)/60,open=11,close=49)),indent=2))
