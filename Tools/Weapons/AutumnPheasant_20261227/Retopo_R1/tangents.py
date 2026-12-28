import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meshlib import *
bpy.ops.wm.read_factory_settings(use_empty=True)
for key in (sys.argv[sys.argv.index('--')+1:] or list(keys)):
    mesh=build(key,'lo').data;mesh.calc_tangents(uvmap='Projection')
    data={}
    for prop,sz in [('tangent',3),('bitangent_sign',1),('normal',3)]:
        a=np.empty(len(mesh.loops)*sz,'f')
        mesh.loops.foreach_get(prop,a)
        data[prop]=a.reshape(-1,3,sz)
    print(key,len(mesh.polygons),'tangent frames',np.mean(np.linalg.norm(data['tangent'],axis=2)>.9))
    np.savez(W/(key+'-frame.npz'),**data)
