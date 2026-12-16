"""UE 5.8 commandlet readback. No package writes. Scope follows actual production mounts."""
from pathlib import Path
import json,gc
import unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
out=Path('F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/Closeout20261216')
out.mkdir(exist_ok=True,parents=True)
roots=['Items/EngineeringMaterials','Items/MagicScroll/Woven','Items/EquipmentBlueprint',
       'Weapons/SpellbookEvildeer20261009/Binding20261212','Characters/ModularOutfit20260924/BeltAtelier20261216']
E=u.EditorAssetLibrary
G=u.GeometryScript_AssetUtils
ss=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
sk=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
def prop(obj,k):
    try:return obj.get_editor_property(k)
    except Exception:return None
def name(obj):return str(obj.get_path_name()).split('.')[0] if obj else None
def text(obj,k):
    p=prop(obj,k)
    return str(p).split(':')[0].split('.')[-1] if p is not None else None
def call(fn,*args):
    try:return fn(*args)
    except Exception:return None
def tex(o):
    if not o or name(o) in data['textures']:return
    data['textures'][name(o)]={'width':o.blueprint_get_size_x(),'height':o.blueprint_get_size_y(),
       'compression':text(o,'compression_settings'),'group':text(o,'lod_group'),'mip':text(o,'mip_gen_settings'),
       'resident':prop(o,'never_stream'),'srgb':prop(o,'srgb'),'max':prop(o,'max_texture_size')}
def material(m):
    path=name(m)
    if not path or path in data['materials']:return
    parent=prop(m,'parent')
    base=m
    for _ in range(10):
        up=prop(base,'parent')
        if not up:break
        base=up
    used=call(u.MaterialEditingLibrary.get_used_textures,m) or []
    for t in used:
        if isinstance(t,u.Texture2D):tex(t)
    data['materials'][path]={'base':name(base),'blend':text(base,'blend_mode'),'nanite':prop(base,'used_with_nanite'),
       'skeletal':prop(base,'used_with_skeletal_mesh'),'textures':[name(t) for t in used]}
def mesh(o,skin):
    opt=prop(o,'nanite_settings')
    mats=[prop(v,'material_interface') for v in prop(o,'materials' if skin else 'static_materials')]
    for m in mats:material(m)
    n=sk.get_lod_count(o) if skin else ss.get_lod_count(o)
    row=dict(kind='SK' if skin else 'SM',nanite=prop(opt,'enabled'),fallback=prop(opt,'fallback_percent_triangles'),
      rt=prop(o,'support_ray_tracing'),mats=[name(m) for m in mats],lods=n,tris=[],vertices=[])
    if skin:
        row.update(skeleton=name(prop(o,'skeleton')),physics=name(prop(o,'physics_asset')))
        for i in range(n):
            dm,ok=G.copy_mesh_from_skeletal_mesh(o,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),
                u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=i))
            if ok!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('RenderData '+name(o))
            row['tris'].append(dm.get_triangle_count())
            row['vertices'].append(dm.get_vertex_count())
            del dm
    else:
        bounds=o.get_bounds().box_extent
        row['half_extent_cm']=[float(bounds.x),float(bounds.y),float(bounds.z)]
        row.update(simple=ss.get_simple_collision_count(o),convex=ss.get_convex_collision_count(o),
           trace=text(prop(o,'body_setup'),'collision_trace_flag'),
           distance_field=prop(ss.get_lod_build_settings(o,0),'distance_field_resolution_scale'))
        for i in range(n):
            row['tris'].append(o.get_num_triangles(i));row['vertices'].append(ss.get_number_verts(o,i))
    data['meshes'][name(o)]=row
data={'meshes':{},'materials':{},'textures':{},'failed':{},'game_tested':False}
paths=['/Game/'+p.relative_to(root/'Content').with_suffix('').as_posix() for d in roots for p in (root/'Content'/d).rglob('*.uasset')]
paths.sort(key=lambda p:(p.split('/')[-1].startswith('SK_'),p))
for idx,path in enumerate(paths):
    try:
        obj=u.load_asset(path)
        if not obj:raise RuntimeError('missing')
        if isinstance(obj,u.StaticMesh):mesh(obj,False)
        elif isinstance(obj,u.SkeletalMesh):mesh(obj,True)
        elif isinstance(obj,u.Texture2D):tex(obj)
        elif isinstance(obj,u.MaterialInterface):material(obj)
        del obj
    except Exception as ex:
        data['failed'][path]=repr(ex)
        if len(data['failed'])<6:u.log_warning('FOLIO_READ '+str(ex))
    if idx%12==11 or idx==len(paths)-1:
        (out/'assets.json').write_text(json.dumps(data,indent=1),encoding='utf8')
        gc.collect();u.SystemLibrary.collect_garbage()
        u.log('FOLIO_READ %d/%d meshes=%d tex=%d errors=%d'%(idx+1,len(paths),len(data['meshes']),len(data['textures']),len(data['failed'])))
if not data['failed']:
    boxes={}
    for k,m in data['meshes'].items():
        if m['kind']!='SM' or 'Proof' in k or '/Reader/' in k:continue
        scale=12./m['half_extent_cm'][2] if k.endswith('SM_WovenScroll') else 1.
        boxes[k]=[round(max(1.,v*scale),5) for v in m['half_extent_cm']]
    (out/'pickup-bounds.json').write_text(json.dumps(boxes,indent=2)+'\n',encoding='utf8')
