"""Extend only the hidden feet of the raised work to contact the evaluated substrate.
Keeps the crown, silhouette and baked UVs in place. No cuts into the decorative substrate."""
from form import *
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
import json

def seat(data):
    report={}
    for base,group in [(1,(35,)),(2,(36,)),(14,(30,31,32,33,34))]:
        scene=EmbreeScene()
        meshes=[TriangleMesh(scene,p['v'].astype('f'),p['f'].astype('i')) for p in data if int(p['name'][:2])==base]
        above,after,total=0,0,0
        for p in data:
            if int(p['name'][:2]) not in group:continue
            total+=1
            vert=p['v']
            v=vert[:-2];size=int(p['f'][0].max()-1)
            sign=np.sign(v[0,1])
            ray=v.astype('f');ray[:,1]=40*sign
            hit=scene.run(ray,np.broadcast_to([0,-sign,0],v.shape).astype('f').copy(),output=1)
            contact=hit['primID']>=0
            if not contact.any():raise RuntimeError(p['name'])
            surface=40-hit['tfar']
            gap=sign*v[:,1]-surface
            above+=int(gap[contact].min()>.01)
            if size==12:
                # Small beads are lofts along the outward axis.
                foot=np.arange(min(size,len(v)))
                foot=foot[contact[foot]]
                v[foot,1]=sign*np.minimum(sign*v[foot,1],surface[foot]-.06)
            else:
                col=np.arange(len(v))%size
                foot=((col==0)|(col==size-1))&contact
                back=sign*v[:,1]
                back[foot]=np.minimum(back[foot],surface[foot]-.075)
                v[:,1]=sign*back
            vert[-2]=v[:size].mean(0);vert[-1]=v[-size:].mean(0)
            after+=int((sign*v[:,1]-surface)[contact].min()>.01)
        report[base]=dict(strokes=total,above_substrate_before=above,above_substrate_after=after)
    (BASE/'Seating.json').write_text(json.dumps(report,indent=2))
    print(report)
    return data
if __name__=='__main__':
    parts.extend(seat(pickle.load((WORK/'parts.pkl').open('rb'))))
    with (WORK/'seated.pkl').open('wb') as f:pickle.dump(parts,f,protocol=4)
