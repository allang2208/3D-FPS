from pathlib import Path
import bpy,sys,numpy as np,bmesh
sys.path.insert(0,str(Path(__file__).parent))
from env import *
from collections import Counter
a=attach(True)
from mathutils.bvhtree import BVHTree
def split(o,group):
    verts=[v.co[:] for v in o.data.vertices]
    return BVHTree.FromPolygons(verts,[f.vertices[:] for f in group])
o=a.fixtures['hx10']
hood=next(g for g in islands(o) if len(g)==1690)
stays=[g for g in islands(o) if g[0].material_index==4 and min(o.data.vertices[v].co.z for f in g for v in f.vertices)>.020]
for g in stays:
    print('HOOD',len(g),len(split(o,hood).overlap(split(o,g))),flush=True)
def write(name,o):
    vs,fs=a.geo(o)
    o.data.calc_loop_triangles()
    np.savez(out/(name+'.npz'),v=np.array(vs)*[1,-1,1],f=np.array([f.vertices[:] for f in o.data.loop_triangles]))
for group in ['optic','tactical']:
    for k in a.order[group]:
        a.setmode(**{group:k});write(k,a.fixtures[k])
a.ctl['magazine']=1;a.ctl.update_tag();bpy.context.view_layer.update()
collection=[o for o in bpy.context.scene.objects if o.type=='MESH' and o.name.startswith('magazine | ')]
vs=[];fs=[]
for o in collection:
    v,f=a.geo(o)
    o.data.calc_loop_triangles()
    fs.extend([np.array(f.vertices[:])+len(vs) for f in o.data.loop_triangles])
    vs.extend(v)
np.savez(out/'ext.npz',v=np.array(vs)*[1,-1,1],f=np.array(fs))
for hand in ['r','l','solo']:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=out.parent/'Game_R6/F/FBX_Published'/('SK_DE50_Ferro_Manny.fbx' if hand=='solo' else 'SK_Dual_DE50_Ferro_'+hand+'.fbx')
    bpy.ops.import_scene.fbx(filepath=str(path),use_anim=False,use_custom_normals=False,ignore_leaf_bones=False)
    o=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    m=o.data
    vs=np.array([o.matrix_world@v.co for v in m.vertices])*[1000,-1000,1000]
    names=[v.name for v in o.vertex_groups]
    wt=np.zeros((len(vs),len(names)),np.float32)
    for v in m.vertices:
        for g in v.groups:wt[v.index,g.group]=g.weight
    m.calc_loop_triangles()
    f=np.array([t.vertices[:] for t in m.loop_triangles])
    ids=np.array([t.material_index for t in m.loop_triangles])
    print('MESH',hand,len(f),Counter(ids.tolist()),'bounds',vs[f[ids==3]].min((0,1)),vs[f[ids==3]].max((0,1)),flush=True)
    print('JOINTS',[(n,round(wt[:,i].sum())) for i,n in enumerate(names) if 'WPN' in n and wt[:,i].sum()>.01])
    keys={k.name:np.array([o.matrix_world@v.co for v in k.data])*[1000,-1000,1000] for k in m.shape_keys.key_blocks if k.name.startswith('Seat_')}
    print('KEYS',[(k,np.max(abs(vs-v))) for k,v in keys.items()])
    np.savez_compressed(out/(hand+'.npz'),v=vs,f=f,ids=ids,wt=wt,names=np.array(names),**keys)
