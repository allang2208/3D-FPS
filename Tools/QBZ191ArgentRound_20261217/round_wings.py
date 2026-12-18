"""Polish the paired faceted nose ornaments, preserving their main planes."""
import bpy,bmesh,pickle,math
from pathlib import Path
import numpy as np
tool=Path(__file__).resolve().parent
wk=tool.parents[1]/'Work'/tool.name
pk,charts,labels,pal,groups=pickle.load((wk/'Pass1/model.pkl').open('rb'))
for o in [o for o in pk if o['label'].startswith(('13.1','13.2'))]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    m=bpy.data.meshes.new('polish')
    f=o['f'][:36]
    m.from_pydata(o['p'][:20].tolist(),[],f.tolist())
    m.update()
    ob=bpy.data.objects.new('polish',m);bpy.context.scene.collection.objects.link(ob)
    for name in pal:m.materials.append(bpy.data.materials.new(name))
    m.polygons.foreach_set('material_index',o['mat'][:36].astype('i'))
    bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    bm=bmesh.new();bm.from_mesh(m);bm.normal_update()
    edges=[e for e in bm.edges if e.is_manifold and e.calc_face_angle()>math.radians(28)]
    print('Bevel',o['label'],len(edges),len(bm.edges))
    res=bmesh.ops.bevel(bm,geom=edges,offset=1.08,offset_type='OFFSET',segments=7,profile=.53,affect='EDGES',clamp_overlap=True,loop_slide=True)
    bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY',ngon_method='BEAUTY')
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    print('Geo',len(bm.faces),len(bm.verts),'boundaries',sum(not e.is_manifold for e in bm.edges))
    bm.to_mesh(m);bm.free();m.update()
    m.uv_layers.new(name='UV0')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(56),island_margin=.0023,margin_method='FRACTION',scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    p=np.array([v.co[:] for v in m.vertices])
    f=np.array([p.vertices[:] for p in m.polygons])
    uv=np.array([v.uv[:] for v in m.uv_layers[0].data]).reshape(-1,3,2)
    mats=np.array([p.material_index for p in m.polygons])
    area=np.abs(np.linalg.det(uv[:,1:]-uv[:,:1]))*.5
    print('uv',area.min(),area.sum())
    np.savez_compressed(wk/('panel'+o['label'][:4]+'.npz'),p=p,f=f,uv=uv,m=mats)
