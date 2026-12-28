import bpy,sys,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loc import *
from mathutils import Matrix,Vector
for k in args() or list(SOURCES)+['motion']:
 if k=='KV':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(source(k)),link=False) as (dat,objs):objs.objects=dat.objects
    for ob in objs.objects:bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
 else:bpy.ops.wm.open_mainfile(filepath=str(source(k)),load_ui=False)
 sc=bpy.context.scene
 if k=='motion':
    sc.frame_set(640)
    a=sc.objects['AP • Motion rig'];o=sc.objects['09 • Sighting rib']
    for ob in [a,o]:
        print('OBJECT',ob.name,ob.parent_type,ob.parent_bone,str(ob.matrix_world),[m.type for m in ob.modifiers])
    print('BONE',str(a.data.bones['tag_barrel_attach'].matrix_local),a.data.bones['tag_barrel_attach'].length)
    print('CAMERA',str(sc.camera.matrix_world),sc.camera.data.lens,sc.render.engine)
    continue
 res={}
 for o in sc.objects:
    if o.type!='MESH' or (k not in ['KV','VX16','TX800'] and not (o.name.endswith('_LOD0') and ('icatinny' in o.name or k in ('RL01','RL02','BL01','FL01')))):continue
    v=np.array([(o.matrix_world@a.co)[:] for a in o.data.vertices])*1000*sc.unit_settings.scale_length
    o.data.calc_loop_triangles()
    tri=np.array([l.vertices[:] for l in o.data.loop_triangles])
    np.savez(WORK/(k+'_'+o.name+'.npz'),v=v,tri=tri)
    res[o.name]={'bounds':[v.min(0).round(2).tolist(),v.max(0).round(2).tolist()],'mats':[m.name for m in o.data.materials if m]}
    if k in ('TX800','EOTH','VX16','KV'):
        print(k,o.name,res[o.name])
 dump(WORK/(k+'-components.json'),res)
