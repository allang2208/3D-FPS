import bpy,sys,json,numpy as np
from pathlib import Path
from mathutils import Vector
dest,work=[Path(v).resolve() for v in sys.argv[sys.argv.index('--')+1:][:2]]
bpy.ops.wm.open_mainfile(filepath=str(dest.parent/'M4_EnergyAccelerator_Master.blend'),load_ui=False,use_scripts=False)
for ob in bpy.context.scene.objects:
    if ob.type=='MESH':
        pt=np.array([tuple((ob.matrix_world@Vector(v))*1000) for v in ob.bound_box])
        print(ob.name, 'show',not ob.hide_render,'material',[m.name if m else 'none' for m in ob.data.materials],'location',np.array(ob.location).round(3),'dims',pt.min(0).round(1),pt.max(0).round(1), 'uv',[x.name for x in ob.data.uv_layers])
        if ob.name=='M4Energy_Body_root':
            m=ob.data;m.calc_loop_triangles()
            p=np.array([tuple(ob.matrix_world@v.co*1000) for v in m.vertices])
            f=np.array([list(t.vertices) for t in m.loop_triangles])
            mi=np.array([t.material_index for t in m.loop_triangles])
            np.savez(work/'receiver.npz',p=p,f=f,mi=mi)
    else:print(ob.type,ob.name)
for img in bpy.data.images:print(img.name,img.filepath,img.packed_file is not None)
for m in bpy.data.materials:
    if m.users:print('MAT',m.name,m.use_nodes,[n.name for n in m.node_tree.nodes][:12] if m.use_nodes else '')
