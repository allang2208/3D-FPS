"""Original model take 55, converted from source axes to the project viewmodel reference."""
from capture import *
studio=base/'Work/PKM_ReloadStudy_20261228/ref'
if not (studio/'native/anim_55.npz').exists():studio=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/'PKM_MW19_GMod_20261220'/directory.name/'Reference'
def native_track():
 inp=json.loads((studio/'source.json').read_text(encoding='utf8'))
 if not (inp['names']==info['names'] and inp['model_sha256']==info['model_sha256'] and inp['sequences']['lookat01']['anim_indices']==[55]):raise ValueError('Unexpected model or take')
 f=np.load(studio/'native/anim_55.npz')
 p,q=f['p'].astype(float),f['q'].astype(float)
 n=2*len(p)-1
 pp=np.empty((n,*p.shape[1:]));qq=np.empty((n,*q.shape[1:]))
 pp[::2]=p;qq[::2]=q;pp[1::2]=(p[1:]+p[:-1])*.5
 qq[1::2]=unit(q[:-1]+q[1:]*np.where((q[:-1]*q[1:]).sum(2,keepdims=True)<0,-1,1))
 src=forward(trs(pp,qq),info['parents'])
 gun=P@src[:,joint('tag_sling'),:3,:3]@C.T@S
 pts=src[:,:,:3,3]@P.T*2.54
 mid=pts[:,joint('tag_sling')]+carry(gun,np.array([0.,7.6,-6.25]))
 rel=(pts-mid[:,None])@gun
 return src,pts,rel,gun,mid
def relative_clip():
 # Align the native arm to the production gun for each sample. No new camera or mechanical channels.
 src,pts,rel,gun,mid=native_track()
 original=pose(read('inspect'))
 B=rotations(original,root)
 O=original[:,root,:3,3]
 points=rel@T(B)+O[:,None]
 shift=B@T(gun)
 src[:,:,:3,:3]=(P.T@shift@P)[:,None]@src[:,:,:3,:3]
 return src,points,rel,B,O
frame_index=np.arange(343)
def weight(start,end):return ease(start,end,frame_index)
def arc(a,b,c,d):return weight(a,b)*weight(d,c)
def slerp(x,y,amount):
 delta=R.from_matrix(y@T(x)).as_rotvec()
 return R.from_rotvec(delta*amount[:,None]).as_matrix()@x
def filter_rot(rot,radius):
 q=R.from_matrix(rot).as_quat()
 q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(1)<0.,-1.,1.))[:,None]
 return R.from_quat(smooth(q,radius,axis=0,mode='nearest')).as_matrix()
def to_local(g):
 m=np.linalg.inv(g[:,np.maximum(0,parents)])@g
 m[:,0]=g[:,0]
 sc=np.linalg.norm(m[...,:3,:3],axis=-2)
 q=R.from_matrix((m[...,:3,:3]/sc[...,None,:]).reshape(-1,3,3)).as_quat().reshape(*sc.shape[:2],4)
 q[1:]*=np.cumprod(np.where((q[:-1]*q[1:]).sum(-1,keepdims=True)<0.,-1.,1.),axis=0)
 return np.concatenate((m[...,:3,3],q,sc),-1)
