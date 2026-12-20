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

def depth(v,f,X,Y):
    sc=EmbreeScene();mesh=TriangleMesh(sc,np.ascontiguousarray(v,'f'),np.ascontiguousarray(f,'i'))
    x,y=np.meshgrid(X,Y);pts=np.column_stack([x.ravel(),y.ravel(),np.full(x.size,-81.)]).astype('f')
    d=np.zeros_like(pts);d[:,2]=1
    return (sc.run(pts,d,query='DISTANCE')-81.+57.765).reshape(y.shape)
def local(v,k):
    return np.c_[.439-v[:,1],v[:,0]+(25. if k=='angled' else 5.),v[:,2]-57.765]
def blankshape(i,k):
    return get(old/f"assembly_{i}___{k.replace('tactical_','')}.npz")
if __name__=='__main__':
    for k in handles:
        v,f,ids=fixture(batch/'Inputs'/(k+'.bin'))
        for i in (1,2):
            V,T=blankshape(i,k)
            X=.439+np.arange(-16,16.05,.15);Y=np.arange(-40,67,.15)
            d=depth(V,T,X,Y)
            np.savez(w/f'gap_{i}_{k}.npz',D=d,X=X,Y=Y)
            a=local(v,k);lo,hi=a[a[:,2]>-57.9].min(0),a[a[:,2]>-57.9].max(0)
            y=(Y>lo[1])&(Y<hi[1]);mid=d[y][:,abs(X-.439)<10.1]
            print(i,k,np.round([lo[1],hi[1]],1),np.round([mid.min(),mid.max()],3),[(round(float(e.min()),3),round(float(e.max()),3)) for e in d[y].T[::33]])
