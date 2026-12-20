"""Use the first tactical component and the registered slot-one mesh.
Measure the fitted clamp's load-bearing surface, not its bounding-box centre."""
from source_rails import *
from scipy.ndimage import minimum_filter
mounts=Path(sys.argv[2])
def samples(v,f,Y,Z,sign):
    obj=EmbreeScene();mesh=TriangleMesh(obj,np.ascontiguousarray(v,'f'),np.ascontiguousarray(f,'i'))
    y,z=np.meshgrid(Y,Z)
    org=np.stack([np.ones_like(y)*90*(sign<0),-y,z],-1).reshape(-1,3).astype('f')
    direction=np.zeros_like(org);direction[:,0]=sign
    hit=obj.run(org,direction,query='DISTANCE')
    return np.where((hit<0)|(hit>89.9),(-500 if sign<0 else 500),org[:,0]+sign*hit).reshape(y.shape)
def fits(body,side=1):
    case=rails/f'ue_m4a1__{body}_1'
    v,f=raw(case/'receiver.bin')
    # Reflect only the sampling frame onto the selected + or - X side.
    v[:,0]*=side
    y=np.arange(212,418,.2);z=np.arange(32,116,.2)
    surfaceH=samples(v,f,y,z,-1)
    grips=[];gripbounds=[]
    for p in case.glob('*.bin'):
        if p.stem=='receiver':continue
        vertices,faces=raw(p);vertices[:,0]*=side
        grips.append((p.stem,samples(vertices,faces,y,z,-1)))
    gripH=minimum_filter(np.zeros_like(surfaceH),size=1)
    gripH=np.maximum.reduce([a for k,a in grips])
    results={}
    for kind in ['RL01','BL01','Light']:
        d=np.load(mounts/('Light1.npz' if kind=='Light' else f'{kind}_{body}_1.npz'))
        points=d['p'].copy();faces=d['f']
        lands=points[points[:,0]<points[:,0].min()+.12]
        print(body,side,kind,'raw land bbox',lands.min(0).round(2),lands.max(0).round(2))
        z0=.5*(lands[:,2].min()+lands[:,2].max())
        y0=-.5*(lands[:,1].min()+lands[:,1].max())
        # A hard seat on the rail's long axis. Centre the bearing, not the offset lens.
        anchor=[328.,326.5,328.][body]
        candidates=[]
        for name,forward,height in [('base',0.,0.),('center',anchor-y0,71.8-z0),('noY',0.,71.8-z0)]:
            vertex=points.copy();vertex[:,1]-=forward;vertex[:,2]=(vertex[:,2]-z0)*side+z0+height
            H=samples(vertex,faces,y,z,1)
            settle=float((surfaceH-H).max()+.025)
            gap=H+settle-surfaceH
            contacts=np.where(gap<.12)
            clear=H+settle-gripH
            allgap={k:round(float((H+settle-p).min()),3) for k,p in grips}
            print(' ',name,'adj',np.round([settle,forward,height],3),'touch',round(len(contacts[0])*.04,1),'land',np.round([y[contacts[1]].min(),y[contacts[1]].max(),z[contacts[0]].min(),z[contacts[0]].max()],2),'gripGap',round(float(clear.min()),2))
            candidates.append(dict(name=name,adj=[settle,forward,height],old=[y0,z0],contacts=len(contacts[0])*.04,clear=allgap))
        results[kind]=candidates
    return results
if __name__=='__main__':
    report={}
    for i in [0,1,2]:
        for side in [1,-1]:
            report[f'{i}_{side}']=fits(i,side)
    (mounts/'layout.json').write_text(json.dumps(report,indent=2))
