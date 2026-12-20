from common import *
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
def field(v,f,Y,Z,xd=1):
    sc=EmbreeScene();mesh=TriangleMesh(sc,np.ascontiguousarray(v,'f'),np.ascontiguousarray(f,'i'))
    x=v[:,0].max()+20 if xd==1 else v[:,0].min()-20
    y,z=np.meshgrid(Y,Z)
    p=np.column_stack((np.full(y.size,x),y.ravel(),z.ravel())).astype('f')
    d=np.zeros_like(p);d[:,0]=-xd
    dist=sc.run(p,d,query='DISTANCE')
    return np.where((dist>=0)&(dist<500),x-xd*dist,-999.*xd).reshape(y.shape)
if __name__=='__main__':
 for folder in body_files():
    if not (folder/'sources.txt').exists():continue
    n=name(folder);v,f=part(folder,'receiver');ds=[]
    for k in tags:
        p,t=part(folder,k);a=p[p[:,0]<=p[:,0].min()+.75]
        low,hi=a.min(0),a.max(0);ds.append([round(float(x),2) for x in [low[0],low[1],hi[1],low[2],hi[2]]])
    x,y0,y1,z0,z1=ds[0];y=(y0+y1)*.5;z=(z0+z1)*.5
    Y=np.arange(y-60,y+60,.1);Z=np.arange(z-24,z+24,.1)
    cut=field(v,f,Y,Z)
    np.savez(w/(n+'.npz'),X=cut,Y=Y,Z=Z)
    u=cut[230:250,390:810]
    top=np.max(u);lower=np.min(u)
    print(n,ds,'x',np.round([lower,top],3),'z',np.round([Z[cut[:,390:810].max(1)>=top-.1].min(),Z[cut[:,390:810].max(1)>=top-.1].max()],2),flush=True)
