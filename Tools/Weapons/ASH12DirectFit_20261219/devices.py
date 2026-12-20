"""Construct the accepted R3 single-mesh interface from each actual footprint."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from common import *
sys.path.append(str(Path(__file__).resolve().parent.parent/'RailLock_20261219/Direct_R3'))
import forge as a
a.blank();a.mat=a.trim_material();a.collection=a.bpy.context.collection
spec={};poses=json.loads((r3/'placements.json').read_text())
for i in range(3):
    for s in (1,2):
        M=profile(i,s)
        for tag in tags.values():
            code=f'ASH12_{i}_{s}_{tag}'
            P=sections(i,s,tag)
            a.pieces=[];a.shell(code,P)
            v,t,no,uv=a.collect()
            datum=np.array(poses['M4_1_1_'+tag]['datum'])
            rawgeom,g=refmesh(i,s,tag)
            bare,orig=get(old/(tag+'_bare.npz'))
            o=rawgeom[0]-M@bare[0]
            if len(v)!=len(rawgeom)-len(bare):raise RuntimeError(code)
            dx=np.max(np.abs(v@M.T+o-rawgeom[len(bare):]))
            if dx>.0001:raise RuntimeError('Inconsistent trial geometry '+code+' '+str(dx))
            pivot=o-M@datum
            sight=np.array([pivot[1]+295,-pivot[0],pivot[2]-82.5])
            write_mesh(src/(code+'.bin'),v+datum,t,no,uv)
            spec[code]=dict(type=tag,side=s,body=i,origin=o.tolist(),offset_mm=pivot.tolist(),sight_mm=sight.round(8).tolist(),shape=P,baked_ue_pitch=-90 if (i,s)==(2,2) else 0,angle=180 if s==2 and i!=2 else 0)
            print(code,dx,sight.round(6))
(batch/'placements.json').write_text(json.dumps(spec,indent=2))
