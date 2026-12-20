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

from hands import *
def runs(mask,Y):
    ii=np.flatnonzero(np.diff(np.r_[0,mask.astype(int),0]))
    return [(round(float(Y[i]),1),round(float(Y[j-1]),1)) for i,j in ii.reshape(-1,2) if j-i>=5]
if __name__=='__main__':
    for i,name in enumerate(names):
        for s in (1,2):
            sign=1 if s==1 else -1
            p,t=geo(i) if not i else fetch(f'{i}_laser')
            v=p*[sign,1,1];Y=np.arange(-65,240,.2);Z=np.arange(-28,28,.2)
            R=field(v,t,Y,Z)
            np.savez(w/f'side_{i}_{s}.npz',Y=Y,Z=Z,R=R)
            print(name,s,'surface',' '.join('%g:%0.1f'%(y,R[140,int((y+65)*5)]) for y in range(-30,110,10)))
            if i>0:
                V,T=fetch(f'{i}_laser_side{s}')
                track=field(V*[sign,1,1],T,Y,Z)
            else:track=R.copy();track[:,Y>92]=-999.
            section=(Y>=-22)&(Y<87)
            crown=track[140,section].max()
            valid=Z[track[:,section].max(1)>crown-.22]
            print('  crown',round(float(crown),3),round(float(valid.min()),2),round(float(valid.max()),2),runs(track[140]>crown-.22,Y)[:15])
            a,f=surface(i,'base');q=a[(a[:,2]>-21)&(a[:,0]*sign>21)]
            if len(q):print('  fingertips',q.min(0).round(2),q.max(0).round(2))
        p,t=geo(i) if i==0 else fetch(f'{i}_laser')
        v=p[:,[2,1,0]]*[-1,1,1]
        R=field(v,t,Y,Z)
        np.savez(w/f'bottom_{i}.npz',Y=Y,Z=Z,R=R)
        print('bottom',name,' '.join('%d:%.1f'%(y,R[140,int(5*(y+65))]) for y in range(-35,236,10)))
