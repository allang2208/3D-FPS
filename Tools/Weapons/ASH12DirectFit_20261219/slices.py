from common import *
sys.path.append(str(root/'Tools/Weapons/ASH12TacticalReview_20261219'))
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
def check(v,f,s):
    sc=EmbreeScene();mesh=TriangleMesh(sc,np.ascontiguousarray(v,'f'),np.ascontiguousarray(f,'i'))
    Y=np.arange(-4,15,4);X=np.arange(-16,18,1.)
    x,y=np.meshgrid(X,Y)
    p=np.column_stack([x.ravel()+.439,y.ravel(),np.full(y.size,-85 if s==1 else -35)]).astype('f')
    d=np.zeros_like(p);d[:,2]=s
    dist=sc.run(p,d,query='DISTANCE')
    m=np.where((dist>=0)&(dist<70),p[:,2]+s*dist,0.).reshape(y.shape)
    st=m.max(0)
    print(' '.join('%4.2f'%i for i in st[16:]))
for k in ['vertical','tactical_vertical','angled','canted','prism']:
    print(k)
    v,f,ids=fixture(batch/'Inputs'/(k+'.bin'))
    v=np.c_[.439-v[:,1],v[:,0]+(25 if k=='angled' else 5),v[:,2]-57.765]
    check(v,f,-1)
    for i in [1,2]:
        p,t=get(old/f"assembly_{i}___{k.replace('tactical_','')}.npz");check(p,t,1)
