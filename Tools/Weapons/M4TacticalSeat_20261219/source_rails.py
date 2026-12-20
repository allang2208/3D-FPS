"""Extract M4 handguard surfaces in the WPN_root attachment frame, in mm.
Use the recorded game idle pose and the current laser placements, never render a frame."""
import sys,json,numpy as np
from pathlib import Path
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
root=Path(__file__).resolve().parents[3]
batch=Path(sys.argv[1])
rails=batch/'RedLaser_20261219'/'Game_R4'/'Rails'
def raw(file):
    with file.open('rb') as f:
        n,i=np.fromfile(f,dtype='<i4',count=2)
        v=np.fromfile(f,dtype='<f4',count=n*3).reshape(-1,3)
        t=np.fromfile(f,dtype='<u4',count=i).reshape(-1,3)
        return v,t
def surface(v,f,xs,zs,side=1,axis=0):
    sc=EmbreeScene();obj=TriangleMesh(sc,np.ascontiguousarray(v,'f'),np.ascontiguousarray(f,'i'))
    ys,z=np.meshgrid(-xs,zs)
    s=np.empty((ys.size,3),'f')
    s[:,1]=ys.ravel();s[:,axis]=100*side;s[:,2-axis]=z.ravel()
    d=np.zeros_like(s);d[:,axis]=-side
    a=sc.run(s,d,query='DISTANCE')
    return np.where((a<0)|(a>100),0,100-a).reshape(ys.shape)
if __name__=='__main__':
    for b in range(3):
        d=rails/('ue_m4a1__%s_1'%b)
        v,f=raw(d/'receiver.bin')
        print('body',b)
        ys=np.arange(248,388,2.)
        zs=np.arange(51,99,3.)
        for side in (1,-1):
            a=surface(v,f,ys,zs,side)
            print('SIDE',side)
            for z,line in zip(zs,a):
                sel=line[(ys>=297)&(ys<=356)]
                if side==1 or z in (60,69,78,87):
                    print('%4d'%z, np.round(sel.min(),1),np.round(sel.max(),1),''.join(' .:+=%MW#'[min(8,max(0,int((q-16)*.71)))] for q in line))
        print('GRIPS')
        for p in d.glob('*.bin'):
            if p.stem=='receiver':continue
            q,_=raw(p)
            print(p.stem, q.min(0).round(1),q.max(0).round(1))
