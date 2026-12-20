"""Blender background export from Searchlight12_Master.blend. Argument: author folder."""
import bpy, sys, json
from pathlib import Path

out=Path(sys.argv[sys.argv.index('--')+1])
out.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
# Render the actual wide workshop card before preparing the game meshes.
scene.frame_set(1)
scene.camera=next(m.camera for m in scene.timeline_markers if m.frame==1)
scene.camera.data.lens=61
scene.render.resolution_x=672
scene.render.resolution_y=322
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='JPEG'
scene.render.image_settings.quality=95
scene.render.filepath=str(out/'Searchlight12.jpg')
scene.cycles.samples=32
scene.cycles.use_denoising=True
prefs=bpy.context.preferences.addons['cycles'].preferences
try:
    prefs.compute_device_type='OPTIX'
    prefs.refresh_devices()
    for dev in prefs.devices:dev.use=dev.type=='OPTIX'
    if any(d.use for d in prefs.devices):scene.cycles.device='GPU'
except (RuntimeError,TypeError): pass
bpy.ops.render.render(write_still=True)
parts={s:[] for s in ('Base','Yoke','Head')}
mats=['Black','Graphite','Steel','Mirror','Emitter','Cover']
kinds={1:'Graphite',2:'Black',3:'Graphite',4:'Black',5:'Black',6:'Black',7:'Steel',
    8:'Steel',9:'Mirror',10:'Steel',11:'Emitter',12:'Mirror',13:'Mirror',14:'Steel',
    15:'Black',16:'Graphite',17:'Cover'}
for obj in list(scene.objects):
    if not obj.parent or obj.type not in ('MESH','CURVE','FONT'):continue
    part={'SL12':'Base','PAN':'Yoke','TILT':'Head'}.get(obj.parent.name.split()[0])
    if not part:continue
    if obj.name.startswith(('Diamond cut','Silicone','Die contact','Gold contact')) or '交织股' in obj.name:continue
    if obj.type=='CURVE':
        obj.data.bevel_resolution=1
        if '绝缘层' in obj.name:obj.data.bevel_depth=.0063
    for mod in obj.modifiers:
        if mod.type=='BEVEL':mod.segments=1
    if obj.type=='MESH' and len(obj.data.vertices)>64 and not obj.name.startswith('AR '):
        dec=obj.modifiers.new('Game tessellation','DECIMATE')
        dec.ratio=.21 if len(obj.data.vertices)>500 else .36
        dec.use_collapse_triangulate=True
    parts[part].append(obj)
graph=bpy.context.evaluated_depsgraph_get()
buffers={}
for part,objects in parts.items():
    verts=[]; faces=[]; slots=[]; normals=[]
    for src in objects:
        obj=src.evaluated_get(graph)
        me=obj.to_mesh()
        if me is None:continue
        mat=[kinds[int(m.name.split()[0])] for m in me.materials if m]
        if '绝缘层' in src.name:mat=['Steel']
        start=len(verts)
        for v in me.vertices:
            x,y,z=obj.matrix_world@v.co
            verts.append((-100*y,100*x,100*z))
        matrix=obj.matrix_world.to_3x3().inverted_safe().transposed()
        me.calc_loop_triangles()
        ns=me.corner_normals
        for tri in me.loop_triangles:
            # In metre coordinates, sub-0.01 mm² slivers fall below FBX tangent tolerances.
            if tri.area<1.e-8:continue
            faces.append(tuple(start+i for i in tri.vertices))
            slots.append(mat[tri.material_index] if mat else 'Black')
            for i in tri.loops:
                x,y,z=(matrix@ns[i].vector).normalized()
                normals.append((-y,x,z))
        obj.to_mesh_clear()
    buffers[part]=(verts,faces,slots,normals)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system='METRIC'
bpy.context.scene.unit_settings.scale_length=.01
materials={name:bpy.data.materials.new('SL12_'+name) for name in mats}
record={}
for role in ('Base','Yoke','Head','Preview'):
    name='SM_SL12_'+role
    pivot=36.4 if role=='Head' else 0.
    verts=[];faces=[];slots=[];normals=[]
    for key in (buffers if role=='Preview' else (role,)):
        pv,pf,pm,pn=buffers[key]
        offset=len(verts)
        verts.extend((x,y,z-pivot) for x,y,z in pv)
        faces.extend(tuple(offset+k for k in t) for t in pf)
        slots.extend(pm)
        normals.extend(pn)
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    used=[k for k in mats if k in slots]
    for k in used:mesh.materials.append(materials[k])
    mesh.polygons.foreach_set('material_index',[used.index(k) for k in slots])
    mesh.polygons.foreach_set('use_smooth',[True]*len(slots))
    mesh.normals_split_custom_set(normals)
    layer=mesh.uv_layers.new(name='Surface')
    # Normalise dominant-plane islands independently. Materials use constant
    # parameters and require no shared UV atlas across the machined details.
    for p in mesh.polygons:
        axis=max(range(3),key=lambda j:abs(p.normal[j]))
        first=mesh.vertices[p.vertices[0]].co
        width=max((mesh.vertices[k].co-first).length for k in p.vertices)
        for i in p.loop_indices:
            v=(mesh.vertices[mesh.loops[i].vertex_index].co-first)/max(.00001,width)
            layer.data[i].uv=(.5+v[(axis+1)%3]*.49,.5+v[(axis+2)%3]*.49)
    ob=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,axis_forward='-Y',
        axis_up='Z',use_space_transform=False,apply_unit_scale=True,add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',use_tspace=True)
    ob.select_set(False)
    record[name]={'faces':len(faces),'materials':used,'pivot_cm':pivot}
    print('SL12_EXPORTED',name,len(faces),flush=True)
(out/'defense_parts.json').write_text(json.dumps(record,indent=2),encoding='utf8')
